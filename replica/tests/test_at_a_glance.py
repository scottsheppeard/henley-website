"""The facts page, /at-a-glance/.

Until December 2026 the village's costs existed only inside two PDFs, the
Village Comparison Document and the Schedule of Fees for care, which AI
assistants and search engines read badly or not at all. Scott decided on
11 December 2026 to publish the main facts as ordinary page text. The page is
deliberately linked from no page: the pages sitemap and /llms.txt are the
only ways to it.

Every figure on it was transcribed from the Village Comparison Document
correct as at 23 September 2026 and the Schedule of Fees dated 1 July 2026.
Four things keep it honest:

- FIGURES below pin them, and the page must show each.
- CORRECTED pins the wording that said more than the document until the
  review of 11 December 2026, each sentence with the VCD item it rests on.
- The freshness pin fails as soon as the file behind either stable address
  changes, and says what to re-check.
- The cross-check reads the two PDFs' text and finds every dollar amount on
  the page in the document it comes from (skipped without pdftotext).

The page is built on /disclaimer/'s shell: the same head assets, Tag
Manager, header, navigation, footer and scripts. How it looks in a browser
is checked on a running site (replica/README.md, "Verify a deployment").
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
PAGE = SITE / "at-a-glance" / "index.html"
DISCLAIMER = SITE / "disclaimer" / "index.html"
SITEMAP = SITE / "sitemap-pages.xml"
SITEMAP_INDEX = SITE / "sitemap-index.xml"
ADDRESSES = ROOT / "source" / "migration-manifest.json"
VARIANT_B = ROOT / "replica" / "experiments" / "home-cta" / "b.html"
MANIFEST = ROOT / "replica" / "manifest.json"
VCD = SITE / "documents" / "village-comparison-document.pdf"
SOF = SITE / "documents" / "schedule-of-fees.pdf"

URL = "https://thehenley.com.au/at-a-glance/"
TITLE = "The Henley on Broadwater at a glance: apartments, costs and care"
DESCRIPTION = ("Retirement living at 70 Marine Parade, Southport, Gold Coast: apartment types, "
               "entry prices, weekly fees, exit fees and care options in one place.")
MODIFIED = "2026-12-11T00:00:00+00:00"
LEAD = ("The Henley on Broadwater is a retirement village of 110 apartments in a 25-level building "
        "at 70 Marine Parade, Southport, on the Gold Coast's Broadwater. Residents live independently "
        "in their own apartment, with dining, a health club and care on site if they ever need it. "
        "This page sets out the main facts and costs in one place.")
PHONE_HREF = "tel:+61755912111"

# ── The documents the page was checked against ───────────────────────────────
#
# SHA-256 of the file behind each stable address on 11 December 2026.
CHECKED_AGAINST = {
    "documents/village-comparison-document.pdf":
        "6abcbb336afc7e17f5fc8518dceb9e78514c6ae73a3e3e96a4f31e8a0bdb99ca",
    "documents/schedule-of-fees.pdf":
        "eac0b2b166a953d482dadbf67ef370a13769e787674a4cf7e866eed7aa0a6aa2",
}

# ── The figures, as the page shows them ──────────────────────────────────────

KEY_FACTS = {
    "Address": "70 Marine Parade, Southport QLD 4215",
    "What it is": "A retirement village under Queensland's Retirement Villages Act 1999",
    "Apartments": "110: 89 independent living apartments with one to four bedrooms, "
                  "and 21 serviced studio apartments",
    "Building": "25 levels, completed (construction began in 2008). Works to enlarge the bistro's "
                "seating area and add an ambulance bay at the entrance are expected to finish in May 2027.",
    "Minimum age": "70",
    "How you own it": "A lease or a licence to live in the apartment, not freehold title",
    "Entry price": "$590,000 to $4,500,000",
    "Weekly fees": "$222.08 to $348.80, depending on the apartment",
    "Exit fee": "10% of the entry price after one year, rising to a maximum of 30% after four years",
    "Care": "Home care in your own apartment from the on-site Henley Care team, a 12-suite private "
            "aged care household, and a registered nurse on site 24 hours a day",
    "Phone": "07 5591 2111",
    "Email": "info@thehenley.com.au",
}

# Apartment -> (number in the village, entry price).
ENTRY_PRICES = {
    "One bedroom": ("35", "$725,000 to $860,000"),
    "Two bedrooms": ("49", "$975,000 to $3,500,000"),
    "Three bedrooms": ("3", "$1,925,000 to $1,990,000"),
    "Four bedrooms": ("2", "$4,000,000 to $4,500,000"),
    "Serviced studio": ("21", "$590,000 to $1,310,000"),
}

# Apartment -> (general services charge, maintenance reserve fund, total a week).
WEEKLY = {
    "One bedroom": ("$179.92", "$52.90", "$232.82"),
    "Two bedrooms": ("$186.31", "$55.10", "$241.41"),
    "Three bedrooms": ("$234.21", "$71.63", "$305.84"),
    "Four bedrooms": ("$266.15", "$82.65", "$348.80"),
    "Serviced studio": ("$171.94", "$50.14", "$222.08"),
}

EXIT_FEES = {
    "1 year": "10% of your entry price",
    "2 years": "17% of your entry price",
    "3 years": "24% of your entry price",
    "4 years or more": "30% of your entry price (the maximum)",
}

# Everything else with a number in it, as it reads on the page.
FIGURES = [
    "110 apartments",
    "25-level building",
    "a transmission payment (currently $7,000)",
    "16 apartments were resold and 10 were vacant",
    "the average time to sell an apartment was three months",
    "14 days after the sale of your right to live in the apartment settles",
    "18 months after your right to live there ends",
    "at least 70 years old",
    "up to four weeks in any 12 months",
    "for at least 21 days before you sign",
    "07 3214 6333",
    "weekdays from 8.30am to 4.00pm",
    "Care management fee: 10% of your Support at Home subsidy.",
    "Hourly rates on weekdays between 6am and 2pm: registered nurse $202; nursing assistant, "
    "personal care, help with medication and meal preparation $126; house cleaning and laundry $100.",
    "up to $403 an hour for a registered nurse on a public holiday",
    "Rates do not include GST.",
    "nothing for clinical care, 5% to 50% for independence services such as personal care, "
    "and 17.5% to 80% for everyday living services such as cleaning",
    "a household of 12 private suites",
    "At least two qualified staff are on call 24 hours a day.",
    "about a 300 metre walk",
    "Village Comparison Document, correct as at 23 September 2026",
    "Schedule of Fees for care, dated 1 July 2026",
]

# ── Wording that must say no more than the document ──────────────────────────
#
# The supervisor's first copy said more than the Village Comparison Document
# in eight places; the reviewer's corrections (11 December 2026) are pinned
# here, each with the VCD item it rests on and the section it is in. The old
# wording must not come back.
CORRECTED = {
    "5.1 and 5.2": ("Key facts",
                    "25 levels, completed (construction began in 2008). Works to enlarge the bistro's "
                    "seating area and add an ambulance bay at the entrance are expected to finish in "
                    "May 2027."),
    "Part 10, before 10.1": ("What are the weekly fees?",
                             "a contribution to the maintenance reserve fund, which pays for maintaining "
                             "and repairing (but not replacing) the village's capital items, such as the "
                             "shared facilities and the swimming pool."),
    "7.1": ("What are the weekly fees?", "staff, gardens, pest control in the shared areas, security,"),
    "12.1": ("What do you pay when you leave?",
             "returning the apartment to the condition it was in when you moved in, apart from fair "
             "wear and tear and any changes made with the operator's agreement. You do not pay for "
             "renovating the apartment."),
    "14.2": ("What do you pay when you leave?",
             "By law it must be paid by the earliest of: the date in your contract; 14 days after the "
             "sale of your right to live in the apartment settles, whether to the next resident or to "
             "the operator; or 18 months after your right to live there ends, even if the apartment "
             "has not been resold (unless a tribunal gives the operator more time). If a resident has "
             "died, the operator may ask to see probate or letters of administration before paying."),
    "17.2": ("Who can live here?", "Pets need the village's consent, which it may give or refuse."),
    "6.1": ("What is on site?", "Sky Deck with a bowling green and a community garden"),
    "More information (page 2)": (
        "Before you decide",
        "and your residence contract with its attachments for at least 21 days before you sign (you "
        "can waive this period if you get legal advice from a Queensland lawyer)."),
}
SUPERSEDED_WORDING = [
    "fully completed",
    "repairing the building and shared facilities",
    "gardens, pest control, security",
    "apart from fair wear and tear. You do not pay",
    "14 days after the apartment is resold",
    "Pets are welcome",
    "Rooftop",
    "your residence contract for at least 21 days",
    "you can shorten this",
]

H2 = [
    "Key facts",
    "What does it cost to move in?",
    "What are the weekly fees?",
    "What do you pay when you leave?",
    "Who can live here?",
    "What is on site?",
    "Access and safety",
    "What care is available?",
    "Where is it?",
    "Before you decide",
    "Visit or ask a question",
]
H3 = ["Supported living", "Paying for care", "Private aged care"]
CAPTIONS = [
    "Entry prices as at 23 September 2026",
    "Weekly charges as at 23 September 2026",
    "Exit fee",
]

AMOUNT = re.compile(r"\$\d[\d,]*(?:\.\d{2})?")


# ── Reading the page ─────────────────────────────────────────────────────────

def _read(path: Path) -> str:
    # As bytes: the shell keeps the export's mixed line endings, and text mode
    # would quietly rewrite them.
    return path.read_bytes().decode("utf-8")


def _text(fragment: str) -> str:
    """What a reader sees: inline tags vanish, block tags separate words."""
    fragment = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.S)
    fragment = re.sub(r"</?(?:a|span|strong|em|b|i|abbr)\b[^>]*>", "", fragment)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _main() -> str:
    (main,) = re.findall(r'<main id="content" class="henley-facts-page">(.*?)</main>', _read(PAGE), re.S)
    return main


def _head() -> str:
    page = _read(PAGE)
    return page[:page.index("</head>")]


def _headings(level: int) -> list[str]:
    return [_text(h) for h in re.findall(rf"<h{level}\b[^>]*>(.*?)</h{level}>", _read(PAGE), re.S)]


def _section(heading: str) -> str:
    """The main content from the <h2> with this text to the next <h2>."""
    parts = re.split(r"(?=<h2\b)", _main())
    (found,) = [part for part in parts if part.startswith("<h2") and _text(part.split("</h2>")[0]) == heading]
    return found


def _tables() -> dict[str, list[list[str]]]:
    """Caption -> rows of cell text, header row first."""
    found = {}
    for table in re.findall(r"<table\b.*?</table>", _main(), re.S):
        (caption,) = re.findall(r"<caption>(.*?)</caption>", table, re.S)
        rows = [[_text(cell) for cell in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S)]
                for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", table, re.S)]
        found[_text(caption)] = rows
    return found


def _meta(attribute: str, name: str) -> list[str]:
    return re.findall(rf'<meta {attribute}="{re.escape(name)}" content="([^"]*)" />', _head())


def _links(fragment: str) -> list[tuple[str, str]]:
    return [(href, _text(text)) for href, text in
            re.findall(r"<a\b[^>]*\bhref=\"([^\"]*)\"[^>]*>(.*?)</a>", fragment, re.S)]


def _graph() -> list[dict]:
    blocks = re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', _read(PAGE), re.S)
    assert len(blocks) == 1
    return json.loads(blocks[0])["@graph"]


def _normalise_amounts(text: str) -> set[str]:
    """$ 725,000 -> $725,000 and $126.00 -> $126, as the PDFs' text has them."""
    text = re.sub(r"\$\s+(?=\d)", "$", text)
    return {re.sub(r"\.00$", "", amount) for amount in AMOUNT.findall(text)}


# ── It exists, says what it is, and is built on the site's shell ────────────

def test_one_h1_and_the_sections_are_h2():
    assert _headings(1) == ["The Henley on Broadwater at a glance"]
    assert _headings(2) == H2
    assert _headings(3) == H3


def test_the_head_names_this_page():
    head = _head()
    assert re.findall(r"<title>(.*?)</title>", head) == [TITLE]
    assert _meta("name", "description") == [DESCRIPTION]
    assert _meta("property", "og:description") == [DESCRIPTION]
    assert _meta("property", "og:title") == [TITLE]
    assert _meta("property", "og:url") == [URL]
    assert _meta("property", "article:modified_time") == [MODIFIED]
    assert re.findall(r'<link rel="canonical" href="([^"]*)" />', head) == [URL]
    # The disclaimer's reading time, shortlink and post-id links are not this page's.
    assert "twitter:label1" not in head and "twitter:data1" not in head
    assert "shortlink" not in head and "?p=" not in head
    assert "oembed" not in head and "wp-json" not in head
    assert "disclaimer" not in _read(PAGE).replace('href="/disclaimer/"', "")


def test_the_body_class_names_the_page_not_the_disclaimer():
    (classes,) = re.findall(r'<body class="([^"]*)">', _read(PAGE))
    (theirs,) = re.findall(r'<body class="([^"]*)">', _read(DISCLAIMER))
    assert classes.split() == theirs.replace("page-id-146", "henley-facts").split()


def test_the_header_and_footer_are_the_disclaimers():
    page, disclaimer = _read(PAGE), _read(DISCLAIMER)
    header = re.compile(r"<header\b.*?</header>", re.S)
    footer = re.compile(r"<footer\b.*?</footer>", re.S)
    assert header.findall(page) == header.findall(disclaimer)
    # Except that the disclaimer's own footer link is not marked as this page.
    current = ('<li id="menu-item-149" class="menu-item menu-item-type-post_type menu-item-object-page '
               'current-menu-item page_item page-item-146 current_page_item menu-item-149">'
               '<a href="/disclaimer/" aria-current="page">Disclaimer</a></li>')
    plain = ('<li id="menu-item-149" class="menu-item menu-item-type-post_type menu-item-object-page '
             'menu-item-149"><a href="/disclaimer/">Disclaimer</a></li>')
    assert footer.findall(page) == [f.replace(current, plain) for f in footer.findall(disclaimer)]
    assert "aria-current" not in page


def test_the_same_stylesheets_scripts_and_tags_as_the_disclaimer():
    page, disclaimer = _read(PAGE), _read(DISCLAIMER)
    stylesheets = re.compile(r"<link rel='stylesheet'[^>]*>")
    scripts = re.compile(r"<script\b[^>]*\bsrc=[\"'][^\"']+[\"'][^>]*>")
    assert stylesheets.findall(page) == stylesheets.findall(disclaimer)
    # WP Rocket's per-page beacon reported the disclaimer's address to
    # WordPress's admin-ajax; there is no WordPress, and 24 of the 28 pages
    # do not carry it.
    assert scripts.findall(page) == [s for s in scripts.findall(disclaimer) if "wpr-beacon" not in s]
    assert "rocket_beacon_data" not in page
    for tag in ("GTM-PGSH3HF7", "GTM-M3MV9VG", "gtag/js?id=GT-TXH3QGV",
                "https://www.googletagmanager.com/ns.html?id=GTM-PGSH3HF7"):
        assert page.count(tag) == disclaimer.count(tag), tag
    # Elementor's page config names this page, not the disclaimer's post.
    assert '"post":{"id":146' not in page


def test_no_home_page_test_tag_or_marker():
    page = _read(PAGE)
    assert "/ab/home-cta.js" not in page
    assert "henley-ab-home" not in page


def test_one_json_ld_graph_with_the_local_business():
    graph = _graph()
    assert sorted(node["@type"] for node in graph) == ["LocalBusiness", "Organization", "WebPage", "WebSite"]
    nodes = {node["@type"]: node for node in graph}

    web_page = nodes["WebPage"]
    assert web_page["@id"] == URL and web_page["url"] == URL
    assert web_page["name"] == TITLE
    assert web_page["description"] == DESCRIPTION
    assert web_page["dateModified"] == MODIFIED
    assert web_page["isPartOf"] == {"@id": "https://thehenley.com.au/#website"}

    theirs = {node["@type"]: node for node in json.loads(re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>', _read(DISCLAIMER), re.S)[0])["@graph"]}
    assert nodes["WebSite"] == theirs["WebSite"]
    assert nodes["Organization"] == theirs["Organization"]

    business = nodes["LocalBusiness"]
    assert business["name"] == "The Henley on Broadwater"
    assert business["url"] == "https://thehenley.com.au/"
    assert business["telephone"] == "+61755912111"
    assert business["email"] == "info@thehenley.com.au"
    assert business["address"] == {
        "@type": "PostalAddress",
        "streetAddress": "70 Marine Parade",
        "addressLocality": "Southport",
        "addressRegion": "QLD",
        "postalCode": "4215",
        "addressCountry": "AU",
    }
    assert business["priceRange"] == "$590,000 to $4,500,000 entry price"
    # The lead paragraph's description of the village; its last sentence is
    # about this page, not the business.
    assert business["description"] and LEAD.startswith(business["description"])
    assert business["description"].endswith("if they ever need it.")


def test_one_style_block_and_every_rule_is_scoped_to_the_page():
    head = _head()
    styles = re.findall(r'<style id="henley-facts-css">(.*?)</style>', head, re.S)
    assert len(styles) == 1
    css = re.sub(r"/\*.*?\*/", "", styles[0], flags=re.S)
    preludes = []
    depth, start = 0, 0
    for index, char in enumerate(css):
        if char == "{":
            prelude = css[start:index].strip()
            if not prelude.startswith("@"):
                preludes.append(prelude)
            depth += 1
            start = index + 1
        elif char == "}":
            depth -= 1
            start = index + 1
    assert depth == 0 and preludes
    for prelude in preludes:
        for selector in prelude.split(","):
            assert selector.strip().startswith(".henley-facts-page"), selector
    # Readable for older eyes: body text at least 18px, a generous line, and a
    # column about 760px wide.
    base = re.search(r"(?:^|})\s*\.henley-facts-page\{([^}]*)\}", css).group(1)
    assert int(re.search(r"font-size:(\d+)px", base).group(1)) >= 18
    assert float(re.search(r"line-height:([\d.]+)", base).group(1)) >= 1.5
    assert re.search(r"max-width:(\d+)px", base)
    assert "henley-facts-css" not in _main()


def _css_rules() -> list[tuple[str, list[str], dict[str, str]]]:
    """(the @media it is in, or "", its selectors, its declarations) for each rule."""
    (css,) = re.findall(r'<style id="henley-facts-css">(.*?)</style>', _head(), re.S)
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    rules, media = [], ""
    for match in re.finditer(r"([^{}]+)\{([^{}]*)\}|(@media[^{]+)\{|\}", css):
        if match.group(3):
            media = match.group(3).strip()
        elif match.group(1) is None:
            media = ""
        else:
            declarations = dict(part.split(":", 1) for part in match.group(2).split(";") if ":" in part)
            rules.append((media, [s.strip() for s in match.group(1).split(",")],
                          {name.strip(): value.strip() for name, value in declarations.items()}))
    return rules


def _contrast_on_white(colour: str) -> float:
    def luminance(hex_colour: str) -> float:
        channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]
    return 1.05 / (luminance(colour) + 0.05)


def test_the_closing_note_links_meet_4_5_to_1_and_stay_underlined():
    # The note is 17px, so its links are not large text even in bold: they
    # need 4.5:1 on white, in every state. The site's blue (#507CAB) is about
    # 4.36:1, so the note's links use a darker shade of it.
    note_rules = [(selectors, declarations) for media, selectors, declarations in _css_rules()
                  if any(".henley-facts-note a" in s for s in selectors)]
    assert note_rules
    states = {s.split(".henley-facts-note a", 1)[1] for selectors, _ in note_rules for s in selectors
              if ".henley-facts-note a" in s}
    assert {"", ":hover"} <= states, states
    for selectors, declarations in note_rules:
        assert re.fullmatch(r"#[0-9A-Fa-f]{6}", declarations.get("color", "")), selectors
        assert _contrast_on_white(declarations["color"]) >= 4.5, (selectors, declarations["color"])
        assert declarations.get("text-decoration", "underline").startswith("underline"), selectors
    (links,) = [d for _, selectors, d in _css_rules() if selectors == [".henley-facts-page a"]]
    assert links["text-decoration"] == "underline"
    note = _main()[_main().index('<p class="henley-facts-note">'):]
    assert len(_links(note)) == 2


def test_on_a_phone_the_text_lines_up_with_the_logo():
    # The site header insets its logo 20px on a phone; the page's column does too.
    (phone,) = [d for media, selectors, d in _css_rules()
                if media == "@media (max-width:640px)" and selectors == [".henley-facts-page"]]
    top, sides, bottom = phone["padding"].split()
    assert sides == "20px"


def test_the_village_comparison_document_is_linked_prominently_under_the_lead():
    # Section 74(6) of the Retirement Villages Act 1999 (Qld): the link must
    # appear prominently on every page with marketing material for the village.
    main = _main()
    lead_end = main.index(LEAD) + len(LEAD)
    first_h2 = main.index("<h2")
    links = _links(main[lead_end:first_h2])
    assert ("/documents/village-comparison-document.pdf", "Village Comparison Document (PDF)") == links[0]
    assert ("/documents/schedule-of-fees.pdf", "Schedule of Fees (PDF)") in links
    for href in ("/documents/village-comparison-document.pdf", "/documents/schedule-of-fees.pdf"):
        assert re.search(rf'<a class="henley-facts-button" href="{re.escape(href)}">',
                         main[lead_end:first_h2]), href
    # And again in the closing note.
    note = main[main.rindex("<h2"):]
    assert ("/documents/village-comparison-document.pdf", "Village Comparison Document (PDF)") in _links(note)
    assert ("/documents/schedule-of-fees.pdf", "Schedule of Fees (PDF)") in _links(note)


def test_tables_have_a_caption_and_scoped_headers():
    main = _main()
    tables = re.findall(r"<table\b.*?</table>", main, re.S)
    assert [_text(c) for t in tables for c in re.findall(r"<caption>(.*?)</caption>", t, re.S)] == CAPTIONS
    for table in tables:
        assert re.match(r"<table\b[^>]*>\s*<caption>", table), table[:80]
        for tag in re.findall(r"<th\b[^>]*>", table):
            assert re.search(r'\bscope="(col|row)"', tag), tag


def test_phone_links_are_the_henley_number_and_nothing_else():
    # Tag Manager counts a click on any tel: link as a call to the village.
    hrefs = re.findall(r'href="(tel:[^"]*)"', _read(PAGE))
    assert hrefs and set(hrefs) == {PHONE_HREF}
    assert len(re.findall(r'href="tel:', _main())) == 3
    assert "tel:+61732146333" not in _read(PAGE) and "07 3214 6333</a>" not in _main()


def test_every_link_on_the_page_goes_somewhere_this_site_serves():
    for href, _ in _links(_main()):
        if href.startswith(("tel:", "mailto:")):
            assert href in (PHONE_HREF, "mailto:info@thehenley.com.au"), href
            continue
        assert href.startswith("/"), href
        path, _, anchor = href.partition("#")
        target = SITE / path.lstrip("/")
        if path.endswith("/"):
            target = target / "index.html"
        assert target.is_file(), href
        if anchor:
            assert f'id="{anchor}"' in _read(target), href


def test_book_a_tour_goes_to_the_form_on_the_apartments_page():
    assert ("/luxury-retirement-living/#enquire", "Book a tour") in _links(_section("Visit or ask a question"))


def test_no_em_dashes_in_the_copy():
    assert "—" not in _text(_main()) and "&mdash;" not in _main()


# ── Unlinked, but in the sitemap ─────────────────────────────────────────────

def test_no_page_links_to_it():
    # Found only through the pages sitemap and llms.txt. The page itself names
    # its own address in its metadata, which is not a link to it.
    allowed = {"sitemap-pages.xml", "llms.txt", "at-a-glance/index.html"}
    naming = sorted(p.relative_to(SITE).as_posix() for p in SITE.rglob("*")
                    if p.is_file() and b"at-a-glance" in p.read_bytes())
    assert [name for name in naming if name not in allowed] == []
    assert b"at-a-glance" not in VARIANT_B.read_bytes()


def test_the_pages_sitemap_lists_it_like_its_neighbours():
    raw = _read(SITEMAP)
    entry = ("\t<url>\n\t\t<loc>https://thehenley.com.au/at-a-glance/</loc>\n"
             f"\t\t<lastmod>{MODIFIED}</lastmod>\n\t</url>\n")
    assert raw.count(entry) == 1
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [loc.text for loc in ET.fromstring(SITEMAP.read_bytes()).findall("s:url/s:loc", ns)]
    assert locs.count(URL) == 1 and len(locs) == 12


def test_the_sitemap_index_says_the_pages_sitemap_changed_when_the_page_was_added():
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    index = ET.fromstring(SITEMAP_INDEX.read_bytes())
    lastmods = {entry.findtext("s:loc", namespaces=ns): entry.findtext("s:lastmod", namespaces=ns)
                for entry in index.findall("s:sitemap", ns)}
    assert lastmods["https://thehenley.com.au/sitemap-pages.xml"] == MODIFIED
    assert lastmods["https://thehenley.com.au/sitemap-posts.xml"] == "2023-07-04T01:21:21+00:00"


def test_check_urls_asserts_it_on_a_deployed_site():
    # scripts/check-urls.sh --strict expects a 200 HTML page whose canonical is
    # itself for each "expect": "200" entry of the address manifest.
    extra = {entry["path"]: entry for entry in json.loads(ADDRESSES.read_text(encoding="utf-8"))["extra_urls"]}
    assert extra["/at-a-glance/"]["expect"] == "200"


def test_the_manifest_records_the_page():
    entries = {entry["file"]: entry for entry in json.loads(MANIFEST.read_text())["files"]}
    for name, kind, url in (("at-a-glance/index.html", "page", URL),
                            ("sitemap-pages.xml", "sitemap", "https://thehenley.com.au/page-sitemap.xml"),
                            ("sitemap-index.xml", "sitemap", "https://thehenley.com.au/sitemap_index.xml")):
        raw = (SITE / name).read_bytes()
        assert entries[name]["kind"] == kind and entries[name]["url"] == url, name
        assert entries[name]["bytes"] == len(raw), name
        assert entries[name]["sha256"] == hashlib.sha256(raw).hexdigest(), name


# ── The figures ──────────────────────────────────────────────────────────────

def test_the_key_facts():
    (facts,) = re.findall(r'<dl class="henley-facts-keyfacts">(.*?)</dl>', _main(), re.S)
    pairs = re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", facts, re.S)
    assert {_text(dt): _text(dd) for dt, dd in pairs} == KEY_FACTS
    assert len(pairs) == len(KEY_FACTS)


def test_the_entry_prices():
    rows = _tables()["Entry prices as at 23 September 2026"]
    assert rows[0] == ["Apartment", "Number in the village", "Entry price"]
    assert {row[0]: tuple(row[1:]) for row in rows[1:]} == ENTRY_PRICES
    assert sum(int(number) for number, _ in ENTRY_PRICES.values()) == 110


def test_the_weekly_charges_and_that_each_total_is_the_sum_of_its_two_charges():
    rows = _tables()["Weekly charges as at 23 September 2026"]
    assert rows[0] == ["Apartment", "General services charge", "Maintenance reserve fund", "Total a week"]
    assert {row[0]: tuple(row[1:]) for row in rows[1:]} == WEEKLY
    for charge, fund, total in WEEKLY.values():
        assert Decimal(charge[1:]) + Decimal(fund[1:]) == Decimal(total[1:]), total
    totals = sorted(Decimal(total[1:]) for _, _, total in WEEKLY.values())
    assert KEY_FACTS["Weekly fees"].startswith(f"${totals[0]} to ${totals[-1]}")


def test_the_exit_fee():
    rows = _tables()["Exit fee"]
    assert rows[0] == ["Time in the apartment", "Exit fee"]
    assert dict(rows[1:]) == EXIT_FEES


def test_every_other_figure_is_on_the_page():
    text = _text(_main())
    for figure in FIGURES:
        assert figure in text, figure
    assert LEAD in text


def test_the_corrected_wording_is_in_its_section_and_the_old_wording_is_gone():
    for item, (heading, sentence) in CORRECTED.items():
        assert sentence in _text(_section(heading)), item
    text = _text(_main())
    for old in SUPERSEDED_WORDING:
        assert old not in text, old


# ── Still the current documents ──────────────────────────────────────────────

def test_the_documents_the_page_was_checked_against_are_still_the_current_ones():
    for name, pinned in CHECKED_AGAINST.items():
        actual = hashlib.sha256((SITE / name).read_bytes()).hexdigest()
        assert actual == pinned, (
            f"{name} is no longer the file /at-a-glance/ and /llms.txt were checked against on "
            "11 December 2026. Re-check every figure and every 'as at' or 'dated' date on "
            "replica/site/at-a-glance/index.html and in replica/site/llms.txt against the new "
            "document, correct them and the figures in this file, and only then set this pin to "
            f"{actual}.")


def test_each_current_dated_copy_is_the_file_behind_its_stable_address():
    # The pin above follows the stable address. A new dated revision published
    # without being copied over the stable address would leave the pin green
    # while the pages and this one still pointed at the old document.
    for document in json.loads(ADDRESSES.read_text(encoding="utf-8"))["documents"]:
        dated = hashlib.sha256((SITE / document["path"].lstrip("/")).read_bytes()).hexdigest()
        stable = hashlib.sha256((SITE / document["alias"].lstrip("/")).read_bytes()).hexdigest()
        assert dated == stable, (
            f"{document['alias']} is not the same file as {document['path']}, the current dated "
            "copy named in source/migration-manifest.json. Copy the new dated file over the stable "
            "address as well (replica/README.md, 'To publish a new Village Comparison Document or "
            "Schedule of Fees').")


PDFTOTEXT = shutil.which("pdftotext")


def _pdf_text(path: Path) -> str:
    return subprocess.run([PDFTOTEXT, "-layout", str(path), "-"], check=True,
                          capture_output=True, text=True).stdout


def _weekly_totals(vcd: str) -> set[str]:
    """The five weekly totals, added up from item 10.1's two charges."""
    rows = re.findall(r"^\s*-\s+(One bedroom|Two bedrooms|Three bedrooms|Four bedrooms|Studio)"
                      r"\s+\$\s?(\d+\.\d\d)\s+\$\s?(\d+\.\d\d)\s*$", vcd, re.M)
    assert len(rows) == 5, rows
    return {f"${Decimal(charge) + Decimal(fund)}" for _, charge, fund in rows}


@pytest.mark.skipif(PDFTOTEXT is None, reason="pdftotext is not installed")
def test_every_dollar_amount_on_the_page_is_in_the_document_it_comes_from():
    vcd_text, sof_text = _pdf_text(VCD), _pdf_text(SOF)
    vcd, sof = _normalise_amounts(vcd_text), _normalise_amounts(sof_text)
    totals = _weekly_totals(vcd_text)
    assert totals == {total for _, _, total in WEEKLY.values()}

    care = _section("What care is available?")
    rest = _main().replace(care, "")
    care_amounts, other_amounts = _normalise_amounts(_text(care)), _normalise_amounts(_text(rest))
    assert care_amounts and other_amounts
    # The care rates come from the Schedule of Fees, everything else from the
    # Village Comparison Document, apart from the weekly totals, added up here.
    assert care_amounts <= sof, sorted(care_amounts - sof)
    assert other_amounts <= vcd | totals, sorted(other_amounts - vcd - totals)
    business = {node["@type"]: node for node in _graph()}["LocalBusiness"]
    assert _normalise_amounts(business["priceRange"]) <= vcd

    # And the dates the page gives for them are the documents' own.
    assert "correct as at 23 September 2026" in vcd_text
    assert "SCHEDULE OF FEES – 1st July 2026" in sof_text
