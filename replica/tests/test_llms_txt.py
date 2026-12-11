"""/llms.txt: the site described for AI assistants (Scott, 11 December 2026).

A plain-text file in the llmstxt.org shape: a title, a one-paragraph summary,
the key facts, then lists of links. Its addresses are absolute live ones on
purpose, so they mean the same wherever the file is read. Its figures are the
facts page's: every dollar amount in it must be on /at-a-glance/, whose
figures test_at_a_glance.py pins, and the freshness pin there covers both.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
LLMS = SITE / "llms.txt"
FACTS_PAGE = SITE / "at-a-glance" / "index.html"
NGINX = ROOT / "deploy" / "nginx.replica.conf"
MANIFEST = ROOT / "replica" / "manifest.json"

ORIGIN = "https://thehenley.com.au"
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
AMOUNT = re.compile(r"\$\d[\d,]*(?:\.\d{2})?")


def _text() -> str:
    return LLMS.read_bytes().decode("utf-8")


def test_check_urls_asserts_it_on_a_deployed_site():
    # scripts/check-urls.sh --strict expects a 200 text/plain answer for each
    # "expect": "200" entry of the address manifest that ends .txt.
    addresses = json.loads((ROOT / "source" / "migration-manifest.json").read_text(encoding="utf-8"))
    extra = {entry["path"]: entry for entry in addresses["extra_urls"]}
    assert extra["/llms.txt"]["expect"] == "200"


def test_every_dollar_amount_in_it_is_on_the_facts_page():
    (main,) = re.findall(r'<main id="content" class="henley-facts-page">(.*?)</main>',
                         FACTS_PAGE.read_bytes().decode("utf-8"), re.S)
    page = set(AMOUNT.findall(html.unescape(re.sub(r"<[^>]+>", " ", main))))
    amounts = set(AMOUNT.findall(_text()))
    assert len(amounts) == 12 and amounts <= page, sorted(amounts - page)


def test_it_is_utf8_markdown_in_the_llms_txt_shape():
    text = _text()
    lines = text.split("\n")
    assert lines[0] == "# The Henley on Broadwater"
    assert lines[1] == "" and lines[2].startswith("> Retirement village of 110 apartments")
    assert [line for line in lines if line.startswith("## ")] == [
        "## Start here", "## Living here", "## Care", "## Contact", "## Optional"]
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "\r" not in text and "—" not in text


def test_it_names_the_documents_the_figures_come_from_and_the_facts_page_first():
    text = _text()
    assert "Key facts, from the Village Comparison Document correct as at 23 September 2026:" in text
    start = text.split("## Start here\n", 1)[1].split("\n## ", 1)[0]
    assert [href for _, href in LINK.findall(start)] == [
        f"{ORIGIN}/at-a-glance/",
        f"{ORIGIN}/documents/village-comparison-document.pdf",
        f"{ORIGIN}/documents/schedule-of-fees.pdf",
    ]


def test_every_link_goes_to_a_page_or_document_this_site_serves():
    links = LINK.findall(_text())
    assert len(links) == 12
    for _, href in links:
        assert href.startswith(f"{ORIGIN}/"), href
        path = href[len(ORIGIN):]
        if path.startswith("/documents/"):
            assert (SITE / path.lstrip("/")).is_file(), href
        else:
            assert path.endswith("/") and (SITE / path.lstrip("/") / "index.html").is_file(), href


def test_the_phone_number_is_the_villages():
    text = _text()
    assert "phone 07 5591 2111 (+61 7 5591 2111), email info@thehenley.com.au" in text


def test_nginx_serves_it_as_utf8_text_with_the_security_headers_for_an_hour():
    nginx = NGINX.read_text(encoding="utf-8")
    (block,) = re.findall(r"location = /llms\.txt \{(.*?)\n        \}", nginx, re.S)
    directives = [line.strip() for line in block.splitlines() if line.strip() and not line.strip().startswith("#")]
    assert directives == [
        "include /etc/nginx/conf.d/security-headers.conf;",
        "charset utf-8;",
        'add_header Cache-Control "public, max-age=3600";',
    ]


def test_the_manifest_records_it_and_robots_txt_is_unchanged():
    entries = {entry["file"]: entry for entry in json.loads(MANIFEST.read_text())["files"]}
    raw = LLMS.read_bytes()
    assert entries["llms.txt"] == {
        "file": "llms.txt", "url": f"{ORIGIN}/llms.txt", "kind": "llms",
        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
    }
    robots = (SITE / "robots.txt").read_bytes()
    assert hashlib.sha256(robots).hexdigest() == \
        "8c5ab1070833af141b44c8d2eea1d3617066a0b75bd5fc26be52780d386c3325"
    assert b"llms" not in robots
