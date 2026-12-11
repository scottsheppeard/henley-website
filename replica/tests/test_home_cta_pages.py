"""The home page test's script tag and variant marker, in the committed pages.

Four pages load the test's tracker (replica/experiments/home-cta/track.js,
served at /ab/home-cta.js): the home page, where the two variants are, and the
three pages where a visitor reaches a way to enquire. A tag missing from one of
them loses that page's events for four weeks without any error; a tag on any
other page reports what the test does not measure. The marker tells the
tracker which variant the home page in front of it is, so a visitor whose
cookie disagrees is not counted.

These tests read the committed pages. What the tracker does is tested in
home-cta-track.test.mjs.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
MANIFEST = ROOT / "replica" / "manifest.json"

TAG = '<script src="/ab/home-cta.js" defer></script>'
MARKER = '<meta name="henley-ab-home" content="a">'
TRACKED = [
    "index.html",
    "contact/index.html",
    "luxury-retirement-living/index.html",
    "thank-you/index.html",
]


def _read(path: Path) -> str:
    # Read as bytes: a few of the exported pages mix line endings, and text
    # mode would quietly rewrite them.
    return path.read_bytes().decode("utf-8")


def _pages() -> dict[str, str]:
    return {page.relative_to(SITE).as_posix(): _read(page) for page in sorted(SITE.rglob("*.html"))}


def test_each_tracked_page_loads_the_tracker_once():
    pages = _pages()
    for name in TRACKED:
        assert pages[name].count(TAG) == 1, name


def test_the_tag_closes_the_head():
    # Deferred, so it runs after the page is parsed: on /thank-you/ that is
    # after the page's own enquiry_submitted script, which it reads.
    pages = _pages()
    for name in TRACKED:
        assert pages[name].count("</head>") == 1, name
        assert re.search(re.escape(TAG) + r"\s*</head>", pages[name]), name


def test_no_other_page_loads_the_tracker():
    loading = sorted(name for name, page in _pages().items() if "/ab/home-cta.js" in page)
    assert loading == sorted(TRACKED)


def test_only_the_home_page_carries_the_marker_and_it_says_a():
    # Variant B is built from this page with the marker changed to "b"; the
    # committed home page is A.
    pages = _pages()
    assert pages["index.html"].count(MARKER) == 1
    assert [name for name, page in pages.items() if "henley-ab-home" in page] == ["index.html"]
    assert re.search(re.escape(MARKER) + r"\s*" + re.escape(TAG) + r"\s*</head>", pages["index.html"])


def test_the_manifest_records_the_tracked_pages_as_they_now_are():
    entries = {entry["file"]: entry for entry in json.loads(MANIFEST.read_text())["files"]}
    for name in TRACKED:
        raw = (SITE / name).read_bytes()
        assert entries[name]["bytes"] == len(raw), name
        assert entries[name]["sha256"] == hashlib.sha256(raw).hexdigest(), name
