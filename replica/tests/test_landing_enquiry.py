"""The enquiry form and phone link on the apartments page.

Google Ads sends apartment searches to one address. Until December 2026 that
was /contact/, a form with about 110 words around it, because the page that
describes the apartments, /luxury-retirement-living/, had no form and no phone
number: its one button led to /contact/. The apartments page now carries the
same form the contact page does, with "Apartment Living" already ticked, and
the phone number as a link a phone can dial.

These tests read the committed pages. That the form looks right, hides its
spam trap and posts what the receiver expects in a real browser is checked on
a running site (replica/README.md, "Verify").
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
APARTMENTS = SITE / "luxury-retirement-living" / "index.html"
CONTACT = SITE / "contact" / "index.html"
MANIFEST = ROOT / "replica" / "manifest.json"

FORM = re.compile(r"<form\b[^>]*\baction=[\"']/api/enquiry[\"'][^>]*>.*?</form>", re.S)
PHONE_HREF = "tel:+61755912111"


def _read(path: Path) -> str:
    # Read as bytes: a few of the exported pages mix line endings, and text
    # mode would quietly rewrite them.
    return path.read_bytes().decode("utf-8")


def _forms(page: Path) -> list[str]:
    return FORM.findall(_read(page))


def _inputs(form: str) -> dict[str, str]:
    """Field name -> the tag that declares it."""
    return {
        re.search(r"\bname=[\"']([^\"']+)", tag).group(1): tag
        for tag in re.findall(r"<(?:input|textarea)\b[^>]*\bname=[^>]*>", form)
    }


def _pages_with_a_form() -> dict[str, list[str]]:
    found = {}
    for page in sorted(SITE.rglob("index.html")):
        forms = _forms(page)
        if forms:
            found["/" + page.parent.relative_to(SITE).as_posix() + "/"] = forms
    return found


def test_the_form_is_on_the_contact_page_and_the_apartments_page_only():
    assert sorted(_pages_with_a_form()) == ["/contact/", "/luxury-retirement-living/"]


def test_a_page_never_carries_two_forms():
    # The form's ids are fixed (input_1_1 and so on), so a second copy on one
    # page would break its labels.
    assert all(len(forms) == 1 for forms in _pages_with_a_form().values())


def test_each_form_tells_the_receiver_which_page_it_is_on():
    for path, forms in _pages_with_a_form().items():
        tag = _inputs(forms[0])["page_path"]
        assert re.search(r"\bvalue=[\"']([^\"']*)", tag).group(1) == path, path


def test_the_apartments_form_sends_what_the_contact_form_sends():
    (apartments,) = _forms(APARTMENTS)
    (contact,) = _forms(CONTACT)
    assert sorted(_inputs(apartments)) == sorted(_inputs(contact))
    assert re.search(r"<form\b[^>]*\bmethod=[\"']post[\"']", apartments)


def test_apartment_living_is_already_ticked_and_private_aged_care_is_not():
    (form,) = _forms(APARTMENTS)
    inputs = _inputs(form)
    assert re.search(r"\schecked\b", inputs["interest_apartment"])
    assert not re.search(r"\schecked\b", inputs["interest_aged_care"])
    # The values are data the classifier and Salesforce read, not labels.
    assert "value='Apartment Living'" in inputs["interest_apartment"]
    assert "value='Private Aged Care'" in inputs["interest_aged_care"]


def test_the_contact_form_still_starts_with_nothing_ticked():
    (form,) = _forms(CONTACT)
    assert not re.search(r"\schecked\b", form)


def test_the_page_loads_the_styles_that_hide_the_spam_trap():
    # The "Company" field is a trap for robots: a person never sees it because
    # Gravity's stylesheet hides it. Without that stylesheet it is an ordinary
    # visible field, and anyone who fills it in is silently discarded.
    (form,) = _forms(APARTMENTS)
    assert re.search(r"gform_validation_container[^>]*>.*?name='company'", form, re.S)
    page = _read(APARTMENTS)
    stylesheets = re.findall(r"<link rel='stylesheet' id='gform_[^>]+>", _read(CONTACT))
    assert len(stylesheets) == 3
    for link in stylesheets:
        assert link in page, link


def test_the_spam_trap_stays_hidden_when_a_stylesheet_fails_to_load():
    # Seen on 11 December 2026 in a phone browser whose connection dropped
    # mid-load: Gravity's stylesheet never arrived and "Company" showed as an
    # ordinary field. The page's own style block travels with the page, so it
    # hides the trap as well.
    page = _read(APARTMENTS)
    (own,) = re.findall(r"<style id='henley-enquiry-css'>(.*?)</style>", page, re.S)
    assert re.search(r"\.gform_validation_container\{[^}]*display:none!important", own)


def test_book_a_tour_goes_to_the_form_on_the_same_page():
    page = _read(APARTMENTS)
    (href,) = re.findall(
        r"<a class=\"elementor-button[^>]*\bhref=\"([^\"]+)\"[^>]*>(?:(?!</a>).)*Book a Tour", page, re.S
    )
    assert href == "#enquire"
    assert len(re.findall(r"\bid=\"enquire\"", page)) == 1
    (form,) = FORM.finditer(page)
    assert page.index('id="enquire"') < form.start()


def test_the_phone_number_is_a_link_a_phone_can_dial():
    page = _read(APARTMENTS)
    links = re.findall(r"<a\b[^>]*\bhref=\"(tel:[^\"]*)\"[^>]*>(.*?)</a>", page, re.S)
    # One beside "Book a Tour" near the top, one beside the form.
    assert len(links) == 2
    for href, text in links:
        assert href == PHONE_HREF
        assert "07 5591 2111" in text
    # Tag Manager counts a click on any link whose address contains "tel:" as
    # a call. The first link has to come before the form to be the quick way.
    (form,) = FORM.finditer(page)
    assert page.index(PHONE_HREF) < form.start()


def test_the_manifest_records_every_page_as_it_now_is():
    entries = {entry["file"]: entry for entry in json.loads(MANIFEST.read_text())["files"]}
    for page in (APARTMENTS, CONTACT):
        raw = page.read_bytes()
        entry = entries[page.relative_to(SITE).as_posix()]
        assert entry["bytes"] == len(raw), page
        assert entry["sha256"] == hashlib.sha256(raw).hexdigest(), page
