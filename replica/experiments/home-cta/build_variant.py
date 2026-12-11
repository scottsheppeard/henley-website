#!/usr/bin/env python3
"""
build_variant.py — make variant B of the home page test from the home page.

B is the home page (replica/site/index.html, variant A) with three changes and
nothing else: its marker says "b" instead of "a"; the band's style block from
band.html is added to the head; and the band from band.html is added twice,
after the hero (the opening photograph) and after the page's last section,
before the footer. Built rather than edited by hand so that B cannot drift
from A: an edit to the home page is an edit to both once this is run again,
and the tests fail until it is.

    python3 replica/experiments/home-cta/build_variant.py            # writes b.html beside this file
    python3 replica/experiments/home-cta/build_variant.py --check    # writes nothing; exits 1 if b.html is out of date

Works on bytes: the home page mixes line endings, and B keeps them as they are.
Standard library only.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = HERE.parent.parent / "site" / "index.html"
BAND = HERE / "band.html"
VARIANT = HERE / "b.html"

MARKER = b'<meta name="henley-ab-home" content="a">'
MARKER_B = b'<meta name="henley-ab-home" content="b">'
SECTION_END = b"\t\t</section>\n"
# The hero: the page's first section, the photograph with the logo.
HERO = b'<section class="elementor-section elementor-top-section elementor-element elementor-element-33b0c5d '
# The hero's closing tag and the opening of the section after it.
AFTER_HERO = (
    SECTION_END
    + b'\t\t\t\t<section class="elementor-section elementor-top-section elementor-element elementor-element-2d4d678 '
)
# The last section's closing tag, the close of the page's content container,
# and the start of the footer template.
BEFORE_FOOTER = SECTION_END + b"\t\t\t\t</div>\n" + b'\t\t\t\t<footer data-elementor-type="footer" '
# band.html is the style block, then the band.
STYLE_START = b"<style id='henley-ab-home-css'>\n"
STYLE_END = b"</style>\n"


class VariantError(Exception):
    """B cannot be built exactly as intended; stop rather than write a wrong one."""


def _once(text: bytes, anchor: bytes, where: str) -> int:
    count = text.count(anchor)
    if count != 1:
        raise VariantError(f"{where}: expected {anchor!r} once, found it {count} times")
    return text.index(anchor)


def build(home: bytes, band: bytes) -> bytes:
    """B, from the home page's bytes and band.html's bytes."""
    if not band.startswith(STYLE_START):
        raise VariantError(f"band.html: expected it to start with {STYLE_START!r}")
    style_end = _once(band, STYLE_END, "band.html") + len(STYLE_END)
    style, section = band[:style_end], band[style_end:]

    _once(home, MARKER, "home page")
    after_hero = _once(home, AFTER_HERO, "home page")
    # The anchor names the section after the hero; make sure the section it
    # closes is the hero, not one added between them since.
    if not home.startswith(HERO, home.rfind(b"<section ", 0, after_hero)):
        raise VariantError("home page: the section before the second one is not the hero")
    _once(home, BEFORE_FOOTER, "home page")

    variant = home.replace(MARKER, style + MARKER_B, 1)
    variant = variant.replace(AFTER_HERO, SECTION_END + section + AFTER_HERO[len(SECTION_END):], 1)
    return variant.replace(BEFORE_FOOTER, SECTION_END + section + BEFORE_FOOTER[len(SECTION_END):], 1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true",
                        help="write nothing; exit 1 if b.html differs from what would be built")
    args = parser.parse_args(argv)
    try:
        built = build(HOME.read_bytes(), BAND.read_bytes())
    except VariantError as error:
        print(f"cannot build variant B: {error}", file=sys.stderr)
        return 1
    if args.check:
        if not VARIANT.exists() or VARIANT.read_bytes() != built:
            print(f"{VARIANT} is out of date: run python3 {Path(__file__).resolve()}", file=sys.stderr)
            return 1
        return 0
    VARIANT.write_bytes(built)
    return 0


if __name__ == "__main__":
    sys.exit(main())
