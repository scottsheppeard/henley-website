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
README = ROOT / "replica" / "README.md"

TAG = '<script src="/ab/home-cta.js" defer></script>'
MARKER = '<meta name="henley-ab-home" content="a">'
TRACKED = [
    "index.html",
    "contact/index.html",
    "luxury-retirement-living/index.html",
    "thank-you/index.html",
]

# What the test inserted just before </head>, newlines included, and so what
# ending it removes (replica/README.md, "The home page test (December 2026)").
INSERTED = {
    "index.html": f"\n{MARKER}\n{TAG}\n",
    "contact/index.html": f"\n{TAG}\n",
    "luxury-retirement-living/index.html": f"\n{TAG}\n",
    "thank-you/index.html": f"\n{TAG}\n",
}
# Each page's size and SHA-256 before the test, from manifest.json at commit
# 38f2c5b, the last commit before it.
BEFORE_THE_TEST = {
    "index.html": (92586, "3859bdb2434153f06fbc82f3ebe5e491d24ff2707346f67c28aaecd246b5012a"),
    "contact/index.html": (62929, "688ecde29faed8e937cf266250cfa750233b205416e0bc586846d58093a0e905"),
    "luxury-retirement-living/index.html":
        (81385, "9da958828fa405e1d150ae5be4476cb6b6d22f7da96fda79209827886984f9fd"),
    "thank-you/index.html": (56069, "a1dc0044ae3a5503e1815917914992d6d1b39c375aabfa326684cfc1c5f223f7"),
}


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


def test_removing_what_the_test_inserted_gives_each_page_as_it_was_before():
    for name, inserted in INSERTED.items():
        raw = (SITE / name).read_bytes()
        assert raw.count(inserted.encode()) == 1, name
        restored = raw.replace(inserted.encode(), b"", 1)
        assert (len(restored), hashlib.sha256(restored).hexdigest()) == BEFORE_THE_TEST[name], name


def test_the_readme_gives_those_exact_bytes_to_remove():
    # Written there with each newline as \n: removing only the tags, as the
    # README once said, leaves blank lines, and the pages never come back.
    readme = README.read_text(encoding="utf-8")
    for name, inserted in INSERTED.items():
        written = inserted.replace("\n", "\\n")
        assert f"`{written}`" in readme, name
    # And which commit's manifest entries the pages go back to.
    assert "38f2c5b" in readme
