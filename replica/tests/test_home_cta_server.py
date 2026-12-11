"""The home page test's server half, in the committed nginx files and Dockerfile.

The server splits visitors to / between A (replica/site/index.html) and B
(replica/experiments/home-cta/b.html), keeps them there with a cookie, serves
the tracker at /ab/home-cta.js and answers its beacon at /ab/hit. Two conf
files do it: deploy/experiment-home-cta.http.conf at nginx's http level and
deploy/experiment-home-cta.conf in the server block. A file the image does not
copy, or a conf the main file does not include, fails the image build at best
and at worst leaves the test half-running, so these pin the wiring. They also
pin the two things a later edit could quietly break: the security headers on
every location the test adds (nginx drops them from any location that adds a
header of its own) and the cookies' attributes.

What a running server does is scripts/check-home-cta.sh.
"""

from __future__ import annotations

import re
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deploy"
MAIN_CONF = DEPLOY / "nginx.replica.conf"
HTTP_CONF = DEPLOY / "experiment-home-cta.http.conf"
SERVER_CONF = DEPLOY / "experiment-home-cta.conf"
DOCKERFILE = DEPLOY / "Dockerfile.replica"

CONF_DIR = "/etc/nginx/conf.d"
SECURITY_INCLUDE = f"include {CONF_DIR}/security-headers.conf;"
WEB_ROOT = "/usr/share/nginx/html"
B_IN_IMAGE = "/usr/share/nginx/experiments/home-cta/b.html"
TRACKER_IN_IMAGE = "/usr/share/nginx/experiments/home-cta/track.js"
ATTRIBUTES = "; Path=/; Max-Age=3024000; Secure; SameSite=Lax"


def _code(path: Path) -> str:
    """The file without its comments, so a word in a comment proves nothing."""
    return re.sub(r"#[^\n]*", "", path.read_text(encoding="utf-8"))


def _body(text: str, start: int) -> str:
    """The body of the block whose `{` is just before `start`."""
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[start:i - 1]


def _block(text: str, opening: str) -> str:
    """The body of the first block that opens with the pattern `opening`."""
    start = re.search(opening + r"\s*\{", text)
    assert start, f"no block {opening!r}"
    return _body(text, start.end())


def _locations(text: str) -> dict[str, str]:
    """Each `location` in the text, by what it matches, mapped to its body."""
    return {
        match.group(1): _body(text, match.end())
        for match in re.finditer(r"\blocation\s+([^{;]+?)\s*\{", text)
    }


def _copies() -> dict[str, str]:
    """Each file the Dockerfile copies from the build context, mapped to where
    it lands in the image."""
    copies = {}
    for line in DOCKERFILE.read_text(encoding="utf-8").splitlines():
        words = line.split()
        if not words or words[0] != "COPY":
            continue
        args = [word for word in words[1:] if not word.startswith("--")]
        *sources, target = args
        for source in sources:
            if target.endswith("/"):
                copies[source] = target + PurePosixPath(source).name
            else:
                copies[source] = target
    return copies


def test_the_main_conf_includes_each_half_at_its_level():
    code = _code(MAIN_CONF)
    http = _block(code, r"\bhttp")
    server = _block(http, r"\bserver")
    outside_server = http.replace(server, "")
    http_include = f"include {CONF_DIR}/experiment-home-cta.http.conf;"
    server_include = f"include {CONF_DIR}/experiment-home-cta.conf;"
    assert code.count(http_include) == 1
    assert outside_server.count(http_include) == 1
    assert code.count(server_include) == 1
    assert server.count(server_include) == 1


def test_the_image_copies_both_conf_files_where_they_are_included_from():
    copies = _copies()
    assert copies["deploy/experiment-home-cta.http.conf"] == f"{CONF_DIR}/experiment-home-cta.http.conf"
    assert copies["deploy/experiment-home-cta.conf"] == f"{CONF_DIR}/experiment-home-cta.conf"


def test_the_image_puts_b_and_the_tracker_outside_the_web_root():
    # Outside the web root, so no address but the ones the conf gives them can
    # reach them: B only through /, and /ab/ stays a 404.
    copies = _copies()
    assert copies["replica/experiments/home-cta/b.html"] == B_IN_IMAGE
    assert copies["replica/experiments/home-cta/track.js"] == TRACKER_IN_IMAGE
    for source, target in copies.items():
        if source.startswith("replica/experiments"):
            assert not target.startswith(WEB_ROOT + "/"), source


def test_the_image_checks_the_config_after_copying_it():
    text = DOCKERFILE.read_text(encoding="utf-8")
    check = text.index("RUN nginx -t")
    for source in ("deploy/experiment-home-cta.http.conf", "replica/experiments/home-cta/b.html"):
        assert text.index(source) < check, source


def test_the_home_page_serves_a_and_b_from_where_the_image_puts_them():
    home = _locations(_code(SERVER_CONF))["= /"]
    root = re.search(r"^\s*root\s+(\S+);", home, re.M).group(1)
    # Should B ever be missing from the image, / falls back to A, in this same
    # location with these headers, rather than to the 404 page.
    file_variable, fallback = re.search(r"^\s*try_files\s+(\$\w+)\s+(/\S+)\s+=404;", home, re.M).groups()
    assert root + fallback == f"{WEB_ROOT}/index.html"
    files = _block(_code(HTTP_CONF), r"map\s+\$ab_home_variant\s+" + re.escape(file_variable))
    served = dict(re.findall(r"^\s*([ab])\s+(\S+);", files, re.M))
    assert {variant: root + path for variant, path in served.items()} == {
        "a": f"{WEB_ROOT}/index.html",
        "b": B_IN_IMAGE,
    }


def test_the_image_gives_b_a_modification_time_of_its_own():
    # A and B share one address. A client that revalidates with only
    # If-Modified-Since would be told 304 for the other variant's copy if the
    # two had the same time, which a checkout that writes both in one second
    # makes likely. B's is A's plus one second, set as root before the image
    # drops to the nginx user, and A's is left alone.
    lines = DOCKERFILE.read_text(encoding="utf-8").replace("\\\n", " ").splitlines()
    runs = [n for n, line in enumerate(lines) if line.startswith("RUN ") and "touch" in line]
    assert len(runs) == 1
    (run,) = runs
    command = " ".join(lines[run].split())
    assert command == (
        f'RUN touch -d "@$(( $(stat -c %Y {WEB_ROOT}/index.html) + 1 ))" {B_IN_IMAGE}'
    ), command
    copy_b = next(n for n, line in enumerate(lines) if line.startswith("COPY ") and "b.html" in line)
    user = lines.index("USER nginx")
    assert copy_b < run < user


def test_the_tracker_is_served_from_where_the_image_puts_it():
    tracker = _locations(_code(SERVER_CONF))["= /ab/home-cta.js"]
    assert re.search(r"^\s*alias\s+" + re.escape(TRACKER_IN_IMAGE) + ";", tracker, re.M)


def test_the_test_answers_at_exactly_three_addresses():
    assert set(_locations(_code(SERVER_CONF))) == {"= /", "= /ab/home-cta.js", "= /ab/hit"}
    assert "location" not in _code(HTTP_CONF)


def test_every_location_that_adds_a_header_includes_the_security_headers():
    for match, body in _locations(_code(SERVER_CONF)).items():
        if "add_header" in body:
            assert body.count(SECURITY_INCLUDE) == 1, match


def test_each_cookie_is_set_with_exactly_the_contracts_attributes():
    code = _code(HTTP_CONF) + _code(SERVER_CONF)
    cookies = re.findall(r'"(henley_ab_\w+=[^"]*)"', code)
    assert sorted(cookie.split("=")[0] for cookie in cookies) == ["henley_ab_home", "henley_ab_id", "henley_ab_skip"]
    for cookie in cookies:
        assert cookie == cookie.split(";")[0] + ATTRIBUTES, cookie
    assert "henley_ab_id=$request_id;" in code
    assert '"henley_ab_skip=1;' in code
    assert "httponly" not in code.lower()


def _set_cookie_map(name: str) -> tuple[str, str, str]:
    """The map that makes the Set-Cookie value for cookie `name`: what it reads,
    the variable it makes, and its body."""
    code = _code(HTTP_CONF)
    for match in re.finditer(r'\bmap\s+("[^"]*"|\S+)\s+(\$\w+)\s*\{', code):
        body = _body(code, match.end())
        if f'"{name}=' in body:
            return match.group(1), match.group(2), body
    raise AssertionError(f"no map sets {name}")


def test_only_a_preview_sets_the_not_counted_cookie_and_then_no_other():
    # A preview marks the browser as not counted, for the rest of the test;
    # nothing else may, or ordinary visitors would drop out of it.
    source, variable, body = _set_cookie_map("henley_ab_skip")
    assert source == "$ab_home_preview"
    entries = dict(re.findall(r'^\s*("[^"]*"|\S+)\s+("[^"]*"|\S+);', body, re.M))
    assert entries.pop("default") == '""'
    assert list(entries) == ['"~^[ab]$"']
    # Each of the other two cookies is set only when there is no preview.
    for name in ("henley_ab_home", "henley_ab_id"):
        source, _, body = _set_cookie_map(name)
        assert source.startswith('"$ab_home_preview|'), name
        assert re.findall(r'^\s*("[^"]*")\s+"henley_ab_', body, re.M) == ['"|"'], name
    home = _locations(_code(SERVER_CONF))["= /"]
    assert re.findall(r"^\s*add_header\s+Set-Cookie\s+(\$\w+);", home, re.M).count(variable) == 1


def test_no_user_agent_decides_anything():
    # Googlebot is a visitor like any other: it gets a variant at random and
    # sees what a visitor on that side sees.
    for path in (HTTP_CONF, SERVER_CONF):
        code = _code(path).lower()
        for word in ("user_agent", "ancient_browser", "modern_browser", "msie_", "googlebot", "crawl", "spider"):
            assert word not in code, (path.name, word)
