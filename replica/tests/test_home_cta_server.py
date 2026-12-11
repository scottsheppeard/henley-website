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
    file_variable = re.search(r"^\s*try_files\s+(\$\w+)\s+=404;", home, re.M).group(1)
    files = _block(_code(HTTP_CONF), r"map\s+\$ab_home_variant\s+" + re.escape(file_variable))
    served = dict(re.findall(r"^\s*([ab])\s+(\S+);", files, re.M))
    assert {variant: root + path for variant, path in served.items()} == {
        "a": f"{WEB_ROOT}/index.html",
        "b": B_IN_IMAGE,
    }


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
    cookies = re.findall(r'"(henley_ab_(?:home|id)=[^"]*)"', code)
    assert sorted(cookie.split("=")[0] for cookie in cookies) == ["henley_ab_home", "henley_ab_id"]
    for cookie in cookies:
        assert cookie == cookie.split(";")[0] + ATTRIBUTES, cookie
    assert "henley_ab_id=$request_id;" in code
    assert "httponly" not in code.lower()


def test_no_user_agent_decides_anything():
    # Googlebot is a visitor like any other: it gets a variant at random and
    # sees what a visitor on that side sees.
    for path in (HTTP_CONF, SERVER_CONF):
        code = _code(path).lower()
        for word in ("user_agent", "ancient_browser", "modern_browser", "msie_", "googlebot", "crawl", "spider"):
            assert word not in code, (path.name, word)
