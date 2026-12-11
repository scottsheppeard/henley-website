"""Superseded revisions of the two documents redirect to the current one.

Until December 2026 every dated Village Comparison Document and Schedule of
Fees the old site ever published stayed at its WordPress address, served
like any other upload. AI assistants were fetching the January and March
2026 revisions and could quote fees that no longer apply. Scott decided on
11 December 2026 that a superseded revision is no longer served: its dated
address answers 301 with the stable address of the current document,
`/documents/village-comparison-document.pdf` or `/documents/schedule-of-fees.pdf`.

The list is `deploy/superseded-documents.conf`. These tests derive what it
must hold from the files instead of repeating it, so publishing a new
revision fails the suite until the one it replaces has its line. The
superseded files stay on disk and in the manifest: removing a line serves
the file again, though browsers and crawlers that have already seen the 301
may keep following it.

What a running server answers is checked by `scripts/check-urls.sh --strict`,
from the `superseded` lists in `source/migration-manifest.json`.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "replica" / "site"
UPLOADS = SITE / "wp-content" / "uploads"
CONF = ROOT / "deploy" / "superseded-documents.conf"
NGINX = ROOT / "deploy" / "nginx.replica.conf"
DOCKERFILE = ROOT / "deploy" / "Dockerfile.replica"
ADDRESSES = ROOT / "source" / "migration-manifest.json"
MANIFEST = ROOT / "replica" / "manifest.json"

# Which document a dated PDF is a revision of, by its file name, case ignored.
# The 18 PDFs under uploads/ on 11 December 2026 are named:
#   Village Comparison Document: Henley-Form-3-VCD-<date>.pdf (10 files)
#   Schedule of Fees: SCHEDULE-OF-FEES-Henley-Care-<date>.pdf (7 files) and
#                     the-henley-schedule-of-fees_202301.pdf (1 file)
# "village-comparison" also counts, so a revision named in full is not missed.
KINDS = {
    "village-comparison-document": re.compile(r"vcd|village-comparison", re.I),
    "schedule-of-fees": re.compile(r"schedule-of-fees", re.I),
}

LINE = re.compile(r"^location = (/\S+) \{ return 301 (/\S+); \}$")


def _kind(path: str) -> str | None:
    name = path.rsplit("/", 1)[-1]
    found = [kind for kind, pattern in KINDS.items() if pattern.search(name)]
    assert len(found) <= 1, f"{path} matches more than one document's name pattern"
    return found[0] if found else None


def _documents() -> list[dict]:
    return json.loads(ADDRESSES.read_text(encoding="utf-8"))["documents"]


def _aliases() -> dict[str, str]:
    """Document kind -> its stable address, read from the address manifest."""
    aliases = {}
    for document in _documents():
        kind = _kind(document["path"])
        assert kind, f"current document {document['path']} matches no name pattern"
        assert document["alias"] == f"/documents/{kind}.pdf", document
        aliases[kind] = document["alias"]
    assert sorted(aliases) == sorted(KINDS)
    return aliases


def _current() -> set[str]:
    return {document["path"] for document in _documents()}


def _upload_pdfs() -> list[str]:
    return sorted("/" + p.relative_to(SITE).as_posix() for p in UPLOADS.rglob("*") if p.is_file()
                  and p.suffix.lower() == ".pdf")


def _expected() -> dict[str, str]:
    """Every dated revision that is not the current one -> its stable address.

    A PDF that is neither document has no redirect."""
    aliases = _aliases()
    current = _current()
    return {path: aliases[_kind(path)] for path in _upload_pdfs()
            if path not in current and _kind(path) is not None}


def _conf_lines() -> list[str]:
    return [line.strip() for line in CONF.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def _redirects() -> dict[str, str]:
    found = {}
    for line in _conf_lines():
        match = LINE.match(line)
        assert match, f"not one exact-match redirect: {line!r}"
        source, target = match.groups()
        assert source not in found, f"{source} is listed twice"
        found[source] = target
    return found


def test_the_uploads_hold_the_revisions_of_the_two_documents():
    pdfs = _upload_pdfs()
    assert len([path for path in pdfs if _kind(path)]) >= 18
    assert _current() <= set(pdfs)


def test_a_pdf_that_is_neither_document_has_no_redirect(monkeypatch):
    # A brochure or menu uploaded one day is not a revision of either
    # document: it is served like any other upload, and the suite still runs.
    other = "/wp-content/uploads/2027/02/The-Henley-Dining-Menu.pdf"
    real = _upload_pdfs()
    monkeypatch.setattr(sys.modules[__name__], "_upload_pdfs", lambda: sorted(real + [other]))
    assert _kind(other) is None
    expected = _expected()
    assert other not in expected
    assert expected == {path: alias for path, alias in _redirects().items()}
    for path in real:
        if _kind(path) is None:
            assert path not in _redirects(), path


def test_each_line_is_one_exact_match_redirect_to_a_relative_address():
    for line in _conf_lines():
        assert LINE.match(line), line


def test_every_superseded_revision_redirects_to_its_stable_address():
    assert _redirects() == _expected()


def test_the_current_dated_copies_and_every_other_upload_have_no_redirect():
    redirects = _redirects()
    for path in _current():
        assert path not in redirects, path
    for path in redirects:
        assert path.startswith("/wp-content/uploads/") and path.lower().endswith(".pdf"), path


def test_the_superseded_files_stay_on_disk_and_in_the_manifest():
    entries = {entry["file"]: entry for entry in json.loads(MANIFEST.read_text())["files"]}
    for path in _redirects():
        assert (SITE / path.lstrip("/")).is_file(), path
        assert entries[path.lstrip("/")]["kind"] == "preserved", path


def test_the_address_manifest_lists_the_same_superseded_paths_under_each_document():
    # check-urls.sh asserts the 301s from these lists.
    by_alias: dict[str, list[str]] = {}
    for source, target in _redirects().items():
        by_alias.setdefault(target, []).append(source)
    for document in _documents():
        assert sorted(document.get("superseded", [])) == sorted(by_alias.get(document["alias"], [])), \
            document["alias"]
        assert document["path"] not in document.get("superseded", [])


def test_the_redirects_are_in_the_server_block_and_in_the_image():
    nginx = NGINX.read_text(encoding="utf-8")
    server = nginx[nginx.index("    server {"):]
    include = "include /etc/nginx/conf.d/superseded-documents.conf;"
    assert server.count(include) == 1
    # Beside the other redirects, before the location blocks they must beat.
    assert server.index("include /etc/nginx/conf.d/redirects.conf;") < server.index(include) \
        < server.index("location ^~ /wp-content/uploads/")
    copies = [line for line in DOCKERFILE.read_text(encoding="utf-8").splitlines()
              if line.startswith("COPY ") and "deploy/superseded-documents.conf" in line]
    assert len(copies) == 1 and copies[0].rstrip().endswith(" /etc/nginx/conf.d/"), copies


def test_the_uploads_location_no_longer_promises_every_dated_pdf_for_good():
    nginx = NGINX.read_text(encoding="utf-8")
    comment = nginx[:nginx.index("location ^~ /wp-content/uploads/")].rsplit("# ── Documents", 1)[1]
    assert "for good" not in comment
    assert "superseded" in comment and "superseded-documents.conf" in comment
