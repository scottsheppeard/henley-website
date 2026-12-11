"""Variant B of the home page test ("home-cta"), as committed.

For four weeks the server sends half of the visitors to / variant B instead of
today's home page (A, replica/site/index.html). B is A with a call-to-action
band, a button to the apartments page and the phone number as a link a phone
can dial, after the opening photograph and again after the last section
before the footer. replica/experiments/home-cta/build_variant.py makes B
(b.html) from A and band.html. B has to differ from A by the band and nothing
else: any other difference would be measured as if the band had caused it.

These tests read the committed files. How the band looks is checked in a real
browser, not here.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
HOME = SITE / "index.html"
EXPERIMENT = ROOT / "replica" / "experiments" / "home-cta"
BAND = EXPERIMENT / "band.html"
VARIANT = EXPERIMENT / "b.html"
BUILDER = EXPERIMENT / "build_variant.py"

MARKER_A = b'<meta name="henley-ab-home" content="a">'
MARKER_B = b'<meta name="henley-ab-home" content="b">'
STYLE = re.compile(rb"<style id='henley-ab-home-css'>.*?</style>\n", re.S)
# A band is one section, with the tabs before it, and holds no other section.
BAND_SECTION = re.compile(rb'\t*<section class="[^"]*\bhenley-ab-band\b[^"]*"[^>]*>.*?</section>\n', re.S)
HERO = b'<section class="elementor-section elementor-top-section elementor-element elementor-element-33b0c5d '
SECTION_END = b"</section>\n"
FOOTER = b'<footer data-elementor-type="footer"'
BUTTON_LABEL = b"Explore Luxury Apartments &amp; Book a Tour"


@pytest.fixture(scope="module")
def builder():
    # The directory's name has a hyphen, so it cannot be imported by name.
    spec = importlib.util.spec_from_file_location("build_variant", BUILDER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _links(html: bytes) -> list[tuple[bytes, bytes]]:
    """Each link as (its attributes, its text with tags removed and spaces collapsed)."""
    return [
        (attributes, b" ".join(re.sub(rb"<[^>]+>", b" ", inner).split()))
        for attributes, inner in re.findall(rb"<a\b([^>]*)>(.*?)</a>", html, re.S)
    ]


def test_the_committed_variant_is_what_the_builder_makes(builder):
    assert VARIANT.read_bytes() == builder.build(HOME.read_bytes(), BAND.read_bytes())


def test_check_accepts_the_committed_variant():
    result = subprocess.run([sys.executable, str(BUILDER), "--check"], capture_output=True)
    assert result.returncode == 0, result.stderr
    assert result.stdout == b""


def test_check_refuses_a_stale_variant_and_writes_nothing(builder, tmp_path, monkeypatch):
    stale = VARIANT.read_bytes().replace(BUTTON_LABEL, b"Book a Tour", 1)
    copy = tmp_path / "b.html"
    copy.write_bytes(stale)
    monkeypatch.setattr(builder, "VARIANT", copy)
    assert builder.main(["--check"]) != 0
    assert copy.read_bytes() == stale

    missing = tmp_path / "missing.html"
    monkeypatch.setattr(builder, "VARIANT", missing)
    assert builder.main(["--check"]) != 0
    assert not missing.exists()


def test_without_the_band_its_styles_and_the_marker_b_is_a():
    variant = VARIANT.read_bytes()
    assert len(STYLE.findall(variant)) == 1
    assert len(BAND_SECTION.findall(variant)) == 2
    stripped = BAND_SECTION.sub(b"", STYLE.sub(b"", variant))
    assert stripped.count(MARKER_B) == 1
    assert stripped.replace(MARKER_B, MARKER_A) == HOME.read_bytes()


def test_b_has_two_bands_each_with_the_button_and_the_phone_link():
    variant = VARIANT.read_bytes()
    bands = BAND_SECTION.findall(variant)
    assert len(bands) == 2
    for band in bands:
        (button, label), (call, number) = _links(band)
        assert re.search(rb'\bhref="/luxury-retirement-living/"', button)
        assert re.search(rb'\bdata-ab-cta="tour"', button)
        assert label == BUTTON_LABEL
        # The classes of the page's own "Enquire Today" button, which give it
        # the site's gold button.
        assert re.search(rb'\bclass="elementor-button elementor-button-link elementor-size-sm"', button)
        assert re.search(rb'\bhref="tel:\+61755912111"', call)
        assert b"07 5591 2111" in number
    # The tracker counts a click on anything carrying data-ab-cta as "cta".
    assert variant.count(b"data-ab-cta") == 2


def test_the_bands_follow_the_hero_and_end_the_page_content():
    variant = VARIANT.read_bytes()
    first, second = BAND_SECTION.finditer(variant)
    # The hero is the first section of the page's own content.
    content = variant.index(b'data-elementor-type="wp-page"')
    assert variant.index(b"<section", content) == variant.index(HERO)
    assert first.start() == variant.index(SECTION_END, variant.index(HERO)) + len(SECTION_END)
    # Only the close of the page's content container comes between the second
    # band and the footer template.
    assert variant[second.end() : variant.index(FOOTER)] == b"\t\t\t\t</div>\n\t\t\t\t"


def test_the_marker_says_b():
    variant = VARIANT.read_bytes()
    assert variant.count(MARKER_B) == 1
    assert b'name="henley-ab-home" content="a"' not in variant


def test_the_band_styles_are_in_the_head_and_reach_nothing_else():
    variant = VARIANT.read_bytes()
    (style,) = STYLE.findall(variant)
    assert variant.index(style) < variant.index(b"</head>")
    rules = re.sub(rb"/\*.*?\*/", b"", style[style.index(b">") + 1 : style.rindex(b"</style>")], flags=re.S)
    selectors = [
        selector.strip()
        for group in re.findall(rb"([^{}]+)\{", rules)
        if not group.strip().startswith(b"@media")
        for selector in group.split(b",")
    ]
    assert selectors
    for selector in selectors:
        assert re.match(rb"\.henley-ab-band(__[a-z]+)?(?![\w-])", selector), selector


def test_the_phone_link_is_large_text():
    # The site's blue on white is 4.36:1, short of the 4.5:1 normal text needs
    # and over the 3:1 of large text: 14pt (18.67px) bold or more. Bold is
    # 700 to the checkers (Lighthouse's counts from 700), not 600.
    variant = VARIANT.read_bytes()
    (style,) = STYLE.findall(variant)
    rules = re.sub(rb"/\*.*?\*/", b"", style, flags=re.S)
    (declarations,) = re.findall(rb"\.henley-ab-band \.henley-ab-band__call\{([^}]*)\}", rules)
    size = re.search(rb"(?:^|;)font-size:(\d+(?:\.\d+)?)px(?:;|$)", declarations)
    weight = re.search(rb"(?:^|;)font-weight:(\d+)(?:;|$)", declarations)
    assert size and float(size[1]) >= 18.67, declarations
    assert weight and int(weight[1]) >= 700, declarations


def test_a_and_every_other_page_have_no_band():
    home = HOME.read_bytes()
    for name in (b"henley-ab-band", b"data-ab-cta", b"henley-ab-home-css"):
        assert name not in home, name
    # Only B's button reports "cta".
    for page in SITE.rglob("*.html"):
        assert b"data-ab-cta" not in page.read_bytes(), page


@pytest.mark.parametrize("anchor", ["MARKER", "AFTER_HERO", "BEFORE_FOOTER"])
def test_the_builder_refuses_an_anchor_that_is_missing_or_twice(builder, anchor):
    home, band = HOME.read_bytes(), BAND.read_bytes()
    text = getattr(builder, anchor)
    assert home.count(text) == 1
    with pytest.raises(builder.VariantError):
        builder.build(home.replace(text, b""), band)
    with pytest.raises(builder.VariantError):
        builder.build(home.replace(text, text + text), band)


def test_the_builder_refuses_when_the_section_before_the_second_is_not_the_hero(builder):
    home = HOME.read_bytes()
    assert home.count(HERO) == 1
    with pytest.raises(builder.VariantError):
        builder.build(home.replace(HERO, HERO.replace(b"33b0c5d", b"0000000")), BAND.read_bytes())


def test_the_builder_refuses_a_band_file_without_exactly_one_style_block(builder):
    home, band = HOME.read_bytes(), BAND.read_bytes()
    (style,) = STYLE.findall(band)
    assert band.startswith(style)
    with pytest.raises(builder.VariantError):
        builder.build(home, band[len(style) :])
    with pytest.raises(builder.VariantError):
        builder.build(home, style + band)
