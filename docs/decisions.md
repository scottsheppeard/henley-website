# Decisions

Choices made while rebuilding thehenley.com.au, with the reasoning that would
otherwise be lost. Newest first within each section. The scope this works to is
[the review](2026-09-09-rebuild-review.md); the build order is
[the plan](plan-2026-09-09-website-rebuild.md); the inventory of what the old
site does is [the baseline](2026-09-09-rebuild-baseline-and-proposal.md).

---

## Two streams: leave WordPress first, redesign second (2026-09-16)

The rebuild is split. `stream/replica` is preparing a static export of the
current site for cutover; `stream/website-rebuild` continues as the redesign.
The replica is not deployed yet, and the redesign has no review URL until the
replica is stable and `dev.thehenley.com.au` can be retargeted. The replica
specification is `docs/superpowers/specs/2026-09-16-legacy-replica-design.md`.

The enquiry receiver, id floor, timestamp format, bot protection, proxy trust,
webhook preservation, URL gate and drain procedure apply to the replica without
relaxation. The redesign owns its brief, paths, photography and form design.
The replica keeps the old form's visible fields except “How did you hear about
us?”, Scott's 2026-09-16 choice, and retains Gravity's CSS classes.

The replica is a short-lived, git-maintained bridge. It preserves the live
dependencies on Typekit, Font Awesome, gtag and both GTM containers. Task 11b
will make retired `dev.thehenley.com.au` upload references local production
assets, repairing a live broken-image defect. It will also make CSP and
local-resource/runtime failures fatal in the console gate while reporting the
known dead `GTM-M3MV9VG` tracking failures separately and nonfatally. Removing
or consolidating those dependencies remains a redesign decision.

---

## The primary button on the deep ground

**On Broadwater Deep the primary button is Warm Sand with Deep text, not the
kit's Henley Teal fill.**

The kit's `button-primary` is Henley Teal `#0E5B70` on white. Every hero and
enquiry band on this site sits on Broadwater Deep `#083B4A`, and teal on deep
measures about 1.5:1 — the main action on the page was the least visible
element in it, and on a phone in daylight it disappeared. Warm Sand `#D9CFC0`
on Deep is 7.9:1 and Deep text on Warm Sand is 9:1. The teal button is
unchanged on light grounds. Raised 2026-09-10 from a mobile review; like the
focus ring, this belongs back in the kit as an `on-dark` variant.

The same review stacked the hero's two actions full-width below 480px, gave
the header 12px of vertical padding and a phone icon on the number, marked the
current page with a 3px Paper rule and a semibold label, floored the mobile
hero photograph at 240px, and rounded the top corners of the first content
band over the deep hero. Body text was already 18px, weight 400, line-height
1.56 from the kit and was left as it is.

## Photography

**The sample uses the professional shoots already held in SharePoint and on
the old site, at the resolution we have, rather than waiting for anything.**

Twelve photographs were chosen on 2026-09-10 from the review pull in
`assets/` (inventories: `assets/sharepoint/README.md`,
`assets/existing-site/README.md`; the originals are untracked). The source
of each file in `src/images/` is recorded in `assets/sharepoint/README.md`
by original filename:

| Site file | Source | Shoot |
|---|---|---|
| `broadwater-aerial.jpg` | `_53a1178_20  brighter.jpg` | Jan 2015 aerial series |
| `apartment-balcony.jpg` | `220415_418.jpg` | Brand & Co, April 2015 |
| `apartment-balcony-parklands.jpg` | `_53a1098_08.jpg` | Jan 2015 series |
| `apartment-view-type-b.jpg`, `-lounge-type-b`, `-kitchen-type-b` | `View / Lounge and Dining / Kitchen Type B 2.jpg` | 2017 apartment shoot |
| `pool.jpg` | `220415_379.jpg` | Brand & Co, April 2015 |
| `sky-deck-bowls.jpg` | `_MG_0790.jpg` | 2016 pool/Sky Deck shoot |
| `care-nurse-resident.jpg` | `Page 4-1.jpg` | 2019 newsletter set, full res (no longer on the home page) |
| `care-level4-lunch.jpg` | `Shared Externally/Shared with Henley Care Directors/25-26Yr/Aug 25/Level 4 photos/lunch lv 4.docx` (embedded photo, 2092px) | Staff phone photo, June 2025, refurbished Level 4 |
| `care-dining-room.jpg`, `care-kitchen`, `care-chef`, `care-suite` | `THE HENLEY-PROOF-317 / 557 / 214 / 386.jpg` | Level 3 aged care shoot, 2048px proofs |

The aged care shoot exists in SharePoint only as 2048px proofs and the
photographer's details are gone. Scott's call: 2048px is more than the site
ever serves (the largest rendition is 1920px, and galleries top out at
1080px), so the proofs are used as-is rather than chased.

Source copies in `src/images/` are downscaled to 2400px JPEG so the repo does
not carry 5–8 MB originals; Astro generates the AVIF renditions at build.

**Level 4.** Scott asked for the refurbished Level 4 on the home page's care
tile (2026-09-10). SharePoint holds no professional shoot of it: the only
photographs are fourteen staff phone snaps from a June 2025 morning tea and
lunch, stored at 640px, with larger copies embedded in the Word documents
beside them. The lunch photograph is used at its 2092px embedded size. It is
good enough for a 4:3 tile served at 1080px and no more; a proper shoot of
Level 4 is the obvious next photography job.

**Consent.** `care-dining-room.jpg`, `care-level4-lunch.jpg` and `care-nurse-resident.jpg` show
identifiable residents and staff from 2019 marketing shoots. No consent record
was found in SharePoint. They stay in the sample so the GM can see the page
as intended; before launch either the consent is confirmed or they are
replaced with the no-people frames from the same shoots (the household
lounge, `PROOF-543`, and the balcony, `PROOF-27`, are already in `assets/`).

The four brand-kit exteriors that carried the first sample were removed from
`src/images/`; they remain in the brand kit and in `assets/existing-site/`.

### Stage 3: the remaining pages (2026-09-10)

Thirty-six more photographs, for the four amenity pages, the two feeds and the
fifteen posts. Two new sources join the SharePoint pull:

**The old site's own uploads** (`assets/existing-site/2023/`, inventory in that
folder's `README.md`). These are the photographs the WordPress site published,
so their provenance is the site's own history and each one's live role is
recorded. The bistro kitchen shots and the fifteen post headers come from here —
the posts' images were lost in the capture, which stored WordPress's lazy-load
`data:` placeholders rather than the files, so the index and the articles would
otherwise carry nothing.

**The ground-floor refurbishment renders.** `render-70-marine.jpg` and
`render-arrival.jpg` are the two "external 3D perspective" plates from
`26-01-14 The Henley_ID Concept Report_Rev D (3).pdf` (DBI, Rev D, 14 January
2026), extracted from the PDF at their embedded 3840x2070 rather than
rasterised. `render-atrium.jpg`, `render-courtyard.jpg` and
`render-terrace-evening.jpg` come from the brand kit's
`06_Imagery/Renovation_Renders/`, which holds screenshots of a viewer rather
than the plates themselves; the terrace frame had the viewer's toolbar chopped
off its foot, and the other two were already clean.

`scripts/build-assets.sh` says renders are deliberately not copied because
labelling them is a content decision rather than an asset one. Scott made that
decision on 2026-09-10: the bistro is a building site, so `/dining/` leads with
what is coming. **Every render on the site carries a visible "Render" label and
a caption naming the concept report and its date.** They are a January 2026
concept, not a photograph of anything that exists, and nothing about them is
committed to.

**The Hub.** `hub-*.jpg` are from the July 2026 Hubstitute opening — the
temporary hub running while the ground floor is refurbished (Scott,
2026-09-10). Captioned as temporary, so the site does not show a room as
permanent that is scheduled to be replaced by the renders beside it.

**Resolution.** Amenity heroes keep the 2400px source the first twelve used.
The fifteen `post-*.jpg` are held at 1600px instead: the largest rendition any
of them gets is a 1200px article header, and the index thumbnail is 600px, so
2400px was a megabyte each of repository weight that the site never serves.

**Consent.** The same caveat as the first pull, and it now reaches further.
`post-art-classes`, `post-fashion`, `post-high-tea`, `post-dietitian`,
`post-lego`, `post-connections`, `post-health`, `post-questions`,
`post-advantage`, `post-aged-care-approach`, `post-care-tailored`,
`post-home-care`, `supported-living-tea` and `hub-*` all show identifiable
residents, staff or visitors. Every one of them was published on the live
WordPress site or is Scott's own 2026 photography, which is why they are used
here — but *published before* is not the same as *consent on file*, and the
2023 resident photographs are now three years old. Before launch: confirm, or
replace. `parklands-*` and `gym*` have no identifiable faces and need nothing.

**Licence.** The old site's `beach-1.jpg`, `standup.jpg`, `swimming.jpg` and
`shopping.jpg` were the location page's tiles and read as stock; none of them
were taken. The Broadwater Parklands frames from the Brand & Co April 2015
shoot (`parklands-*.jpg`) say the same thing about the neighbourhood with a
licence the business actually holds.


## Node version

**The repo pins Node 22 in `.node-version` and selects it per-repo, never globally.**

Astro 7 requires Node >= 22.12. The host's default is 20.20 from
`/mnt/persistent/node/bin`, and it has to stay there: `raceimages-webapp`'s
`node_modules` contains native modules (`sharp`) built against the Node 20 ABI,
and a silent bump to 22 would break its builds.

So Node 22.23.2 is installed under `~/.local/share/fnm` and reached two ways:

- **Interactive shells** — `~/.bashrc` evaluates `fnm env --use-on-cd`, which
  switches Node only on entering a directory that pins one. `cd` into this repo
  gives 22; everywhere else keeps 20.
- **Everything else** — `scripts/with-node.sh <command>`. Landing checks, agent
  shells and cron are non-interactive, never load `~/.bashrc`, and so would get
  Node 20. The wrapper resolves `.node-version` through `fnm exec` itself, so it
  works regardless of the caller's PATH. The stream tooling's checks for this
  repo are registered as `scripts/with-node.sh npm run check` / `... npm run
  build` for exactly this reason, and `npm ci` in a fresh worktree must be run
  through it too.

`FNM_RESOLVE_ENGINES=false` is set alongside, and is load-bearing rather than
tidiness: with fnm's default of `true` it also honours `package.json` `engines`,
and `raceimages-webapp` declares `node >=20`, which the newest installed version
satisfies — so entering that repo would silently hand it Node 22. With engines
resolution off, only `.node-version` and `.nvmrc` count.

`.node-version` says `22` rather than `22.23.2`, matching the `node:22-bookworm-slim`
build stage in the Dockerfile. The lockfile, not the Node patch level, is what
makes the build reproducible.

## Fonts

**Self-hosted Avenir Next WOFF2 subsets, on the basis that a web licence was
bought with the design package.**

The brand kit ships desktop-licensed Linotype TTFs (`05_Fonts/`,
Regular and Demi) with no WOFF2 and no licence file. The baseline document read
that as "no web licence exists"; that inference does not follow from the files
present. Scott confirmed during planning that a web licence was purchased as
part of the design package, and this build proceeds on that basis. If the
entitlement turns out to be desktop-only, the fallback chain below already
carries the site and only `src/styles/fonts.css` changes.

Fallback stack stays in place regardless: Avenir Next LT Pro → Avenir → Calibri
→ system sans, per the brand style guide.

## Focus ring colour departs from the brand kit

**The site's focus ring is Henley Teal on light grounds and Warm Sand on dark,
not the kit's Coastal Mist.**

`DESIGN.md` nominates Coastal Mist `#6FA3B2` as the focus ring. Against the
Paper page ground `#FAF9F6` that is **2.64:1**, below the 3:1 that WCAG 2.2
SC 1.4.11 requires of a focus indicator — a keyboard user would lose track of
where they are on the page. The substitutes measure 7.26:1 (Henley Teal on
Paper) and 7.86:1 (Warm Sand on Broadwater Deep).

This is a finding about the kit rather than a preference, and it should go back
to the kit rather than living only here: any Henley interface using that token
on a light surface has the same problem, not just this website. Raised with the
brand kit; until it changes, `--color-focus-ring` is deliberately unused by this
site and `src/styles/global.css` says why.

The same measurement pass moved two pieces of small text off Driftwood
`#8A7E6C`, which is 3.78:1 on Paper — fine for the accordion's plus/minus marks
at the 3:1 non-text threshold, under the 4.5:1 minimum for words. The
"(optional)" markers on form fields and the contact page's field labels are the
words most worth being able to read.

## Enquiry intake identity

**New submissions get ids starting at 100000.**

henley-utils de-duplicates against the full set of ids already in
`data/forms.db` (currently 1674–5229), not a high-water mark, and Salesforce
upserts on `WebFormID_c__c` keyed by that id. A store restarting at 1 would
therefore either be silently skipped as "already processed" or, worse, overwrite
an unrelated Lead. Starting well above the historical range removes both. No
historical enquiries are migrated — Salesforce already holds what matters.

## Enquiry form fields

**Four visible fields, down from seven.** Scott's instruction was to treat the
old Gravity Form as a guide rather than a specification, and to weigh completion
rate against what is genuinely useful when an enquiry is processed.

What the form asks now:

| Field | Required | Why it earns its place |
|---|---|---|
| Name | yes | Needed to reply, split into Salesforce FirstName/LastName, and read by the spam classifier. |
| Email | yes | The reply channel that always works, and `_find_existing_lead` matches on it first — it is how a repeat enquiry becomes a Task on the existing Lead instead of a duplicate. |
| Phone | no | Read by the classifier (an Australian number is authenticity evidence), matched second for duplicates, and the channel the sales team actually uses to arrange a visit. Encouraged, not required: making it mandatory would cost the privacy-conscious more than the extra numbers are worth. |
| Your message | no | The classifier's main signal, and the only field a salesperson reads before picking up the phone. |

What it stopped asking:

- **"How did you hear about us?"** Free text, so the answers were never
  analysable in aggregate. The classifier does not read it — it reads name,
  email, phone and message only. It reached Salesforce as
  `ReferralSource_c__c`, which is enrichment, not routing. And it asks a
  visitor to do attribution work that GA4 and the two Google Ads click
  conversions already do properly. It is the field on the old form with the
  worst ratio of completion cost to processing value, so it goes.
  The database column stays (unwritten) so the 9-tuple henley-utils reads keeps
  its shape and the question can return without a schema change.

- **"How can we help?"** as a question. The two interest checkboxes still
  exist and still populate `InterestType_c__c`, but on a service page the form
  arrives with the matching box already ticked, from the page the visitor is
  on. Someone enquiring from `/private-aged-care/` has already told us what
  they are interested in; asking again is a question that costs a completion
  and buys nothing. They remain visible and changeable, so the pre-selection is
  honest rather than hidden, and `/contact/` — reached from the nav, with no
  context to infer from — asks properly.

Nothing was added. "Preferred contact time" and "are you enquiring for
yourself?" were both considered and rejected: the second is something the
classifier already infers from the message, and paying a question for an
answer you can infer is a bad trade.

`page_path` is stored with every submission, so the context the form used is
recoverable later even though the visitor never typed it.

## Bot protection

**Honeypot, per-IP and daily caps and a body-size limit at launch. No CAPTCHA.**
Recorded as a recommendation Scott can overturn.

The live WordPress form has a reCAPTCHA add-on installed but serves no
reCAPTCHA script, so today's effective protection is already the honeypot alone.
Legitimate volume is a handful a week, and the downstream classifier already
separates spam from the six categories. Leaving CAPTCHA out keeps the receiver
free of any outbound credential and lets the form work as a plain POST without
JavaScript — reCAPTCHA v3 and Turnstile both require client-side JS, so keeping
one would have meant either breaking the no-JS path or shipping a promise the
page cannot keep. If spam becomes a classifier-cost problem, Turnstile can go
behind the same endpoint later.

### The minimum fill-time is gone (2026-09-10)

It was in the list above and it has been removed. The form sent a timestamp
taken from `Date.now()` on the visitor's device; the receiver subtracted it from
*our* clock. A device running five minutes fast therefore produced a negative
elapsed time, failed the three-second floor, and was answered with the same 303
and thank-you page a successful enquiry gets — while nothing was stored. The
visitor was told their enquiry had reached the team. It had not.

That is the wrong failure to accept for the protection on offer. The value was
optional, client-supplied and trivially forgeable, so it stopped only the bots
that were not trying; and it discarded real enquiries from wrong clocks,
autofill, password managers and assistive tools, all of which submit quickly.
No monotonic client timer was substituted: a timing signal that cannot be
trusted should not be the thing that decides whether an enquiry exists.

What remains is the honeypot, the corrected per-IP limit, the daily cap and the
body-size limit — and, importantly, a success redirect that now means a stored
row. `sent=1` in the URL still proves only that the browser was redirected; the
stored row is the receipt, and downstream delivery is `sf_pushed` /
`non_sales_notified` in henley-utils.

### X-Forwarded-For has one owner (2026-09-10)

`TRUSTED_PROXY_IPS` in the receiver, and nothing else. The container also ran
uvicorn with `--proxy-headers --forwarded-allow-ips '*'`, which rewrote
`request.client` from a header anybody could send, before the receiver's own
logic saw the peer — so the per-IP cap was bypassable by inventing a first hop
per request. The Dockerfile now says `--no-proxy-headers`, the receiver parses
the last hop and validates it as an address, and a malformed chain falls back to
the peer rather than to whatever the client wrote. `scripts/check-proxy-trust.sh`
proves it through a real proxy, because no in-process test could.

### The trusted proxy is a network, not an address (2026-10-06)

`TRUSTED_PROXY_IPS` now takes CIDR networks as well as addresses, and the
deployed value is the website Docker network's subnet — `192.168.176.0/20` for
`henley-website-prod-net`, `192.168.160.0/20` for `henley-website-nonprod-net` —
instead of `npm-attachment`'s address on it. An entry that is neither an
address nor a network stops the receiver starting, and an untrusted peer that
sends `X-Forwarded-For` is logged, once per peer.

The address was re-read whenever NPM was recreated, on the belief that only a
recreation moved it. That was wrong: Docker allocates addresses on a
user-defined network in container start order and does not remember who had
what. The host reboot of 2026-09-27 07:26 gave `henley-website-prod` `.2`, the
receiver `.3` and NPM `.4` on the production network. The receiver went on
trusting `.2`, so from 10:46 that day every visitor was counted as NPM, the
three-an-hour per-visitor cap acted as a site-wide cap, and 758 POSTs were
refused with 429 in four bot-flood hours. Nonprod drifted the same way.
Nothing logged it. The details are in
[the cutover record](2026-09-24-cutover-record.md), "Proxy address drift, found
2026-10-06".

The network is the boundary because it is the only way in. The receiver
publishes no port, so its only peers are the containers on its network — NPM,
the static site's nginx and the receiver itself — and the Docker host, from the
bridge gateway, which is inside the subnet. Keystone's
`docs/network-segmentation.md` already makes NPM the only one of those
containers on any other network. Docker keeps a network's subnet across reboots
and container recreations; it changes only if the network itself is deleted
and recreated.

**Accepted:** a container on the website network that reaches the receiver
directly may assert a visitor address with `X-Forwarded-For`, and so may a
process on the host, through the gateway. Today those containers are NPM and
one read-only static nginx. `scripts/check-proxy-trust.sh` proves the receiver
has exactly that property (its `cidr-inside` scenario) rather than assuming it.

**The step up, not taken.** If that set ever needs narrowing, NPM can inject a
shared-secret header on the `/api/enquiry` location and the receiver can
believe `X-Forwarded-For` only alongside it. Not taken because it fails the same
silent way this did: a proxy host recreated without the header makes NPM an
untrusted peer again, and every visitor shares one bucket.

Two other fixes were rejected. Pinning NPM's address with `ipv4_address` means
recreating NPM, which interrupts every site it fronts, and a pinned address is
not reserved from Docker's dynamic pool, so another container can take it
first. Resolving the proxy's container name (`npm-attachment` then, `npm` since 2026-10-07) at runtime trusts whatever a cached
lookup said until its TTL runs out. And nothing else needs NPM's address:
henley-aws, keystone, vertex and henley-utils were searched for anything that
reads it, and nothing does.

## Favicon

**Provisional only.** The brand kit has just the wide wordmark — no compact or
stacked mark, no favicon. A monogram derived from the wordmark's "H" lives in
this repo, *not* in the brand kit, and is flagged for Scott as a brand decision
rather than treated as an addition to the canonical kit.

## Enquiry conversions (2026-10-07)

What Google Ads and Analytics are told when somebody sends an enquiry, and what
is kept so they can be told more later. Scott approved all three parts on
2026-10-07. The marketing partner asked on 2026-09-23 for conversions on
completed enquiries rather than on clicks.

**The event is proved by a cookie, not by the address.** From 2026-09-24 the
thank-you page pushed `enquiry_submitted` whenever its address carried
`?sent=1`. The receiver sends a honeypot hit to that same address on purpose, so
spam was counted, and so was anyone who opened the link. Now the receiver sets
`henley_enquiry` on its redirect only after it has stored the enquiry. The
cookie lasts ten minutes, is scoped to `/thank-you/`, and the page deletes it as
it reads it. No cookie, no event. A page-view trigger on `/thank-you/`, which is
what the unpublished 2024 tag in the container used, has the same fault as
`?sent=1` and also counts every reload.

A honeypot hit gets the redirect without the cookie. A bot that compared
response headers could tell the two apart; none of the ones we see do, and the
alternative was training Google's bidding on spam.

**The event carries a reference and two hashes.** `enquiry_ref` is a random
token, used as the conversion's order id so Google can de-duplicate. It is not
the enquiry id, which is sequential and is the Salesforce key.
`enquiry_user_data` holds SHA-256 hashes of the email address and, when it can
be put in E.164, the phone number. This is Google's "enhanced conversions for
leads": it lets Google match a conversion to a signed-in user when the click
cookie is missing, and it is what a later upload of qualified leads matches on.
The receiver hashes; the typed values never reach the page or the cookie. The
privacy policy has to say that a hashed identifier is shared with Google for
advertising measurement.

**The click is stored beside the enquiry.** The receiver reads the `_gcl_aw`,
`_gcl_gb` and `_ga` cookies from the form post and writes them, with the
reference, to `enquiry_attribution`. They are read from cookies rather than
hidden form fields so that the form still needs no script. The table is separate from `enquiries` because that table's
shape is the contract with henley-utils.

`enquiry_attribution` exists so that Henley can later tell Google which
enquiries became real leads, which is the measurement the bidding should
eventually optimise for: the form event still fires for an enquiry the
classifier later marks as a sales pitch. Since 9 December 2026 the
henley-utils lead job also reads it, read-only, to decide whether a real
person sent an enquiry: see the next section.

## Enquiries the classifier cannot place (2026-12-09)

The henley-utils classifier files an enquiry with too little in it as
"uncertain", and until 9 December 2026 those went nowhere. People who tick a
box and leave the message blank land there. Of the 15 enquiries that came from
a Google ad click between 7 October and 8 December, five were dropped this
way. Four were added to Salesforce by hand on 9 December, marked unverified;
the fifth person had also made contact directly and was already there. A
sixth, from 3 October (before click recording began, Australian phone
number), was found by replaying the rule below and added the same day.

**The rule (Scott, 9 December 2026).** An uncertain enquiry goes to Salesforce
as a lead whose description begins "UNVERIFIED WEBSITE ENQUIRY" when the
website recorded an ad click with it, or the Analytics cookie came with the
form, or the phone number is Australian. Otherwise it stays filtered. The
rule is in `scripts/update/update_salesforce_leads.py` in henley-utils
(`unverified_reason`), not in the classifier's prompt.

**Why not the tick-boxes.** The first idea was to show the classifier the
two interest tick-boxes. Of the 239 spam and sales-pitch submissions since
24 September, 235 had ticked them, so a tick says nothing. The cookie does:
9 of 190 spam and sales-pitch submissions carried one, against 19 of 20
genuine leads. Replayed over the 294 submissions since 24 September, the rule
passes on 6 of 24 uncertain enquiries and none of the spam.

**This makes the two cookies part of a contract.** The receiver must keep
writing `gclid`, `gcl_aw`, `gcl_gb` and `ga_client` to `enquiry_attribution`
under those names. A consent banner that withholds the Analytics cookie would
weaken the rule to the phone number alone.

**Hourly, not nightly.** The same day the lead job gained a run at five past
each hour from 7 am to 6 pm (`updates/salesforce_leads.sh` in henley-utils).
Leads had been reaching Salesforce a median of ten hours after the enquiry.
The 00:30 run is unchanged.


## Staff training pages (2026-12-09)

**`/training/<module>/` is public, unlinked and noindex. The files are
`public/training/`, and one nginx file, `deploy/training.conf`, serves them
from both sites.** The first module is `/training/fire/`: the General
Manager's fire safety module v1.4, emailed 7 December 2026 and published the
same day at his request.

**Why public.** The audience includes care and kitchen staff with no Henley
login, on shared desktops and their own phones (agreed with the General
Manager, 8 September 2026). A sign-in would lock them out.

**Unlinked is not secret, so nothing internal goes on these pages (Scott,
9 December 2026).** No staff or resident names, no internal extension numbers
and nothing that says where to find them. The emailed module had no names. It
did give Reception's extension in the RACE "Alarm" step, and its photo showed
the Level 2 evacuation diagram above the call point. The public copy differs
from the emailed file in exactly three ways: the extension number is gone
("Contact Reception: say where the fire is…"), the photo is cropped to the
call point, and a robots meta tag is added. The General Manager has been told
and asked how staff should be pointed to the number (Review Desk, To send
`gm-2026-12-09-fire-training-live`). Still on the page, for his judgement:
where the Fire Control Room is, who is Chief Fire Warden on each shift, and
the line saying the list of residents who need assistance is held in the Fire
Control Room.

**Its own Content-Security-Policy.** A module is one file of inline script,
inline style and inline handlers, which the redesign's policy will not allow,
and it needs none of the analytics hosts the replica's policy allows. So
`training.conf` starts from `default-src 'none'` and adds only inline script
and style, Google Fonts and `data:` images. `connect-src 'none'`: the page
cannot call anywhere.

**Surviving the redesign.** Astro copies `public/` into its build, and both
nginx configs include `training.conf`. `replica/tests/test_training.py` fails
if either site drops it.

**Records are the General Manager's process, not ours yet.** The last screen
has a `mailto:` link to Reception with the record filled in, and a print
button with signature lines for the Head of Department. The page sends
nothing and stores nothing. Known limits: on a device with no mail program
the button does nothing; the sender can edit the record; every check runs in
the browser, so the record is a self-declaration; the quiz has no pass mark.

**Deferred until after the Christmas break (Scott, 9 December 2026):
capturing completions ourselves.** The outline, so it is not rediscovered:

- A second endpoint on the enquiry receiver, with its own table and its own
  limits. Staff on site share one public address, so the enquiry form's three
  an hour would block them, and a shared daily cap would let training traffic
  shut out real enquiries.
- It stores what was typed and always gives the same answer. It holds no
  staff list and looks nothing up, so neither the answer nor its timing can
  tell a visitor whether a name belongs to a staff member. The cost: someone
  who mistypes their name is also told "recorded", so the review list has to
  catch them.
- An inside job loads Keystone. `core.staff_credentials` and the
  `fire_evacuation_training` type already exist (keystone migration 0045).
  Keystone's rule is that nothing fuzzy writes a staff record: a unique exact
  name match becomes a `pending` credential, everything else goes to a review
  list, and the notification carries a count, never the typed text. No AI in
  the first build.
- Blocked on staff data reaching Keystone production (keystone stream
  `staff-registry-sync`).
- Forgery is the open weakness, not leakage: anyone can type a real name. A
  staff code in the link, checked by the loader, and `pending` until a
  manager verifies.

**Checks.** `scripts/check-training.sh <site>` for the headers and for
anything linking to it; `scripts/check-training-walkthrough.mjs <site>` takes
the module from name to record in a browser and fails on any policy violation.

**Source of the public copy.** The mail connector would not hand over the
attachment as a file, so the copy was built from the text it returned. The
walkthrough is the evidence that it is whole.
