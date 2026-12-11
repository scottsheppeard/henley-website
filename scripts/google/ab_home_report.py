"""How the home page test ("home-cta") is going. Changes nothing on the site or
in Google; the only file it writes is its own store.

    ~/.venvs/henley-google/bin/python scripts/google/ab_home_report.py --since YYYY-MM-DD [--ga]

For four weeks from December 2026 half of the home page's visitors see today's
page (A) and half the same page with a call-to-action band (B);
replica/README.md, "The home page test (December 2026)", explains the test.
The tracker reports what each visitor does as a beacon to /ab/hit, which the
site answers with nothing: the record is the proxy's access log, which keeps
each request line with its query string. This reads that log and says, per
side, how many visitors saw the home page, how many of them reached a way to
enquire (a phone call, the enquiry form in view, an enquiry sent) and how
many went as far as a phone call or an enquiry, and whether B is reliably
different from A yet.

The proxy keeps about five weeks of logs, so every hit read is also kept in a
store file, merged on every run: time, side, event, visitor id and page only,
never an address or a user agent.

--ga puts Google Analytics' count of the same events beside the log's, as a
cross-check. Only that part needs Google's libraries and this directory's
service account; the rest is the standard library.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import math
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Iterable, NamedTuple
from urllib.parse import parse_qs

EXPERIMENT = "home-cta"
VARIANTS = ("a", "b")
# The contract's events, in the order the report shows them.
EVENTS = ("view", "reached", "call", "form_seen", "enquiry", "cta")
# A visitor has reached a way to enquire if any of their hits is one of these.
# The tracker sends "reached" with the first of the other three, so one lost
# beacon cannot lose the reach.
REACHED = ("reached", "call", "form_seen", "enquiry")
# The second measure: visitors who went further than seeing the form.
FURTHER = ("call", "enquiry")
# 32 hex characters when the server set it, 22 when the tracker had to.
VISITOR_ID = re.compile(r"[A-Za-z0-9_-]{22,32}")
# Page-speed testers (Lighthouse, PageSpeed, GTmetrix) load the page as a
# browser would, tracker and all.
ROBOT = re.compile(r"bot|crawl|spider|headless|python|curl|lighthouse|pagespeed|gtmetrix", re.IGNORECASE)
# The test's days are Brisbane days, and Brisbane has no daylight saving.
BRISBANE = timezone(timedelta(hours=10), "AEST")

LOGS = Path("/mnt/persistent/stor/nginxproxy/data/logs")
LIVE_LOG = "proxy-host-5_access.log"   # dev's is proxy-host-4_access.log
STORE = Path("/mnt/persistent/stor/henley-website-ab/home-cta-hits.csv")
STORE_COLUMNS = ["time", "variant", "event", "id", "path"]
# As common.LIVE_HOSTNAME, which cannot be imported without Google's libraries.
LIVE_HOSTNAME = "thehenley.com.au"

# The test's length. --since plus this is the first day after it.
FOUR_WEEKS = timedelta(days=28)

# Below this many visitors on a side the report names no winner. Fisher's test
# is exact at any size, but on a few days' visitors one family or one member
# of staff trying the site can decide it.
MIN_VISITORS = 30

# Nginx Proxy Manager's line: [time] cache upstream-status status - method
# scheme host "uri" [Client address] [Length n] [Gzip ratio] [Sent-to server]
# "user agent" "referrer". nginx writes a quote inside a field as \x22, so no
# quoted field holds one. The address is matched but never kept.
LINE = re.compile(
    r'\[(?P<time>[^\]]+)\] .*? (?P<method>[A-Z]+) \S+ \S+ "(?P<uri>[^"]*)" \[Client [^\]]*\]'
    r'.* "(?P<agent>[^"]*)" "[^"]*"'
)


class Hit(NamedTuple):
    """One beacon: what a visitor did, on which side, when and on which page."""

    time: datetime
    variant: str
    event: str
    visitor: str
    path: str


# Reading the log


def parse_line(line: str) -> tuple[Hit, str] | None:
    """The hit in one log line and the user agent that sent it, or None if the
    line is not a beacon from this test."""
    if "/ab/hit?" not in line:  # almost every line is something else
        return None
    match = LINE.fullmatch(line.rstrip("\r\n"))
    # sendBeacon and fetch POST; an image GETs.
    if not match or match["method"] not in ("GET", "POST"):
        return None
    address, _, query = match["uri"].partition("?")
    if address != "/ab/hit":
        return None
    fields = parse_qs(query, keep_blank_values=True)

    def one(name: str) -> str | None:
        values = fields.get(name, [])
        return values[0] if len(values) == 1 else None

    variant, event, visitor = one("v"), one("e"), one("id")
    if (one("t") != EXPERIMENT or variant not in VARIANTS or event not in EVENTS
            or visitor is None or not VISITOR_ID.fullmatch(visitor)):
        return None
    try:
        time = datetime.strptime(match["time"], "%d/%b/%Y:%H:%M:%S %z").astimezone(BRISBANE)
    except ValueError:
        return None
    return Hit(time, variant, event, visitor, one("p") or ""), match["agent"]


def is_robot(agent: str) -> bool:
    return ROBOT.search(agent) is not None


def log_files(directory: Path, prefix: str) -> list[Path]:
    """The log and its rotated copies (prefix.1.gz, prefix.2.gz ...), newest first."""
    rotated = re.compile(re.escape(prefix) + r"(?:\.(\d+))?(?:\.gz)?")
    found = []
    for path in directory.iterdir():
        match = rotated.fullmatch(path.name)
        if match and path.is_file():
            found.append((int(match[1] or 0), path))
    return [path for _, path in sorted(found)]


def read_logs(files: Iterable[Path]) -> tuple[set[Hit], int]:
    """Every hit from people in these files, and how many robot hits were left out.

    The robots go here, while the user agent is still at hand: the store does
    not keep it.
    """
    hits, robots = set(), 0
    for path in files:
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", encoding="utf-8", errors="replace") as lines:
            for line in lines:
                parsed = parse_line(line)
                if parsed is None:
                    continue
                hit, agent = parsed
                if is_robot(agent):
                    robots += 1
                else:
                    hits.add(hit)
    return hits, robots


# The store


def load_store(path: Path) -> set[Hit]:
    """Every hit in the store, or none if there is no store yet.

    A row this cannot read stops the run instead of being skipped: the store is
    written back whole, and a skipped row would be lost from it.
    """
    if not path.exists():
        return set()
    hits = set()
    with path.open(newline="", encoding="utf-8") as file:
        rows = csv.reader(file)
        if next(rows, None) != STORE_COLUMNS:
            raise ValueError(f"{path} does not begin with the line {','.join(STORE_COLUMNS)}")
        for row in rows:
            hit = _stored_hit(row)
            if hit is None:
                raise ValueError(f"{path}, line {rows.line_num}, is not a hit this report wrote")
            hits.add(hit)
    return hits


def _stored_hit(row: list[str]) -> Hit | None:
    if len(row) != len(STORE_COLUMNS):
        return None
    time, variant, event, visitor, path = row
    try:
        when = datetime.fromisoformat(time)
    except ValueError:
        return None
    if (when.tzinfo is None or variant not in VARIANTS or event not in EVENTS
            or not VISITOR_ID.fullmatch(visitor)):
        return None
    return Hit(when.astimezone(BRISBANE), variant, event, visitor, path)


def save_store(path: Path, hits: set[Hit]) -> None:
    """Write every hit, oldest first, through a new file that then replaces the
    old one, so that a run stopped part-way leaves the old store whole."""
    new = path.with_name(path.name + ".new")
    with new.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(STORE_COLUMNS)
        for hit in sorted(hits):
            writer.writerow([hit.time.isoformat(), hit.variant, hit.event, hit.visitor, hit.path])
    os.replace(new, path)


# Counting


def start_of(day: date) -> datetime:
    """Midnight at the start of `day`, Brisbane time."""
    return datetime(day.year, day.month, day.day, tzinfo=BRISBANE)


def _per_side() -> dict[str, int]:
    return dict.fromkeys(VARIANTS, 0)


@dataclass
class Tally:
    """Per side, how many visitors did each thing, among those who saw the home page."""

    visitors: dict[str, dict[str, int]] = field(
        default_factory=lambda: {variant: dict.fromkeys(EVENTS, 0) for variant in VARIANTS})
    # Who tapped a phone link or sent an enquiry, among those who saw the home page.
    further: dict[str, int] = field(default_factory=_per_side)
    mixed: int = 0          # with hits on both sides
    # With no home page view in these dates, by the side of their hits.
    without_view: dict[str, int] = field(default_factory=_per_side)


def tally(hits: Iterable[Hit], start: datetime) -> Tally:
    """Count each visitor once per thing they did from `start` on.

    A visitor's side is the side of their first hit; one whose hits name both
    sides cannot be counted on either. Hits from before `start` are not part
    of the test, so a visitor seen on A before it and on B from it is a B
    visitor, not a mixed one. The rate is of those who saw the home page, so
    a visitor with no view in these dates (it came before the start, or its
    beacon was lost) is counted on neither side either. A visitor has
    reached a way to enquire if any of their hits is in REACHED.
    """
    by_visitor = defaultdict(list)
    for hit in hits:
        if hit.time >= start:
            by_visitor[hit.visitor].append(hit)
    counts = Tally()
    for own in by_visitor.values():
        own.sort()
        variant = own[0].variant
        if any(hit.variant != variant for hit in own):
            counts.mixed += 1
            continue
        done = {hit.event for hit in own}
        if "view" not in done:
            counts.without_view[variant] += 1
            continue
        if done.intersection(REACHED):
            done.add("reached")
        for event in done:
            counts.visitors[variant][event] += 1
        if done.intersection(FURTHER):
            counts.further[variant] += 1
    return counts


# Statistics. With about 70 visitors a side a week, small counts are the
# normal case, so each method here is one that stays sensible at 0 of n and
# n of n, and none needs more than the standard library.

Z = NormalDist().inv_cdf(0.975)   # 1.96: 95%, two-sided
POWER = 0.80


def wilson(successes: int, trials: int) -> tuple[float, float]:
    """Wilson's 95% score interval for successes out of trials (trials > 0)."""
    rate = successes / trials
    centre = rate + Z * Z / (2 * trials)
    spread = Z * math.sqrt(rate * (1 - rate) / trials + Z * Z / (4 * trials * trials))
    scale = 1 + Z * Z / trials
    return max(0.0, (centre - spread) / scale), min(1.0, (centre + spread) / scale)


def difference_interval(reached_a: int, visitors_a: int, reached_b: int, visitors_b: int) -> tuple[float, float]:
    """95% interval for B's rate minus A's (both sides need visitors).

    Newcombe's score interval (1998, his method 10), built from each side's
    Wilson interval. The usual plus-or-minus 1.96 standard errors has no width
    at all when a side has none reached, and can run past 100%; this keeps
    within -100 to +100 points and has a fair width on small counts.
    """
    rate_a, rate_b = reached_a / visitors_a, reached_b / visitors_b
    low_a, high_a = wilson(reached_a, visitors_a)
    low_b, high_b = wilson(reached_b, visitors_b)
    difference = rate_b - rate_a
    low = difference - math.sqrt((rate_b - low_b) ** 2 + (high_a - rate_a) ** 2)
    high = difference + math.sqrt((high_b - rate_b) ** 2 + (rate_a - low_a) ** 2)
    return max(-1.0, low), min(1.0, high)


def fisher_exact(table: list[list[int]]) -> float:
    """Two-sided p of Fisher's exact test on [[a, b], [c, d]].

    With the row and column totals fixed, the chance of a table no more likely
    than this one. Each table's weight is a whole number, so ties are exact
    and need no tolerance.
    """
    (a, b), (c, d) = table
    row_1, row_2, column_1 = a + b, c + d, a + c

    def weight(top_left: int) -> int:
        return math.comb(row_1, top_left) * math.comb(row_2, column_1 - top_left)

    observed = weight(a)
    possible = range(max(0, column_1 - row_2), min(row_1, column_1) + 1)
    return sum(w for w in map(weight, possible) if w <= observed) / math.comb(row_1 + row_2, column_1)


def visitors_needed(rate: float) -> int | None:
    """Visitors per side to see B at double A's `rate`, 80% of the time, at 5% two-sided.

    Fleiss, Tytun and Ury's (1980) formula: the normal approximation with a
    continuity correction, which tracks Fisher's exact test, the test this
    report uses. None when there is no rate to double or it cannot double.
    """
    if not 0 < rate < 0.5:
        return None
    low, high = rate, 2 * rate
    mean = (low + high) / 2
    gap = high - low
    z_power = NormalDist().inv_cdf(POWER)
    n = (Z * math.sqrt(2 * mean * (1 - mean))
         + z_power * math.sqrt(low * (1 - low) + high * (1 - high))) ** 2 / gap ** 2
    return math.ceil(n / 4 * (1 + math.sqrt(1 + 4 / (n * gap))) ** 2)


def _table(counts: Tally) -> list[list[int]]:
    """Reached and not, per side."""
    return [[counts.visitors[v]["reached"], counts.visitors[v]["view"] - counts.visitors[v]["reached"]]
            for v in VARIANTS]


# What it says


def _many(number: int, thing: str) -> str:
    return f"{number} {thing}" if number == 1 else f"{number} {thing}s"


def _visitors(number: int) -> str:
    return _many(number, "visitor")


def _percent(rate: float) -> str:
    return f"{100 * rate:.1f}%"


def _in_points(share: float) -> float:
    """A share as percentage points, rounded as printed: the sentences reason
    from the numbers the reader sees, so they cannot disagree with them."""
    return float(f"{100 * share:.1f}")


def _points(points: float) -> str:
    """Signed, except zero, which rounding can otherwise print as "-0.0"."""
    return "0.0 points" if points == 0 else f"{points:+.1f} points"


def _interval(reached_a: int, seen_a: int, reached_b: int, seen_b: int) -> tuple[float, float]:
    """The 95% interval for B minus A, in points, as printed."""
    low, high = difference_interval(reached_a, seen_a, reached_b, seen_b)
    return _in_points(low), _in_points(high)


def _p(p: float) -> str:
    """p to two figures, or more if two would put it on the other side of
    0.05 or on it: the verdict draws its line there, and a p shown as "0.05"
    beside either verdict reads as a mistake."""
    if p < 0.001:
        return "less than 0.001"
    for figures in range(2, 18):
        shown = f"{p:.{figures}g}"
        if (float(shown) < 0.05) == (p < 0.05) and (float(shown) != 0.05 or p == 0.05):
            return shown
    return repr(p)


def conclusion(counts: Tally, four_weeks_up: bool = False) -> list[str]:
    """One or two plain sentences for the owner: is there a reliable difference
    yet, and if not, what the numbers say about B doubling A's rate.

    Two numbers above it speak to the difference: Fisher's p and the 95%
    interval. A winner is named only when both say so, and "small enough to
    be chance" only when neither does. Near the line they can disagree either
    way (the interval is a little less cautious than Fisher's test, and is
    printed to 0.1 point); the verdict is then "on the borderline", leaning
    to the side with the higher printed rate, and says nothing about chance;
    before the four weeks are up it asks for them, and once they are
    (`four_weeks_up`) it says there is nothing reliable to act on. Every
    figure a sentence uses is the figure as printed, so that no sentence
    contradicts the numbers above it; replica/tests/test_home_cta_report.py
    checks that on some 24,000 tables.
    """
    (reached_a, missed_a), (reached_b, missed_b) = _table(counts)
    seen_a, seen_b = reached_a + missed_a, reached_b + missed_b
    if not seen_a and not seen_b:
        return ["Nothing to report yet: no visitor to the home page has been counted in these dates."]
    early = min(seen_a, seen_b) < MIN_VISITORS
    if early:
        verdict = (f"Too early to tell: A has had {_visitors(seen_a)} and B {seen_b}, and a fair "
                   f"comparison needs at least {MIN_VISITORS} on each side.")
    else:
        low, high = _interval(reached_a, seen_a, reached_b, seen_b)
        fisher = fisher_exact(_table(counts)) < 0.05
        interval = low > 0 or high < 0
        # The side with the higher rate as printed; the unrounded rates only
        # break a tie in print.
        rate_a, rate_b = reached_a / seen_a, reached_b / seen_b
        leader = "B" if (_in_points(rate_b), rate_b) > (_in_points(rate_a), rate_a) else "A"
        if fisher and interval:
            return [f"{leader} is reliably ahead: a larger share of its visitors reached a way to enquire, "
                    f"and a gap this large is unlikely to be chance."]
        if fisher or interval:
            # How many visitors it would take to confirm a doubling would
            # read here as what it takes to settle the lean.
            lean = (f"On the borderline, leaning towards {leader}: a larger share of {leader}'s visitors "
                    f"reached a way to enquire, but the result is not yet reliable enough to act on.")
            if four_weeks_up:
                return [lean, "The four weeks are up and the result is still on the borderline, so there "
                              "is no reliable difference to act on: keep whichever version is preferred on "
                              "other grounds, or run the test longer."]
            return [lean, "Keep the test running to the end of its four weeks, then look again."]
        verdict = "No reliable difference yet: the gap between A and B is small enough to be chance."
    if not seen_a:
        return [verdict]
    if not reached_a:
        return [verdict, "None of A's visitors has reached a way to enquire yet, so there is no rate "
                         "to double, and no telling yet how many more visitors a comparison needs."]
    rate = reached_a / seen_a
    needed = visitors_needed(rate)
    if needed is None:
        return [verdict, f"A's rate is already {_percent(rate)}, half or more, so B cannot double it."]
    needed = max(needed, MIN_VISITORS)
    rates = f"(from {_percent(rate)} to {_percent(2 * rate)})"
    # B at double A's rate is B ahead by the gap between those two printed
    # rates. Above the whole interval, a doubling can be called unlikely, and
    # the interval's upper end is how far ahead B might be. Not while it is
    # too early: the verdict has just said so.
    doubling = round(_in_points(2 * rate) - _in_points(rate), 1)
    if not early and high < doubling:
        unlikely = f"B doubling A's rate {rates} now looks unlikely"
        if high <= 0:
            return [verdict, unlikely + "."]
        return [verdict, f"{unlikely}: if B is better, it is probably by no more than {high:.1f} points."]
    more = needed - min(seen_a, seen_b)
    if more > 0:
        return [verdict, f"Confirming B doubling A's rate {rates} would take about {needed} visitors on "
                         f"each side, so about {more} more."]
    # Enough visitors that a doubling would usually have shown, yet the
    # interval still reaches it: more visitors, not a conclusion.
    return [verdict, f"Each side has the {needed} or so visitors a doubling of A's rate {rates} usually "
                     f"takes to show, but the numbers still allow one: B could be up to {high:.1f} points "
                     f"ahead, so the test needs more visitors to settle it."]


# Each row: its label, and the event counted, "further" for the second
# measure, or (key,) for that row's count as a share of those who saw the
# home page.
ROWS = (
    ("Saw the home page", "view"),
    ("Reached a way to enquire", "reached"),
    ("  as a share of those who saw it", ("reached",)),
    ("Tapped a phone link or sent an enquiry", "further"),
    ("  as a share of those who saw it", ("further",)),
    ("Clicked a phone link", "call"),
    ("Had the enquiry form in view", "form_seen"),
    ("Sent an enquiry", "enquiry"),
    ("Clicked the band's button (B only)", "cta"),
)
LABEL = 40   # the width of the labels' column

# Printed last, under the verdict: why the second measure is there.
SECOND_MEASURE = ("Seeing the enquiry form counts as reaching a way to enquire, and following either "
                  "version's button brings the form into view, so \"Tapped a phone link or sent an "
                  "enquiry\" shows the visitors who went further.")


def _count(counts: Tally, variant: str, key: str) -> int:
    return counts.further[variant] if key == "further" else counts.visitors[variant][key]


def results(counts: Tally, analytics: dict | str | None = None, four_weeks_up: bool = False) -> list[str]:
    """The table, the comparison and the conclusion, as lines.

    `analytics` is Analytics' (users, events) per side and event to show
    beside the log's counts, or why Google could not be reached, or None when
    it was not asked for. `four_weeks_up` is whether the test's four weeks
    are over.
    """
    beside = isinstance(analytics, dict)
    lines = [f"{'':{LABEL}}{'A':>8}{'B':>8}" + (f"{'Analytics A':>14}{'Analytics B':>14}" if beside else "")]
    for label, key in ROWS:
        if isinstance(key, tuple):
            cells = [_percent(_count(counts, v, key[0]) / counts.visitors[v]["view"])
                     if counts.visitors[v]["view"] else "-" for v in VARIANTS]
            lines.append(f"{label:{LABEL}}" + "".join(f"{cell:>8}" for cell in cells))
            continue
        line = f"{label:{LABEL}}" + "".join(f"{_count(counts, v, key):>8}" for v in VARIANTS)
        # Analytics counts events, so it has nothing to put beside the second
        # measure, which is a count of visitors who did either of two things.
        if beside and key in EVENTS:
            line += "".join(f"{'%d (%d)' % analytics.get((v, key), (0, 0)):>14}" for v in VARIANTS)
        lines.append(line)
    if beside:
        lines.append(f"Analytics A and B: users (events) in Google Analytics on {LIVE_HOSTNAME}, a "
                     f"cross-check only:")
        lines.append("it misses visitors who block it and runs a day or two behind. The log is the record.")
    elif analytics is not None:
        lines.append(f"Analytics cross-check: Google could not be reached ({analytics}).")
        lines.append("The numbers above are from the log alone.")
    lines.append("")

    (reached_a, missed_a), (reached_b, missed_b) = _table(counts)
    seen_a, seen_b = reached_a + missed_a, reached_b + missed_b
    if seen_a and seen_b:
        low, high = _interval(reached_a, seen_a, reached_b, seen_b)
        p = fisher_exact(_table(counts))
        # From the two rates as printed, so it is always their difference as
        # the reader sees them; the interval and Fisher's p are unchanged.
        difference = round(_in_points(reached_b / seen_b) - _in_points(reached_a / seen_a), 1)
        lines.append(f"B minus A: {_points(difference)}, and the true "
                     f"difference is likely between {_points(low)} and {_points(high)} (95% interval).")
        lines.append(f"Chance of a gap at least this large if A and B were really the same: p = {_p(p)} "
                     f"(Fisher's exact test, two-sided).")
    else:
        lines.append("B minus A: not yet, until both sides have visitors.")
    if counts.mixed:
        lines.append(f"Mixed: {_visitors(counts.mixed)} with hits on both sides, counted on neither.")
    if any(counts.without_view.values()):
        lines.append(f"Not counted: {_visitors(counts.without_view['a'])} on A and "
                     f"{counts.without_view['b']} on B with no home page view in these dates.")
    return lines + [""] + conclusion(counts, four_weeks_up) + ["", SECOND_MEASURE]


# Google Analytics, the cross-check


def analytics_request(since: date) -> dict:
    """One runReport: this test's events on the live site, from `since` to today."""
    return {
        "dateRanges": [{"startDate": since.isoformat(), "endDate": "today"}],
        "dimensions": [{"name": "eventName"}],
        "metrics": [{"name": "totalUsers"}, {"name": "eventCount"}],
        "dimensionFilter": {"andGroup": {"expressions": [
            {"filter": {"fieldName": "eventName",
                        "stringFilter": {"matchType": "BEGINS_WITH", "value": "abhome_"}}},
            {"filter": {"fieldName": "hostName",
                        "stringFilter": {"matchType": "EXACT", "value": LIVE_HOSTNAME}}},
        ]}},
    }


def analytics_counts(response: dict) -> dict[tuple[str, str], tuple[int, int]]:
    """(users, events) per side and event, from abhome_<side>_<event> rows."""
    counts = {}
    for row in response.get("rows", []):
        name = re.fullmatch(r"abhome_([ab])_(\w+)", row["dimensionValues"][0]["value"])
        if name and name[2] in EVENTS:
            users, events = (int(metric["value"]) for metric in row["metricValues"])
            counts[(name[1], name[2])] = (users, events)
    return counts


def fetch_analytics(since: date) -> dict:
    """Ask Analytics for this test's events. Reads only."""
    # Here and not at the top: common needs Google's libraries, and only --ga does.
    from common import PROPERTY, service

    data = service("analyticsdata", "v1beta", "analytics.readonly")
    return data.properties().runReport(property=PROPERTY, body=analytics_request(since)).execute()


def now() -> datetime:
    """The time now, in Brisbane: the tests set it."""
    return datetime.now(BRISBANE)


def day(text: str) -> date:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError(text)
    return date.fromisoformat(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="How the home page test is going, from the proxy's access log.")
    parser.add_argument("--since", required=True, type=day, metavar="YYYY-MM-DD",
                        help="the test's first day, Brisbane time")
    parser.add_argument("--logs", type=Path, default=LOGS, help=f"the proxy's logs (default {LOGS})")
    parser.add_argument("--prefix", default=LIVE_LOG,
                        help=f"the site's access log (default {LIVE_LOG}, live; dev's is proxy-host-4_access.log)")
    keep = parser.add_mutually_exclusive_group()
    keep.add_argument("--store", type=Path, help=f"where every hit read is kept (default {STORE}, live only)")
    keep.add_argument("--no-store", action="store_true", help="keep nothing")
    parser.add_argument("--ga", action="store_true", help="Google Analytics' counts beside, as a cross-check")
    args = parser.parse_args(argv)

    if args.store is None and not args.no_store:
        # The default store is the live site's four-week record: no other
        # log's hits may go into it.
        if (args.logs, args.prefix) != (LOGS, LIVE_LOG):
            parser.error("the default store is the live site's; with another log, give --store FILE or --no-store")
        args.store = STORE

    try:
        files = log_files(args.logs, args.prefix)
    except OSError as error:
        parser.error(f"cannot read {args.logs}: {error}")
    if not files:
        parser.error(f"no {args.prefix} in {args.logs}")
    read, robots = read_logs(files)

    since = args.since
    end = since + FOUR_WEEKS
    four_weeks_up = now() >= start_of(end)
    older = len(files) - 1
    lines = [
        f'Home page test "{EXPERIMENT}", from {since:%A} {since.day} {since:%B %Y} (Brisbane time)',
        f"Its four weeks {'were' if four_weeks_up else 'are'} up on {end:%A} {end.day} {end:%B %Y}.",
        f"Log: {files[0].name}"
        + (f" and {older} rotated {'copy' if older == 1 else 'copies'}" if older else "")
        + f", in {args.logs}: {_many(len(read), 'hit')} from this test, all dates"
        + (f" ({robots} from robots left out)" if robots else ""),
    ]
    hits = read
    if args.store:
        try:
            stored = load_store(args.store)
            hits = stored | read
            if len(hits) > len(stored):
                save_store(args.store, hits)
        except (OSError, ValueError) as error:
            sys.exit(f"ab_home_report.py: the store is as it was: {error}")
        lines.append(f"Store: {args.store}, {_many(len(hits), 'hit')}, {len(hits) - len(stored)} of them new")
    else:
        lines.append("Store: none (--no-store)")

    analytics = None
    if args.ga:
        try:
            analytics = analytics_counts(fetch_analytics(since))
        except Exception as error:  # whatever stops Google, the log's part still prints
            analytics = f"{type(error).__name__}: {error}"[:300]

    print("\n".join(lines + [""] + results(tally(hits, start_of(since)), analytics, four_weeks_up)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
