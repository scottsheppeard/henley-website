"""The staff training pages: public, unlinked, and carried by both sites.

`public/training/` holds self-contained training modules that staff reach by
an address they are given (the first is /training/fire/). Nothing on the site
links to them. These tests pin what can be checked from the files; the headers
a running site sends are checked by scripts/check-training.sh.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "public" / "training" / "fire" / "index.html"
LOCATION = ROOT / "deploy" / "training.conf"
SITE = ROOT / "replica" / "site"


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _visible_text() -> str:
    """The module without its embedded photo, which is base64 and matches anything."""
    return re.sub(r"data:image[^\"']+", "", _text(MODULE))


def test_the_fire_module_is_in_the_folder_both_sites_publish():
    assert MODULE.is_file()
    assert "Fire Safety at The Henley" in _text(MODULE)


def test_the_module_asks_search_engines_to_stay_out():
    assert re.search(
        r'<meta\s+name="robots"\s+content="[^"]*noindex[^"]*"', _text(MODULE)
    )


def test_the_public_copy_names_no_internal_extension():
    # Internal extension numbers stay off the public site (Scott, 9 Dec 2026).
    text = _visible_text()
    assert not re.search(r"reception on \d", text, flags=re.I)
    assert not re.search(r"\bext(ension)?\.?\s*\d{3,5}\b", text, flags=re.I)
    # The instruction itself is still there, without the number.
    assert "Contact Reception: say where the fire is" in text


def test_the_public_photo_no_longer_shows_the_floor_plan():
    # Blake's photo was 640x898 and showed the Level 2 evacuation diagram above
    # the call point. The public copy is cropped to the call point: much
    # smaller, and wider than it is tall.
    import base64
    import struct

    match = re.search(r"data:image/jpeg;base64,([A-Za-z0-9+/=]+)", _text(MODULE))
    assert match
    raw = base64.b64decode(match.group(1))
    # Walk the JPEG segments to the start-of-frame marker for the dimensions.
    i, width, height = 2, None, None
    while i < len(raw):
        marker, length = raw[i + 1], struct.unpack(">H", raw[i + 2 : i + 4])[0]
        if 0xC0 <= marker <= 0xC3:
            height, width = struct.unpack(">HH", raw[i + 5 : i + 9])
            break
        i += 2 + length
    assert width and height
    assert width > height
    assert height <= 320


def test_the_record_still_goes_to_reception_by_email():
    assert "mailto:reception@thehenley.com.au" in _text(MODULE)


def test_the_location_keeps_it_out_of_search_and_gives_it_its_own_policy():
    conf = _text(LOCATION)
    assert "location ^~ /training/" in conf
    assert re.search(r'add_header\s+X-Robots-Tag\s+"[^"]*noindex', conf)
    assert "default-src 'none'" in conf


def test_the_live_site_serves_it():
    dockerfile = _text(ROOT / "deploy" / "Dockerfile.replica")
    assert "COPY public/training /usr/share/nginx/html/training" in dockerfile
    assert "deploy/training.conf" in dockerfile
    assert "include /etc/nginx/conf.d/training.conf;" in _text(
        ROOT / "deploy" / "nginx.replica.conf"
    )


def test_the_redesign_will_serve_it_too():
    # Astro copies public/ into the build, so the page comes along; the
    # redesign's server only has to carry the same location.
    assert "deploy/training.conf" in _text(ROOT / "deploy" / "Dockerfile")
    assert "include /etc/nginx/conf.d/training.conf;" in _text(
        ROOT / "deploy" / "nginx.conf"
    )


def test_nothing_on_the_site_links_to_it():
    offenders = [
        str(path.relative_to(SITE))
        for path in SITE.rglob("*")
        if path.is_file()
        and path.suffix in {".html", ".xml", ".txt", ".xsl"}
        and "/training" in path.read_text(encoding="utf-8", errors="replace")
    ]
    assert offenders == []
    assert "/training" not in _text(ROOT / "public" / "robots.txt")
