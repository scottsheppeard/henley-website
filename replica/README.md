# Replica of thehenley.com.au

A static copy of the WordPress site, served by nginx in place of WordPress so
the public sees no change. It lets the site leave WordPress while the redesign
in `stream/website-rebuild` takes its time. The binding design is
`docs/superpowers/specs/2026-09-16-legacy-replica-design.md`.

## What is here

| Path | What |
|---|---|
| `export.py` | Fetches the live site and writes `site/` and `manifest.json`. It uses the standard library only. |
| `form.html` | The contact form: name, email, phone, two interest checkboxes and enquiry. It posts to the receiver in `../forms/`. |
| `site/` | The generated site: 28 pages, 404 page, two feeds, sitemaps, `robots.txt`, the same-origin assets they use, and the preserved files below; and, made by hand since cutover, the facts page `/at-a-glance/` and `llms.txt`. |
| `manifest.json` | Every file in `site/`, its source URL and SHA-256. |
| `compare.mjs` | Screenshot comparison of live and a candidate at 390 and 1280 px. |
| `console-check.mjs` | Per-page CSP violations, runtime errors and external-request failures. CSP and local-resource/runtime errors are the gate; external tracking failures are reported separately. |
| `tests/` | Post-processing-rule tests against the 2026-09-09 capture. |

## Refresh the export

Do this the evening before cutover and whenever the live site changes.

    forms/.venv/bin/python replica/export.py

The export must run on this host: the manifest's `preserved` section names
files no page links to but outside callers still fetch (the brand asset tree
behind every staff email signature, every dated VCD and fee revision, two
notification-email images), and they are copied from the WordPress web root
on disk, `/mnt/persistent/prod/www_henleycomau` (`--webroot` to change). The
export refuses a glob that matches nothing or misses one of its samples;
`scripts/check-urls.sh --strict` asserts the samples on the deployment. Keep
the web root until the export is no longer refreshed.
    git diff --stat replica/
    forms/.venv/bin/python -m pytest replica/tests -q

Read the diff before committing. Two runs against an unchanged site differ only
in `fetched_at` in the manifest, so a changed generated file needs an
explanation. After Task 11b, references to retired
`dev.thehenley.com.au/wp-content/uploads/` are fetched from the production
origin and made local: restored images are an intentional screenshot difference
from the broken live page, not a fidelity failure.

When removing assets, do not audit an in-place refresh: the exporter writes the
current output but does not remove stale files already in its output directory.
Export to a fresh directory and manifest, then review that complete candidate
before replacing `site/`:

    audit_dir=$(mktemp -d)
    forms/.venv/bin/python replica/export.py --out "$audit_dir/site" --manifest "$audit_dir/manifest.json"
    git diff --no-index --stat replica/site "$audit_dir/site" || true
    git diff --no-index --stat replica/manifest.json "$audit_dir/manifest.json" || true

The fresh manifest audits files emitted in that run; it does not prove that an
in-place `site/` directory contains no stale files. Review the candidate and
its manifest before deliberately replacing the committed export.

## Verify a deployment

    scripts/check-urls.sh --strict --noindex https://dev.thehenley.com.au        # --indexable for prod
    scripts/with-node.sh node replica/compare.mjs https://thehenley.com.au https://dev.thehenley.com.au
    scripts/with-node.sh node replica/console-check.mjs https://dev.thehenley.com.au
    SITE_DIR=replica/site scripts/check-enquiry-flow.sh

The staff training pages (`/training/`, from `public/training/`, not part of
the export) have their own two checks, for any site:

    scripts/check-training.sh https://dev.thehenley.com.au
    scripts/with-node.sh node scripts/check-training-walkthrough.mjs https://dev.thehenley.com.au

`docs/decisions.md`, "Staff training pages", says what may and may not go on
them.

The comparison normally reports `/contact/` at both widths because the
replacement form is shorter. After Task 11b it can also report pages where the
retired dev-host image URLs have been restored. Review those restored-image
differences; any other difference needs investigation.

`console-check.mjs` must report zero CSP violations and zero local-resource or
runtime errors. It reports external network failures separately and does not
fail the gate for the known dead `GTM-M3MV9VG` container or its aborted beacons;
that tag remains preserved unless Scott decides otherwise.

## Editing content (rare)

Edit HTML under `site/` directly, commit, and deploy. The next `export.py` run
will overwrite it with what WordPress serves, so an edit that must survive a
refresh needs to be made in WordPress while it exists, or the refresh skipped.
After cutover `site/` is the only source.

To publish a new Village Comparison Document or Schedule of Fees, in this
order:

1. Copy the PDF to a new dated path under `site/wp-content/uploads/<yyyy>/<mm>/`
   (long-cached, so that path must never change) and over the stable copy
   under `site/documents/` (`village-comparison-document.pdf` or
   `schedule-of-fees.pdf`: served `no-cache`, and what the pages link to). The
   suite fails while the two differ.
2. Point the `documents` entry in `source/migration-manifest.json` at the new
   dated path, move the old dated path into that entry's `superseded` list,
   and add a line for it to `deploy/superseded-documents.conf`, so that it
   answers 301 with the stable address like every earlier revision. The suite
   fails until both are done.
3. Re-check every figure on `/at-a-glance/` (`site/at-a-glance/index.html`)
   and in `site/llms.txt` against the new document, and correct them and the
   figures pinned in `tests/test_at_a_glance.py`.
4. Update the "as at" and "dated" dates in both files, and the dates the two
   test files pin (`tests/test_at_a_glance.py`, and for the Village Comparison
   Document `tests/test_llms_txt.py`).
5. Change the facts page's dates to the day of the change: its
   `article:modified_time` and JSON-LD `dateModified` (`MODIFIED` in
   `tests/test_at_a_glance.py`), its `<lastmod>` in `site/sitemap-pages.xml`,
   and that sitemap's `<lastmod>` in `site/sitemap-index.xml`.
6. Set the freshness pin, `CHECKED_AGAINST` in `tests/test_at_a_glance.py`,
   to the new file's SHA-256, which the failing test prints. It says the page
   and `llms.txt` were checked against that file, so it comes after steps 3
   to 5, not before.
7. For a Village Comparison Document, update the Currency paragraph in
   `docs/village-comparison-document.md`.
8. Last, because every step above changes files, update `manifest.json` for
   every file touched: the new dated file as an `asset`, the old one as
   `preserved`, the stable copy's hash and source, the facts page,
   `llms.txt`, both sitemaps, and the counts.
9. Run the tests, deploy nonprod, run `scripts/check-urls.sh --strict`, then
   deploy prod and check again.

`/supported-living/` links the dated Schedule of Fees, not its stable address,
so after the next schedule that link reaches the new one through the
redirect.

## The facts page, `llms.txt` and superseded documents (December 2026)

Scott decided on 11 December 2026 that the facts that otherwise exist only in
the two PDFs should also be plain text that AI assistants and search engines
can read, and that none of them should be handed a superseded revision.

- `/at-a-glance/` (`site/at-a-glance/index.html`) sets out the apartments,
  entry prices, weekly fees, exit fees, facilities and care on one page, with
  the Village Comparison Document link under its opening paragraph (section
  74(6), `docs/village-comparison-document.md`). It is built on
  `/disclaimer/`'s shell, and its look is one `<style id="henley-facts-css">`
  block in the head. It is deliberately linked from no page: the pages
  sitemap and `/llms.txt` are the only ways to it. `tests/test_at_a_glance.py`
  fails if any other file in `site/` names it, pins every figure, pins the
  SHA-256 of the two documents it was checked against, and (where
  `pdftotext` is installed) finds each dollar amount in the document it came
  from. On a deployed site `scripts/check-urls.sh --strict` expects it to
  answer 200 with HTML that names itself as canonical, and `/llms.txt` to
  answer 200 `text/plain`: both are `extra_urls` entries in
  `source/migration-manifest.json`.
- `/llms.txt` (`site/llms.txt`, in the llmstxt.org shape) describes the site
  for AI assistants: a summary, the key facts, and links to the facts page,
  the two documents and the main pages, as absolute live addresses. nginx
  serves it as UTF-8 text, cached for an hour like `robots.txt`, which is
  unchanged. `tests/test_llms_txt.py`.
- Superseded revisions redirect. Every dated Village Comparison Document and
  Schedule of Fees under `site/wp-content/uploads/` except the current one
  answers 301 with its document's stable address under `/documents/`. The
  files stay in `site/` and in `manifest.json` as `preserved`, so removing a
  line serves the file again, though browsers and crawlers that have already
  seen the 301 may keep following it. The list is
  `deploy/superseded-documents.conf`.
  The same paths are each `documents` entry's `superseded` list in
  `source/migration-manifest.json`, which is what `scripts/check-urls.sh
  --strict` reads: it asserts each 301, its target and that the target is a
  PDF, and counts a preserved-file sample that is superseded as satisfied by
  its redirect rather than expecting a 200. `tests/test_superseded_documents.py`
  derives the list from the files on disk and the current `documents` paths,
  and fails if the conf or the manifest disagrees with it.

## The home page test (December 2026)

For four weeks from December 2026 the home page is a test, `home-cta`: does
a home page with a call to action bring more visitors to a way to enquire (a
phone call, the enquiry form in view, an enquiry sent)?

- **A** is today's home page, `site/index.html`.
- **B** is the same page with a band after the opening photograph and again
  before the footer: a button to `/luxury-retirement-living/` and a tap-to-call
  link to 07 5591 2111. It is `experiments/home-cta/b.html`, built from A; the
  bullet about the test under "What was changed from what WordPress served"
  says how.

To look at either, open `/?ab=a` or `/?ab=b` on dev or live. Opening either
link once marks that browser as not counted for the rest of the test, on every
page: the answer sets a `henley_ab_skip` cookie, and the tracker sends nothing
from a browser that holds it. The cookie belongs to the one site that set
it, so to be left out of the live count staff should open one of those links
on thehenley.com.au itself, once in each browser on each phone and computer
they use, before the test starts or as soon as they can; a preview opened on
dev only leaves that browser out on dev. To be counted again, clear the
site's cookies.
`/index.html` is always A.

The server answers `/` itself (`deploy/experiment-home-cta.http.conf` and
`deploy/experiment-home-cta.conf`). A visitor without a `henley_ab_home`
cookie of `a` or `b` gets a side at random, half and half, and the answer sets
the cookie; a visitor with it gets that side again, for 35 days. Any answer to
`/` but a preview also gives a visitor who has none a `henley_ab_id` visitor
id, set by the server because Safari keeps a cookie that a script writes for
only 7 days. Every answer to `/` is `Cache-Control: private` with
`Vary: Cookie`, so no cache hands one visitor's side to another, and
Googlebot is split like anyone else. The tracker,
`experiments/home-cta/track.js` at `/ab/home-cta.js`, runs on `/`,
`/contact/`, `/luxury-retirement-living/` and `/thank-you/` and reports each
event to `/ab/hit` and to Google Analytics as `abhome_<variant>_<event>`.
After every deploy:

    scripts/check-home-cta.sh https://dev.thehenley.com.au    # and https://thehenley.com.au

Results: `/ab/hit` answers 204 and keeps nothing itself; the record is the
proxy's access log, which keeps every request line with its query string.
`scripts/google/ab_home_report.py` reads it, with Google Analytics beside it
as a cross-check. From the repository's top directory, with the day the test
went live:

    ~/.venvs/henley-google/bin/python scripts/google/ab_home_report.py --since YYYY-MM-DD --ga

Its header gives the end of the four weeks (`--since` plus 28 days). It
prints, per side, the visitors who saw the home page, how many of them
reached a way to enquire (the test's measure) and what they did, with B's
rate minus A's, its 95% interval and Fisher's p. Under that measure is a
second row, the visitors who tapped a phone link or sent an enquiry, as
counts and shares only: following either version's button brings the
enquiry form into view, which already counts as reaching, so this row shows
who went further. Then one or two plain sentences. A winner is named only
when Fisher's test and the interval agree, and only with at least 30
visitors a side. When the two disagree the result is on the borderline: the
report says which way it leans and asks for the full four weeks, and once
they are up it says there is no reliable difference to act on. Otherwise it
says the gap is small enough to be chance, with what the numbers say about
B doubling A's rate or about how many more visitors it would take to tell.
Without `--ga` it needs no Google libraries, and if Google cannot be
reached it says so and reports the log alone. It counts from the start of
`--since` in Brisbane time, only visitors who saw the home page, and leaves
out robots and visitors seen on both sides.

The proxy keeps about five weeks of logs, so the report also keeps every hit
it reads in `/mnt/persistent/stor/henley-website-ab/home-cta-hits.csv` (time,
side, event, visitor id and page; no address or user agent). The first run
that finds hits in the live log creates that file. Run the report at least
once a fortnight while the test runs, so that no hit is rotated away before it
is kept. For dev, add `--prefix proxy-host-4_access.log --no-store`: dev's hits
never go in the live site's store.

Decide at the end of the four weeks, not at the first good-looking week:
looking every week and stopping when a difference appears lets chance pass
for a difference more often than the 1 in 20 the report allows for.

To end the test and keep A, remove:

1. From `deploy/nginx.replica.conf`, the two `include` lines for
   `experiment-home-cta.http.conf` and `experiment-home-cta.conf`, with their
   comments; from `deploy/Dockerfile.replica`, the test's three lines (two
   `COPY` lines and the `RUN touch` that dates B), with their comments. `/`
   then goes back to `location /` and `/index.html`.
2. `deploy/experiment-home-cta.http.conf`, `deploy/experiment-home-cta.conf`,
   `scripts/check-home-cta.sh`, `experiments/home-cta/` and the tests
   `tests/home-cta-track.test.mjs`, `tests/test_home_cta_pages.py`,
   `tests/test_home_cta_variant.py` and `tests/test_home_cta_server.py`.
3. In `site/`, as bytes, exactly what the test inserted just before
   `</head>`, newlines included (`\n` is a line feed; each occurs once): from
   `index.html`,
   `\n<meta name="henley-ab-home" content="a">\n<script src="/ab/home-cta.js" defer></script>\n`;
   from `contact/index.html`, `luxury-retirement-living/index.html` and
   `thank-you/index.html`, `\n<script src="/ab/home-cta.js" defer></script>\n`.
   Removing only the tags leaves blank lines behind. The four pages' entries
   in `manifest.json` must then be exactly what they were at commit 38f2c5b
   (`git show 38f2c5b:replica/manifest.json`); until step 2 removes it,
   `tests/test_home_cta_pages.py` checks that removing these gives those
   pages back.
4. This section and the bullet about the test below. Keep the report script
   and `tests/test_home_cta_report.py` until the results are written up.

To keep B instead, first copy `experiments/home-cta/b.html` over
`site/index.html`, then do the same, with two differences. In step 3, what
comes out of the new `index.html` is B's marker and the tag,
`\n<meta name="henley-ab-home" content="b">\n<script src="/ab/home-cta.js" defer></script>\n`,
and the two ` data-ab-cta="tour"` attributes; its `manifest.json` entry then
takes the new file's size and SHA-256 rather than going back to 38f2c5b's.
In step 4, replace the bullet about the test below instead of removing it,
with one that records the band as a permanent hand-made change: what it is,
where it sits on the page, and that its look is one
`<style id='henley-ab-home-css'>` block in the head. The visitors' cookies
are then read by nothing and expire within 35 days.

## What was changed from what WordPress served

Only these changes are intended; `tests/test_export.py` pins them.

- Removed: REST, oEmbed, RSD, shortlink, pingback and comments-feed discovery
  links; emoji script and style; generator and Site Kit meta tags; Gravity Forms
  JavaScript and its AJAX iframe.
- Replaced: the Gravity Form on `/contact/` with `form.html`.
- Added after cutover (2026-09-24, edited directly in `site/`; reworked
  2026-10-07): the `enquiry_submitted` dataLayer event on `/thank-you/`. It is
  pushed once, and only when the receiver's `henley_enquiry` cookie is
  present, which the receiver sets only for an enquiry it stored. The event
  carries a random reference and SHA-256 hashes of the email address and phone
  number. `?sent=1` is still removed from the address but no longer counts as
  proof. `tests/thank-you-event.test.mjs` runs the page's own script;
  `docs/decisions.md`, "Enquiry conversions", has the reasoning.
- Added after cutover (2026-10-07, edited directly in `site/`): two
  paragraphs in `/privacy-policy/` saying that Google Analytics and Google Ads
  are used, and that a hashed email address and phone number are shared with
  Google when an enquiry is sent. They had to be there before the Ads
  conversion tag was published.
- Added after cutover (2026-12-11, edited directly in `site/`): the enquiry
  form and two phone links on `/luxury-retirement-living/`, so Google Ads can
  send apartment searches to the page that describes the apartments instead
  of to `/contact/`. The form is `form.html` with "Apartment Living" already
  ticked and `page_path` naming this page; it sits in a new section after the
  opening one, the "Book a Tour" button jumps to it (`#enquire`) instead of
  leaving for `/contact/`, and the page now links Gravity's three stylesheets,
  which are what hide the form's spam-trap field. The section's own look is
  one `<style id='henley-enquiry-css'>` block in the page, copied from what
  `post-510.css` gives the contact page. The phone links are
  `tel:+61755912111`; Tag Manager counts a click on any `tel:` link as a
  call. `tests/test_landing_enquiry.py` pins all of it. No other page has a
  form, and a page can hold only one (its field ids are fixed).
- Added after cutover (2026-12-11, edited directly in `site/`): for the home
  page test (`home-cta`, four weeks from December 2026), the tag
  `<script src="/ab/home-cta.js" defer></script>` just before `</head>` on
  `/`, `/contact/`, `/luxury-retirement-living/` and `/thank-you/`, and on `/`
  the marker `<meta name="henley-ab-home" content="a">`, which tells the
  tracker which variant the page is. The tracker and the rest of the test are
  in `experiments/home-cta/`; ending the test removes the tags and the marker
  with it. `tests/test_home_cta_pages.py` pins where they are.
  Variant B, which the server sends to half of the home page's visitors, is
  not in `site/`: it is `experiments/home-cta/b.html`, built by
  `experiments/home-cta/build_variant.py` from `site/index.html` and
  `experiments/home-cta/band.html`. B is the home page with the marker saying
  `b`, one `<style id='henley-ab-home-css'>` block in the head, and a band
  after the opening photograph and again before the footer: the page's gold
  button, "Explore Luxury Apartments & Book a Tour", to
  `/luxury-retirement-living/` (it carries `data-ab-cta="tour"`, which the
  tracker counts), and beside it "or call 07 5591 2111" as a
  `tel:+61755912111` link. After any edit to `site/index.html`, run
  `python3 replica/experiments/home-cta/build_variant.py` from the
  repository's top directory;
  `tests/test_home_cta_variant.py` fails until B is rebuilt, and pins that B
  is A with those additions and nothing else.
- Replaced after cutover (2026-09-24): the Village Comparison Document. The
  23 September 2026 revision is at
  `wp-content/uploads/2026/09/Henley-Form-3-VCD-23-September-2026.pdf` and
  behind `/documents/village-comparison-document.pdf`; the home-page button
  now links the alias rather than the dated file, so the next revision is a
  file swap. The 1 July 2026 file stays at its dated path as a preserved file
  (since 11 December 2026 that path redirects to the alias; see the next item).
- Added after cutover (2026-12-11, Scott): the facts page `/at-a-glance/`,
  built on `/disclaimer/`'s shell and linked from no page, with its `<url>` in
  `sitemap-pages.xml`; and `/llms.txt`. Changed the same day: every superseded
  revision of the Village Comparison Document and the Schedule of Fees, which
  WordPress served at its dated path, now answers 301 with the stable address
  of the current one (`deploy/superseded-documents.conf`). "The facts page,
  `llms.txt` and superseded documents (December 2026)" above has the detail.
- Rewritten: same-origin references root-relative; retired dev-host upload URLs
  are treated as production assets and made local; the rotating WordPress
  nonces (including Elementor's click-tracking one, which only the uncached
  404 page rotated) are zeroed; Yoast child sitemaps are named `sitemap-pages.xml` and
  `sitemap-posts.xml`.
- Kept: Elementor, jQuery, WP Rocket lazy-load, both GTM containers, gtag, Yoast
  metadata, Typekit, Google Fonts and the Font Awesome kit.
