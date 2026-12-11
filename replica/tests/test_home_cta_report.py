"""The home page test's results report, scripts/google/ab_home_report.py.

The tracker sends each thing a visitor does to /ab/hit, and the proxy's
access log keeps the request line with its query string. The report reads that
log, keeps a copy of every hit in a store file because the proxy keeps only
about five weeks, and says how A and B compare. The site's owner decides from
it whether to keep B, so these pin what it counts, what it leaves out, the
statistics (against published or hand-worked values, never against its own
output) and the plain sentences.

Every log line here is made up in the proxy's format; the address in them is a
documentation example. Nothing here reads the real logs or calls Google.
"""

from __future__ import annotations

import gzip
import importlib.util
import itertools
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "google" / "ab_home_report.py"

UTC = timezone.utc
BRISBANE = timezone(timedelta(hours=10))
ADDRESS = "203.0.113.7"
PHONE = "Mozilla/5.0 (Linux; Android 14) ..."
SCRIPT_ID = "Zk3_x-9QpLm2Ab7cQ1w2E3"            # 22 characters, as the tracker makes one
SERVER_ID = "0123456789abcdef0123456789abcdef"  # 32 hex characters, as nginx sets one
LIVE = "proxy-host-5_access.log"

# The brief's line, verbatim.
SAMPLE = (
    '[11/Dec/2026:07:01:13 +0000] - 200 200 - GET https thehenley.com.au '
    '"/ab/hit?t=home-cta&v=b&e=view&id=Zk3_x-9QpLm2Ab7cQ1w2E3&p=%2F" '
    '[Client 203.0.113.7] [Length 0] [Gzip -] [Sent-to henley-website-prod] '
    '"Mozilla/5.0 (Linux; Android 14) ..." "https://thehenley.com.au/"'
)

T0 = datetime(2026, 12, 15, 9, 0, tzinfo=BRISBANE)
START = datetime(2026, 12, 14, tzinfo=BRISBANE)


@pytest.fixture(scope="module")
def report():
    # scripts/google is not a package, and its common.py needs Google's
    # libraries, which this environment does not have: the report has to
    # import without them.
    spec = importlib.util.spec_from_file_location("ab_home_report", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    # Registered first, as importlib's own recipe does: a dataclass looks its
    # module up by name.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def beacon(variant="b", event="view", visitor=SCRIPT_ID, *, when="11/Dec/2026:07:01:13 +0000",
           method="POST", page="%2F", agent=PHONE, query=None, uri=None) -> str:
    """One log line for one beacon, in the proxy's format."""
    query = query if query is not None else f"t=home-cta&v={variant}&e={event}&id={visitor}&p={page}"
    uri = uri if uri is not None else f"/ab/hit?{query}"
    return (
        f'[{when}] - 204 204 - {method} https thehenley.com.au "{uri}" '
        f'[Client {ADDRESS}] [Length 0] [Gzip -] [Sent-to henley-website-prod] '
        f'"{agent}" "https://thehenley.com.au/"'
    )


def visitor(variant: str, number: int) -> str:
    return f"{variant}{number:021d}"


def journey(report, variant: str, who: str, *events: str) -> list:
    """One visitor's hits, a minute apart, from T0."""
    return [report.Hit(T0 + timedelta(minutes=n), variant, event, who, "/") for n, event in enumerate(events)]


def side(report, variant: str, seen: int, reached: int) -> list:
    """`seen` visitors who saw `variant`'s home page; the first `reached` of them called."""
    hits = []
    for number in range(seen):
        who = visitor(variant, number)
        hits.append(report.Hit(T0, variant, "view", who, "/"))
        if number < reached:
            hits.append(report.Hit(T0 + timedelta(minutes=1), variant, "call", who, "/"))
            hits.append(report.Hit(T0 + timedelta(minutes=1), variant, "reached", who, "/"))
    return hits


def write_log(directory: Path, lines: list[str], name: str = LIVE) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / name
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return path


def run(report, capsys, *args: str) -> str:
    assert report.main(list(args)) == 0
    return capsys.readouterr().out


# Reading the log


def test_reads_the_sample_line(report):
    hit, agent = report.parse_line(SAMPLE)
    assert hit == report.Hit(datetime(2026, 12, 11, 7, 1, 13, tzinfo=UTC), "b", "view", SCRIPT_ID, "/")
    assert hit.time.utcoffset() == timedelta(hours=10), "times are kept in Brisbane time"
    assert agent == PHONE


def test_reads_a_post_with_a_server_set_id(report):
    # Most beacons are POSTs (navigator.sendBeacon), answered 204.
    hit, _ = report.parse_line(SAMPLE.replace("- 200 200 - GET", "- 204 204 - POST"))
    assert hit == report.Hit(datetime(2026, 12, 11, 7, 1, 13, tzinfo=UTC), "b", "view", SCRIPT_ID, "/")

    hit, _ = report.parse_line(beacon("a", "form_seen", SERVER_ID, page="%2Fcontact%2F"))
    assert (hit.variant, hit.event, hit.visitor, hit.path) == ("a", "form_seen", SERVER_ID, "/contact/")


@pytest.mark.parametrize("event", ["view", "cta", "call", "form_seen", "enquiry", "reached"])
def test_reads_every_event_in_the_contract(report, event):
    hit, _ = report.parse_line(beacon(event=event))
    assert hit.event == event


ID = SCRIPT_ID
GOOD = f"t=home-cta&v=b&e=view&id={ID}&p=%2F"


@pytest.mark.parametrize("line", [
    # Other addresses
    beacon(uri=f"/ab/hits?{GOOD}"),
    beacon(uri=f"/ab/hit/?{GOOD}"),
    beacon(uri=f"/contact/?{GOOD}"),
    beacon(uri=f"//ab/hit?{GOOD}"),
    beacon(uri="/ab/hit"),
    # Another test, or none
    beacon(query=f"t=home-ctb&v=b&e=view&id={ID}&p=%2F"),
    beacon(query=f"v=b&e=view&id={ID}&p=%2F"),
    beacon(query=f"t=home-cta&t=other&v=b&e=view&id={ID}&p=%2F"),
    # Bad variants
    beacon(variant="c"),
    beacon(variant="A"),
    beacon(variant=""),
    beacon(variant="ab"),
    beacon(query=f"t=home-cta&e=view&id={ID}&p=%2F"),
    beacon(query=f"t=home-cta&v=a&v=b&e=view&id={ID}&p=%2F"),
    # Bad events
    beacon(event="click"),
    beacon(event="VIEW"),
    beacon(event=""),
    beacon(query=f"t=home-cta&v=b&id={ID}&p=%2F"),
    # Bad ids
    beacon(visitor="a" * 21),
    beacon(visitor="a" * 33),
    beacon(visitor="Zk3_x-9QpLm2Ab7cQ1w2E."),
    beacon(visitor="Zk3_x+9QpLm2Ab7cQ1w2E3"),
    beacon(visitor="Zk3_x%2B9QpLm2Ab7cQ1w2E3"),
    beacon(visitor=""),
    beacon(query="t=home-cta&v=b&e=view&p=%2F"),
    # Not a beacon at all
    beacon(method="HEAD"),
    beacon(when="32/Dec/2026:07:01:13 +0000"),
    SAMPLE[:120],
    "",
    "not a log line /ab/hit?t=home-cta",
])
def test_rejects_what_is_not_this_tests_beacon(report, line):
    assert report.parse_line(line) is None


@pytest.mark.parametrize("agent", [
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "SomeCrawler/1.0",
    "Mozilla/5.0 (compatible; Baiduspider/2.0)",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/120.0.0.0 Safari/537.36",
    "python-requests/2.31.0",
    "Python-urllib/3.11",
    "curl/8.4.0",
    "CURL/7.88",
    # Page-speed testers: they load the page as a browser would, tracker and all.
    "Mozilla/5.0 (Linux; Android 11; moto g power (2022)) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/119.0.0.0 Mobile Safari/537.36 Chrome-Lighthouse",
    "Serf/1.3.9 (mod_pagespeed/1.13.35.2-0)",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 "
    "Safari/537.36 GTmetrix",
])
def test_robots_are_left_out(report, tmp_path, agent):
    files = [write_log(tmp_path, [beacon("a", visitor=visitor("a", 1), agent=agent),
                                  beacon("b", visitor=visitor("b", 1))])]
    hits, robots = report.read_logs(files)
    assert {hit.visitor for hit in hits} == {visitor("b", 1)}
    assert robots == 1


@pytest.mark.parametrize("agent", [
    PHONE,
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "-",
])
def test_people_are_not_robots(report, agent):
    assert not report.is_robot(agent)


def test_the_start_is_midnight_in_brisbane(report):
    start = report.start_of(date(2026, 12, 14))
    assert start == datetime(2026, 12, 13, 14, 0, tzinfo=UTC)

    before, _ = report.parse_line(beacon("a", visitor=visitor("a", 1), when="13/Dec/2026:13:59:59 +0000"))
    at, _ = report.parse_line(beacon("b", visitor=visitor("b", 1), when="13/Dec/2026:14:00:00 +0000"))
    counts = report.tally([before, at], start)
    assert (counts.visitors["a"]["view"], counts.visitors["b"]["view"]) == (0, 1)


def test_reads_the_log_and_its_rotated_copies(report, tmp_path):
    write_log(tmp_path, [beacon("a", visitor=visitor("a", 0))])
    for number in (1, 2):
        with gzip.open(tmp_path / f"{LIVE}.{number}.gz", "wt", encoding="utf-8") as log:
            log.write(beacon("b", visitor=visitor("b", number)) + "\n")
    # Not this site's access log: dev's, and the live site's errors.
    write_log(tmp_path, [beacon("b", visitor=visitor("b", 9))], name="proxy-host-4_access.log")
    write_log(tmp_path, [beacon("b", visitor=visitor("b", 8))], name="proxy-host-5_error.log")

    files = report.log_files(tmp_path, LIVE)
    assert [path.name for path in files] == [LIVE, f"{LIVE}.1.gz", f"{LIVE}.2.gz"]
    hits, _ = report.read_logs(files)
    assert {hit.visitor for hit in hits} == {visitor("a", 0), visitor("b", 1), visitor("b", 2)}


# The store


def test_the_store_keeps_what_the_proxy_drops_and_nothing_twice(report, tmp_path, capsys):
    logs, store = tmp_path / "logs", tmp_path / "store" / "hits.csv"
    store.parent.mkdir()
    write_log(logs, [beacon("a", visitor=visitor("a", 0)), beacon("b", visitor=visitor("b", 0))])
    arguments = ["--since", "2026-12-01", "--logs", str(logs), "--store", str(store)]

    run(report, capsys, *arguments)
    first, written = store.read_bytes(), store.stat().st_mtime_ns
    run(report, capsys, *arguments)
    assert store.read_bytes() == first
    assert store.stat().st_mtime_ns == written, "a run with nothing new does not rewrite the store"

    # A week on, the proxy has rotated those lines away and logged a new one.
    write_log(logs, [beacon("b", visitor=visitor("b", 1), when="18/Dec/2026:01:00:00 +0000")])
    out = run(report, capsys, *arguments)
    assert {hit.visitor for hit in report.load_store(store)} == {visitor("a", 0), visitor("b", 0), visitor("b", 1)}
    assert re.search(r"Saw the home page\s+1\s+2\b", out)
    run(report, capsys, *arguments)
    assert len(store.read_text(encoding="utf-8").splitlines()) == 1 + 3


def test_the_store_holds_no_address_or_user_agent(report, tmp_path, capsys):
    logs, store = tmp_path / "logs", tmp_path / "hits.csv"
    write_log(logs, [SAMPLE, beacon("a", "call", SERVER_ID, page="%2Fcontact%2F")])
    run(report, capsys, "--since", "2026-12-01", "--logs", str(logs), "--store", str(store))

    text = store.read_text(encoding="utf-8")
    assert text.splitlines() == [
        "time,variant,event,id,path",
        f"2026-12-11T17:01:13+10:00,a,call,{SERVER_ID},/contact/",
        f"2026-12-11T17:01:13+10:00,b,view,{SCRIPT_ID},/",
    ]
    for private in (ADDRESS, "Mozilla", "Android", "henley-website-prod", "https://"):
        assert private not in text


def test_no_store_writes_nothing(report, tmp_path, capsys):
    logs = tmp_path / "logs"
    write_log(logs, [SAMPLE])
    out = run(report, capsys, "--since", "2026-12-01", "--logs", str(logs), "--no-store")
    assert sorted(path.name for path in tmp_path.rglob("*")) == ["logs", LIVE]
    assert re.search(r"Saw the home page\s+0\s+1\b", out)


def test_the_default_store_is_the_live_sites_alone(report, capsys):
    # Dev's hits, or a test's, must never end up in the live site's record.
    for other in (["--prefix", "proxy-host-4_access.log"], ["--logs", "/nonexistent"]):
        with pytest.raises(SystemExit) as stopped:
            report.main(["--since", "2026-12-14", *other])
        assert stopped.value.code == 2
        assert "--store" in capsys.readouterr().err


def test_a_store_it_cannot_read_is_left_alone(report, tmp_path, capsys):
    logs, store = tmp_path / "logs", tmp_path / "hits.csv"
    write_log(logs, [SAMPLE])
    store.write_text("time,variant,event,id,path\nyesterday,b,view,short,/\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        report.main(["--since", "2026-12-01", "--logs", str(logs), "--store", str(store)])
    assert store.read_text(encoding="utf-8") == "time,variant,event,id,path\nyesterday,b,view,short,/\n"


def test_no_log_is_an_error_not_an_empty_report(report, tmp_path):
    with pytest.raises(SystemExit) as stopped:
        report.main(["--since", "2026-12-01", "--logs", str(tmp_path), "--no-store"])
    assert stopped.value.code != 0


# Counting


def test_a_visitor_on_both_sides_is_counted_in_neither(report):
    hits = [
        report.Hit(T0, "a", "view", visitor("x", 1), "/"),
        report.Hit(T0 + timedelta(days=1), "b", "view", visitor("x", 1), "/"),
        report.Hit(T0 + timedelta(days=1), "b", "reached", visitor("x", 1), "/"),
        report.Hit(T0, "a", "view", visitor("a", 1), "/"),
        report.Hit(T0, "b", "view", visitor("b", 1), "/"),
    ]
    counts = report.tally(hits, START)
    assert counts.visitors["a"]["view"] == 1
    assert counts.visitors["b"]["view"] == 1
    assert counts.visitors["b"]["reached"] == 0
    assert counts.mixed == 1
    assert "Mixed: 1 visitor with hits on both sides, counted on neither." in report.results(counts)


def test_counts_each_visitor_once_per_event_among_those_who_saw_the_home_page(report):
    def did(variant, who, *events):
        return [report.Hit(T0 + timedelta(minutes=n), variant, event, who, "/") for n, event in enumerate(events)]

    hits = [
        *did("a", visitor("a", 1), "view", "view", "call", "reached", "call"),
        *did("a", visitor("a", 2), "view"),
        *did("a", visitor("a", 3), "view"),
        *did("a", visitor("a", 4), "view", "view"),
        *did("b", visitor("b", 1), "view", "cta", "form_seen", "reached"),
        *did("b", visitor("b", 2), "view", "form_seen", "reached", "form_seen", "enquiry"),
        *did("b", visitor("b", 3), "view", "cta"),
        *did("b", visitor("b", 4), "view"),
        *did("b", visitor("b", 5), "view", "call", "reached"),
        # Reached without a home page view in these dates: in neither side.
        *did("b", visitor("b", 6), "form_seen", "reached"),
    ]
    counts = report.tally(hits, START)
    assert counts.visitors["a"] == {"view": 4, "reached": 1, "call": 1, "form_seen": 0, "enquiry": 0, "cta": 0}
    assert counts.visitors["b"] == {"view": 5, "reached": 3, "call": 1, "form_seen": 2, "enquiry": 1, "cta": 2}
    assert counts.without_view == {"a": 0, "b": 1}

    text = "\n".join(report.results(counts))
    assert re.search(r"Saw the home page\s+4\s+5\b", text)
    assert re.search(r"Reached a way to enquire\s+1\s+3\b", text)
    assert re.search(r"25\.0%\s+60\.0%", text)
    assert re.search(r"Clicked a phone link\s+1\s+1\b", text)
    assert re.search(r"enquiry form in view\s+0\s+2\b", text)
    assert re.search(r"Sent an enquiry\s+0\s+1\b", text)
    assert re.search(r"band's button[^\n]*\s+0\s+2\b", text)
    # [[1, 3], [3, 2]]: weights 5, 40, 60, 20, 1 over C(9, 4) = 126; those
    # no larger than 40 sum to 66, and 66 / 126 = 0.52.
    assert "p = 0.52" in text
    assert "Not counted: 0 visitors on A and 1 on B with no home page view in these dates." in text


def test_not_counted_is_given_per_side(report):
    # Each visitor's side is the side of their hits, as for those counted.
    hits = [
        *journey(report, "a", visitor("a", 1), "view"),
        *journey(report, "b", visitor("b", 1), "view"),
        *journey(report, "a", visitor("a", 2), "form_seen", "reached"),
        *journey(report, "a", visitor("a", 3), "cta"),
        *journey(report, "b", visitor("b", 2), "call", "reached"),
    ]
    counts = report.tally(hits, START)
    assert counts.without_view == {"a": 2, "b": 1}
    assert "Not counted: 2 visitors on A and 1 on B with no home page view in these dates." in report.results(counts)
    # And no line at all when there are none.
    counts = report.tally(hits[:2], START)
    assert not any(line.startswith("Not counted") for line in report.results(counts))


@pytest.mark.parametrize("event", ["call", "form_seen", "enquiry"])
def test_a_lost_reached_beacon_does_not_lose_the_reach(report, event):
    # The tracker sends reached with the first call, form_seen or enquiry. If
    # that one beacon is lost, the visitor's other hits still show they reached.
    hits = [
        *journey(report, "b", visitor("b", 1), "view", event),
        *journey(report, "b", visitor("b", 2), "view", "cta"),
        *journey(report, "b", visitor("b", 3), "view"),
        *journey(report, "a", visitor("a", 1), "view", event, "reached"),
    ]
    counts = report.tally(hits, START)
    assert counts.visitors["b"]["reached"] == 1
    assert counts.visitors["a"]["reached"] == 1
    text = "\n".join(report.results(counts))
    assert re.search(r"Reached a way to enquire\s+1\s+1\n  as a share of those who saw it\s+100\.0%\s+33\.3%", text)


def test_a_visitor_first_seen_before_the_start_is_counted_by_their_hits_from_the_start(report):
    # Intended: hits from before --since are not part of the test, so a
    # visitor seen on A before the start and on B from it is counted on B,
    # not as mixed. (Within the test the server keeps a visitor on one side;
    # before it, dev or a preview could have put them on the other.)
    who = visitor("x", 1)
    hits = [
        report.Hit(START - timedelta(hours=1), "a", "view", who, "/"),
        report.Hit(START - timedelta(minutes=30), "a", "call", who, "/"),
        *journey(report, "b", who, "view", "form_seen", "reached"),
    ]
    counts = report.tally(hits, START)
    assert counts.mixed == 0
    assert counts.visitors["a"] == dict.fromkeys(report.EVENTS, 0)
    assert (counts.visitors["b"]["view"], counts.visitors["b"]["reached"], counts.visitors["b"]["call"]) == (1, 1, 0)


SECOND_MEASURE_NOTE = (
    "Seeing the enquiry form counts as reaching a way to enquire, and following either version's button "
    "brings the form into view, so \"Tapped a phone link or sent an enquiry\" shows the visitors who went "
    "further.")


def test_a_second_measure_counts_who_tapped_a_phone_link_or_sent_an_enquiry(report):
    hits = [
        *journey(report, "a", visitor("a", 1), "view", "call", "reached"),
        *journey(report, "a", visitor("a", 2), "view", "form_seen", "reached"),
        *journey(report, "a", visitor("a", 3), "view"),
        *journey(report, "a", visitor("a", 4), "view", "form_seen", "reached", "enquiry", "call", "call"),
        *journey(report, "b", visitor("b", 1), "view", "cta", "form_seen", "reached", "enquiry"),
        *journey(report, "b", visitor("b", 2), "view", "cta", "form_seen", "reached"),
        *journey(report, "b", visitor("b", 3), "view"),
        # Not among those who saw the home page: in neither count.
        *journey(report, "b", visitor("b", 4), "call", "reached"),
    ]
    counts = report.tally(hits, START)
    assert counts.further == {"a": 2, "b": 1}
    lines = report.results(counts)
    text = "\n".join(lines)
    assert re.search(r"Reached a way to enquire\s+3\s+2\n"
                     r"  as a share of those who saw it\s+75\.0%\s+66\.7%\n"
                     r"Tapped a phone link or sent an enquiry\s+2\s+1\n"
                     r"  as a share of those who saw it\s+50\.0%\s+33\.3%\n"
                     r"Clicked a phone link\s+2\s+0\n", text)
    # Counts and shares only: one interval and one p, both for the first measure.
    assert text.count("95% interval") == 1 and text.count("p = ") == 1
    # Last, under the verdict, why the row is there.
    assert lines[-2:] == ["", SECOND_MEASURE_NOTE]
    assert lines[-3] == report.conclusion(counts)[-1]


def test_the_second_measure_is_beside_analytics_without_a_column_of_its_own(report):
    counts = report.tally(journey(report, "a", visitor("a", 1), "view", "call", "reached"), START)
    text = "\n".join(report.results(counts, {("a", "call"): (1, 1)}))
    assert re.search(r"Tapped a phone link or sent an enquiry\s+1\s+0\n", text)
    assert re.search(r"Clicked a phone link\s+1\s+0\s+1 \(1\)\s+0 \(0\)\n", text)


# Statistics, against values worked out elsewhere


def test_fisher_exact_against_known_values(report):
    # The brief's table, and the worked example on Wikipedia's page for the test.
    assert report.fisher_exact([[1, 9], [11, 3]]) == pytest.approx(0.002759, abs=1e-6)
    # By hand: margins 10, 14 and 12, 12; the tables at least as unlikely have
    # weights 91, 3640, 3640 and 91 over C(24, 12) = 2,704,156.
    assert report.fisher_exact([[1, 9], [11, 3]]) == pytest.approx(7462 / 2704156, rel=1e-12)
    # Fisher's tea-tasting table: R's fisher.test gives 0.4857 (34 / 70).
    assert report.fisher_exact([[3, 1], [1, 3]]) == pytest.approx(34 / 70, rel=1e-12)
    # All five against none of five: the two extreme tables, 2 / C(10, 5).
    assert report.fisher_exact([[0, 5], [5, 0]]) == pytest.approx(2 / 252, rel=1e-12)
    # Nothing to tell apart.
    assert report.fisher_exact([[0, 0], [0, 0]]) == 1
    assert report.fisher_exact([[0, 30], [0, 30]]) == 1
    assert report.fisher_exact([[0, 0], [0, 7]]) == 1


def test_fisher_exact_stays_a_probability_and_ignores_which_side_is_which(report):
    for a, b, c, d in itertools.product(range(5), repeat=4):
        p = report.fisher_exact([[a, b], [c, d]])
        assert 0 < p <= 1
        assert p == pytest.approx(report.fisher_exact([[c, d], [a, b]]), rel=1e-12)


@pytest.mark.parametrize("b, a, low, high", [
    # Newcombe (1998), "Interval estimation for the difference between
    # independent proportions", Statistics in Medicine 17:873-890, Table II,
    # method 10 (score interval from Wilson's, no continuity correction),
    # each as B minus A.
    ((56, 70), (48, 80), 0.0524, 0.3339),
    ((9, 10), (3, 10), 0.1705, 0.8090),
    ((5, 56), (0, 29), -0.0381, 0.1926),
    ((0, 10), (0, 20), -0.1611, 0.2775),
    ((0, 10), (0, 10), -0.2775, 0.2775),
    ((10, 10), (0, 20), 0.6791, 1.0000),
    ((10, 10), (0, 10), 0.6075, 1.0000),
    ((6, 7), (2, 7), 0.0582, 0.8062),
])
def test_difference_interval_against_newcombe(report, b, a, low, high):
    found = report.difference_interval(*a, *b)
    assert found == pytest.approx((low, high), abs=0.00006)


def test_difference_interval_stays_within_the_possible_on_small_counts(report):
    for visitors_a, visitors_b in itertools.product(range(1, 7), repeat=2):
        for reached_a, reached_b in itertools.product(range(visitors_a + 1), range(visitors_b + 1)):
            low, high = report.difference_interval(reached_a, visitors_a, reached_b, visitors_b)
            difference = reached_b / visitors_b - reached_a / visitors_a
            assert -1 <= low <= difference <= high <= 1


def test_visitors_needed_against_fleiss(report):
    # Fleiss, Statistical Methods for Rates and Proportions, Table A.4 (two
    # sides, 5% significance, 80% power, with the continuity correction),
    # which this report's Fisher test calls for. By hand for 10% against 20%:
    # (1.95996 * sqrt(2 * 0.15 * 0.85) + 0.84162 * sqrt(0.09 + 0.16))^2 / 0.01
    # = 198.97, and 198.97 / 4 * (1 + sqrt(1 + 4 / 19.897))^2 = 218.6.
    assert report.visitors_needed(0.10) == 219
    assert report.visitors_needed(0.05) == 474
    assert report.visitors_needed(0.20) == 91
    # Nothing to double, or nothing to double into.
    assert report.visitors_needed(0) is None
    assert report.visitors_needed(0.5) is None
    assert report.visitors_needed(0.6) is None


# The plain sentences


def test_nothing_yet(report):
    counts = report.tally([], START)
    sentences = report.conclusion(counts)
    assert sentences == ["Nothing to report yet: no visitor to the home page has been counted in these dates."]
    text = "\n".join(report.results(counts))
    assert re.search(r"Saw the home page\s+0\s+0\b", text)


def test_a_handful_of_visitors_names_no_winner(report):
    # Five of five against none of five: Fisher's p is 0.008, but on ten
    # visitors one family or one member of staff could decide it.
    counts = report.tally(side(report, "a", 5, 0) + side(report, "b", 5, 5), START)
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("Too early to tell: A has had 5 visitors and B 5")
    assert "ahead" not in " ".join(sentences)
    assert len(sentences) == 2
    assert "None of A's visitors has reached a way to enquire yet" in sentences[1]


def test_one_side_without_visitors(report):
    counts = report.tally(side(report, "b", 3, 1), START)
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("Too early to tell: A has had 0 visitors and B 3")
    text = "\n".join(report.results(counts))
    assert "B minus A: not yet, until both sides have visitors" in text
    assert re.search(r"as a share[^\n]*\s+-\s+33\.3%", text)
    assert "nan" not in text.lower()


def test_an_overwhelming_difference_names_the_winner(report):
    counts = report.tally(side(report, "a", 100, 5) + side(report, "b", 100, 40), START)
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("B is reliably ahead")
    # How many more it would take to confirm a doubling is beside the point
    # once a difference is confirmed, and would read as doubt about it.
    assert len(sentences) == 1


def test_a_reliable_lead_for_a_is_named_too(report):
    counts = report.tally(side(report, "a", 100, 40) + side(report, "b", 100, 5), START)
    assert report.conclusion(counts)[0].startswith("A is reliably ahead")


def test_a_small_gap_is_not_a_difference(report):
    counts = report.tally(side(report, "a", 100, 10) + side(report, "b", 100, 12), START)
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("No reliable difference yet")
    assert "from 10.0% to 20.0%" in sentences[1]
    assert "about 219 visitors on each side" in sentences[1]
    assert "about 119 more" in sentences[1]


def test_enough_visitors_and_no_difference_bounds_b_by_the_interval(report):
    counts = report.tally(side(report, "a", 300, 30) + side(report, "b", 300, 33), START)
    text = "\n".join(report.results(counts))
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("No reliable difference yet")
    # A doubling would be +10 points, above the whole interval, so it can be
    # called unlikely; the bound given is the interval's own upper end.
    upper = re.search(r"likely between \S+ points and \+(\d+\.\d) points", text)[1]
    assert sentences[1] == ("B doubling A's rate (from 10.0% to 20.0%) now looks unlikely: if B is "
                            f"better, it is probably by no more than {upper} points.")
    assert float(upper) < 10


KEEP_RUNNING = "Keep the test running to the end of its four weeks, then look again."
FOUR_WEEKS_UP = ("The four weeks are up and the result is still on the borderline, so there is no reliable "
                 "difference to act on: keep whichever version is preferred on other grounds, or run the "
                 "test longer.")
NO_DIFFERENCE = "No reliable difference yet: the gap between A and B is small enough to be chance."


def borderline(side: str) -> str:
    return (f"On the borderline, leaning towards {side}: a larger share of {side}'s visitors reached a "
            f"way to enquire, but the result is not yet reliable enough to act on.")


def reliably_ahead(side: str) -> str:
    return (f"{side} is reliably ahead: a larger share of its visitors reached a way to enquire, and a "
            f"gap this large is unlikely to be chance.")


def compared(report, reached_a: int, seen_a: int, reached_b: int, seen_b: int) -> tuple[str, list[str]]:
    """The printed report for one table, and its conclusion."""
    counts = report.tally(side(report, "a", seen_a, reached_a) + side(report, "b", seen_b, reached_b), START)
    return "\n".join(report.results(counts)), report.conclusion(counts)


@pytest.mark.parametrize("table, interval, p", [
    # Fisher's p is under 0.05, but the interval printed beside it reaches
    # past zero: no winner, and no word about chance either way.
    ((4, 30, 0, 32), "between -29.7 points and +0.1 points", "p = 0.049"),
    ((4, 31, 0, 33), "between -28.9 points and +0.1 points", "p = 0.0495"),
    # The interval ends at zero as printed (and is printed without a sign).
    ((4, 33, 0, 36), "between -27.3 points and 0.0 points", "p = 0.047"),
])
def test_a_winner_needs_the_printed_interval_to_agree(report, table, interval, p):
    text, sentences = compared(report, *table)
    assert interval in text and p in text
    assert sentences == [borderline("A"), KEEP_RUNNING]
    assert "reliably ahead" not in text and "chance" not in " ".join(sentences)
    assert "-0.0" not in text


@pytest.mark.parametrize("table, interval, p", [
    # The interval leaves zero out, but Fisher's p is over 0.05: the same
    # borderline, the other way round.
    ((2, 100, 9, 100), "between +0.5 points and +14.4 points", "p = 0.058"),
    ((15, 50, 25, 50), "between +0.8 points and +37.2 points", "p = 0.066"),
    # B's 13.9% is already over three times A's 4.2%: a visitor count to
    # "confirm a doubling" would read as what it takes to settle the lean.
    ((3, 72, 10, 72), "between +0.1 points and +19.9 points", "p = 0.078"),
])
def test_a_borderline_lean_asks_for_the_full_four_weeks(report, table, interval, p):
    text, sentences = compared(report, *table)
    assert interval in text and p in text
    assert sentences == [borderline("B"), KEEP_RUNNING]
    assert "reliably ahead" not in text and "chance" not in " ".join(sentences)


@pytest.mark.parametrize("reached_a, seen_a, reached_b, seen_b, leader", [
    (4, 30, 0, 32, "A"), (2, 100, 9, 100, "B"), (3, 72, 10, 72, "B"),
])
def test_after_the_four_weeks_a_borderline_result_is_nothing_to_act_on(
        report, reached_a, seen_a, reached_b, seen_b, leader):
    counts = report.tally(side(report, "a", seen_a, reached_a) + side(report, "b", seen_b, reached_b), START)
    assert report.conclusion(counts) == [borderline(leader), KEEP_RUNNING]
    assert report.conclusion(counts, four_weeks_up=True) == [borderline(leader), FOUR_WEEKS_UP]
    lines = report.results(counts, four_weeks_up=True)
    assert lines[-4:] == [borderline(leader), FOUR_WEEKS_UP, "", SECOND_MEASURE_NOTE]


def test_the_header_gives_the_four_week_end_and_the_verdict_follows_the_clock(report, tmp_path, capsys, monkeypatch):
    # 3 of 72 against 10 of 72: on the borderline, leaning towards B.
    lines = []
    for variant, seen, reached in (("a", 72, 3), ("b", 72, 10)):
        for number in range(seen):
            who = visitor(variant, number)
            lines.append(beacon(variant, "view", who, when="15/Dec/2026:01:00:00 +0000"))
            if number < reached:
                lines.append(beacon(variant, "call", who, when="15/Dec/2026:01:01:00 +0000"))
                lines.append(beacon(variant, "reached", who, when="15/Dec/2026:01:01:00 +0000"))
    write_log(tmp_path / "logs", lines)
    arguments = ["--since", "2026-12-14", "--logs", str(tmp_path / "logs"), "--no-store"]

    # The last second of the four weeks, Brisbane time (--since plus 28 days
    # is the first day after them), and the first second after.
    monkeypatch.setattr(report, "now", lambda: datetime(2027, 1, 10, 23, 59, 59, tzinfo=BRISBANE))
    out = run(report, capsys, *arguments)
    assert out.splitlines()[:2] == [
        'Home page test "home-cta", from Monday 14 December 2026 (Brisbane time)',
        "Its four weeks are up on Monday 11 January 2027.",
    ]
    assert borderline("B") in out and KEEP_RUNNING in out and FOUR_WEEKS_UP not in out

    monkeypatch.setattr(report, "now", lambda: datetime(2027, 1, 11, tzinfo=BRISBANE))
    out = run(report, capsys, *arguments)
    assert out.splitlines()[1] == "Its four weeks were up on Monday 11 January 2027."
    assert borderline("B") in out and FOUR_WEEKS_UP in out and KEEP_RUNNING not in out


def test_b_minus_a_is_the_difference_between_the_two_printed_rates(report):
    # 1 of 30 and 2 of 30 print as 3.3% and 6.7%, 3.4 points apart as printed,
    # though the difference itself, 3.33..., would print as 3.3.
    text, _ = compared(report, 1, 30, 2, 30)
    assert re.search(r"as a share of those who saw it\s+3\.3%\s+6\.7%\n", text)
    assert "B minus A: +3.4 points, and the true difference" in text
    # The interval is still the difference's own, unrounded.
    assert re.search(r"likely between -[\d.]+ points and \+[\d.]+ points", text)


def test_a_doubling_is_judged_as_printed(report):
    # 26.7% to 53.3% is +26.6 points as printed, right on the interval's
    # upper end: not above it, so not "unlikely".
    text, sentences = compared(report, 8, 30, 11, 34)
    assert "and +26.6 points (95% interval)" in text
    assert sentences == [NO_DIFFERENCE, "Confirming B doubling A's rate (from 26.7% to 53.3%) would take "
                                        "about 60 visitors on each side, so about 30 more."]
    # 43.3% to 86.7% is +43.4 as printed, above an interval ending at +43.3.
    text, sentences = compared(report, 13, 30, 23, 35)
    assert "and +43.3 points (95% interval)" in text
    assert sentences == [NO_DIFFERENCE, "B doubling A's rate (from 43.3% to 86.7%) now looks unlikely: if "
                                        "B is better, it is probably by no more than 43.3 points."]


def test_enough_visitors_but_the_interval_still_allows_a_doubling(report):
    # A is at 30%, so 49 visitors a side would usually show a doubling (+30
    # points), but the interval runs to +33.4: not ruled out, and B's lead is
    # not bounded below it.
    text, sentences = compared(report, 15, 50, 23, 50)
    assert "likely between -2.9 points and +33.4 points" in text
    assert sentences == [NO_DIFFERENCE, (
        "Each side has the 49 or so visitors a doubling of A's rate (from 30.0% to 60.0%) usually "
        "takes to show, but the numbers still allow one: B could be up to 33.4 points ahead, so the "
        "test needs more visitors to settle it.")]


@pytest.mark.parametrize("p, shown", [
    (0.04996, "0.04996"),
    (0.0504, "0.0504"),
    (0.0495, "0.0495"),
    (0.05, "0.05"),
    (0.0499999, "0.0499999"),
    (0.12, "0.12"),
    (0.52380952, "0.52"),
    (1.0, "1"),
    (0.0005, "less than 0.001"),
])
def test_p_is_never_shown_on_the_wrong_side_of_the_line(report, p, shown):
    # The verdict draws its line at 0.05; a p printed as "0.05" beside
    # "reliably ahead", or beside "no reliable difference", reads as a mistake.
    assert report._p(p) == shown


# Sizes a little apart from each other as well as equal ones: Fisher's test
# and the interval disagree near the line in both directions, and unequal
# sizes are where Fisher's p dips under 0.05 with the interval still at zero.
NEAR = [(30, 30), (30, 32), (31, 33), (30, 34), (30, 35), (33, 36), (35, 38), (37, 40), (40, 40)]
SWEEP = sorted({*NEAR, *((b, a) for a, b in NEAR),
                (10, 10), (10, 20), (20, 10), (20, 20), (72, 72), (100, 104), (150, 120)})


def reached_counts(seen: int) -> list[int]:
    """Every count up to 40 visitors; above that, every 4th count and the five
    at each end, where one side has almost none or almost all. Fisher's test
    at 150 a side is slow enough that every count would take most of a minute."""
    if seen <= 40:
        return list(range(seen + 1))
    return sorted({*range(0, seen + 1, 4), *range(5), *range(seen - 4, seen + 1)})


def test_the_sentences_never_contradict_the_numbers_above_them(report):
    """Tables at those sizes, with rates from 0 to 100% on each side.

    Everything is read from the printed report, as the owner reads it.
    """
    branches = set()
    for seen_a, seen_b in SWEEP:
        for reached_a, reached_b in itertools.product(reached_counts(seen_a), reached_counts(seen_b)):
            counts = report.Tally()
            counts.visitors["a"].update(view=seen_a, reached=reached_a)
            counts.visitors["b"].update(view=seen_b, reached=reached_b)
            lines = report.results(counts)
            # The report ends with why the second measure is there.
            assert lines[-2:] == ["", SECOND_MEASURE_NOTE]
            lines = lines[:-2]
            gap = len(lines) - 1 - lines[::-1].index("")
            verdict, *rest = lines[gap + 1:]
            text = "\n".join(lines)
            case = (reached_a, seen_a, reached_b, seen_b, verdict, rest)

            assert "-0.0" not in text, case
            rate_a, rate_b = map(float, re.search(r"as a share[^\n]*?(\d+\.\d)%\s+(\d+\.\d)%", text).groups())
            low, high = map(float, re.search(
                r"likely between (0\.0|[+-]\d+\.\d) points and (0\.0|[+-]\d+\.\d) points", text).groups())
            # B minus A is the difference between the two rates as printed,
            # and sits inside the interval printed beside it.
            difference = float(re.search(r"B minus A: (0\.0|[+-]\d+\.\d) points", text)[1])
            assert difference == round(rate_b - rate_a, 1), case
            assert low <= difference <= high, case
            shown_p = re.search(r"p = (less than 0\.001|\S+) \(", text)[1]
            p = report.fisher_exact([[reached_a, seen_a - reached_a], [reached_b, seen_b - reached_b]])
            if shown_p != "less than 0.001":
                assert (float(shown_p) < 0.05) == (p < 0.05), case
                assert float(shown_p) != 0.05 or p == 0.05, case

            # The verdict: a winner only when Fisher's test and the printed
            # interval both say so; "no difference" only when neither does;
            # a borderline lean, with nothing said about chance, when they
            # disagree. Its side is the one with the higher printed rate.
            fisher, interval = p < 0.05, low > 0 or high < 0
            leader = "B" if rate_b > rate_a else "A"
            if min(seen_a, seen_b) < report.MIN_VISITORS:
                assert verdict.startswith("Too early to tell"), case
                branches.add("too early")
            elif fisher and interval:
                assert rate_a != rate_b and (low > 0) == (leader == "B"), case
                assert verdict == reliably_ahead(leader) and rest == [], case
                branches.add("reliable")
            elif fisher or interval:
                assert rate_a != rate_b, case
                assert [verdict, *rest] == [borderline(leader), KEEP_RUNNING], case
                branches.add("borderline, Fisher only" if fisher else "borderline, interval only")
            else:
                assert verdict == NO_DIFFERENCE, case
                branches.add("no difference")
            assert "chance" not in " ".join(rest), case
            # Once the four weeks are up, only the borderline's advice changes.
            after = report.conclusion(counts, four_weeks_up=True)
            if [verdict, *rest] == [borderline(leader), KEEP_RUNNING]:
                assert after == [verdict, FOUR_WEEKS_UP], case
            else:
                assert after == [verdict, *rest], case

            # What is said about B doubling A's rate agrees with the
            # "from x% to y%" it shows and the interval's printed upper end.
            for sentence in rest:
                shown = re.search(r"\(from (\d+\.\d)% to (\d+\.\d)%\)", sentence)
                if not shown:
                    continue
                doubling = round(float(shown[2]) - float(shown[1]), 1)
                if "now looks unlikely" in sentence:
                    assert high < doubling and min(seen_a, seen_b) >= report.MIN_VISITORS, case
                    bound = re.search(r"no more than (\d+\.\d) points", sentence)
                    assert float(bound[1]) == high if bound else high <= 0, case
                    branches.add("unlikely")
                elif "still allow one" in sentence:
                    allowed = re.search(r"could be up to (\d+\.\d) points ahead", sentence)
                    assert float(allowed[1]) == high >= doubling, case
                    branches.add("still allowed")
                else:
                    assert sentence.startswith("Confirming"), case
                    assert high >= doubling or min(seen_a, seen_b) < report.MIN_VISITORS, case
                    branches.add("confirming")
    assert branches == {"too early", "reliable", "borderline, Fisher only", "borderline, interval only",
                        "no difference", "unlikely", "still allowed", "confirming"}


def test_a_rate_of_half_or_more_cannot_double(report):
    counts = report.tally(side(report, "a", 40, 20) + side(report, "b", 40, 22), START)
    sentences = report.conclusion(counts)
    assert sentences == [
        "No reliable difference yet: the gap between A and B is small enough to be chance.",
        "A's rate is already 50.0%, half or more, so B cannot double it.",
    ]


def test_nobody_reaching_on_either_side(report):
    counts = report.tally(side(report, "a", 40, 0) + side(report, "b", 40, 0), START)
    sentences = report.conclusion(counts)
    assert sentences[0].startswith("No reliable difference yet")
    assert "None of A's visitors has reached a way to enquire yet" in sentences[1]
    text = "\n".join(report.results(counts))
    assert re.search(r"0\.0%\s+0\.0%", text)


def test_the_report_shows_no_visitor_id_or_address(report, tmp_path, capsys):
    logs = tmp_path / "logs"
    lines = [SAMPLE, beacon("a", "view", SERVER_ID), beacon("a", "call", SERVER_ID),
             beacon("a", "reached", SERVER_ID)]
    write_log(logs, lines)
    out = run(report, capsys, "--since", "2026-12-11", "--logs", str(logs), "--no-store")
    assert re.search(r"Saw the home page\s+1\s+1\b", out)
    for private in (SCRIPT_ID, SERVER_ID, ADDRESS, "Android"):
        assert private not in out


# Google Analytics, the cross-check


def test_the_analytics_request_asks_for_this_tests_events_on_the_live_site(report):
    body = report.analytics_request(date(2026, 12, 14))
    assert body["dateRanges"] == [{"startDate": "2026-12-14", "endDate": "today"}]
    assert body["dimensions"] == [{"name": "eventName"}]
    assert body["metrics"] == [{"name": "totalUsers"}, {"name": "eventCount"}]
    filters = {
        expression["filter"]["fieldName"]: expression["filter"]["stringFilter"]
        for expression in body["dimensionFilter"]["andGroup"]["expressions"]
    }
    assert filters == {
        "eventName": {"matchType": "BEGINS_WITH", "value": "abhome_"},
        "hostName": {"matchType": "EXACT", "value": "thehenley.com.au"},
    }


def test_analytics_rows_become_counts_per_side_and_event(report):
    def row(name, users, events):
        return {"dimensionValues": [{"value": name}], "metricValues": [{"value": users}, {"value": events}]}

    response = {"rows": [row("abhome_a_view", "7", "9"), row("abhome_b_form_seen", "2", "3"),
                         row("abhome_c_view", "5", "5"), row("abhome_a_other", "1", "1")]}
    assert report.analytics_counts(response) == {("a", "view"): (7, 9), ("b", "form_seen"): (2, 3)}
    assert report.analytics_counts({}) == {}


def test_analytics_is_printed_beside_the_log(report, tmp_path, capsys, monkeypatch):
    def answer(since):
        assert since == date(2026, 12, 11)
        return {"rows": [{"dimensionValues": [{"value": "abhome_b_view"}],
                          "metricValues": [{"value": "6"}, {"value": "8"}]}]}

    monkeypatch.setattr(report, "fetch_analytics", answer)
    write_log(tmp_path / "logs", [SAMPLE])
    out = run(report, capsys, "--since", "2026-12-11", "--logs", str(tmp_path / "logs"), "--no-store", "--ga")
    assert re.search(r"Saw the home page\s+0\s+1\s+0 \(0\)\s+6 \(8\)", out)
    assert "cross-check" in out


def test_when_google_cannot_be_reached_the_log_is_still_reported(report, tmp_path, capsys, monkeypatch):
    def fail(since):
        raise OSError("Network is unreachable")

    monkeypatch.setattr(report, "fetch_analytics", fail)
    write_log(tmp_path / "logs", [SAMPLE])
    out = run(report, capsys, "--since", "2026-12-11", "--logs", str(tmp_path / "logs"), "--no-store", "--ga")
    assert re.search(r"Saw the home page\s+0\s+1\b", out)
    assert "could not be reached" in out
    assert "Network is unreachable" in out
