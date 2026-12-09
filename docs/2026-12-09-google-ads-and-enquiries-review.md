# Google Ads and website enquiries: review of 8 and 9 December 2026

Pup Digital's fortnightly update of 8 December said the cost of each
conversion had risen and that they did not know why. Scott asked for a review
of the Google accounts, the website's tracking and Salesforce before
replying. This is the record: what was changed, what was found, and what is
still open. Figures from the Google Ads account were read by Scott's browser
session, signed in as the Henley login, and are as at those two days.

The two emails that came out of it are on the Review Desk (To send):

- `gm-sales-2026-12-09-enquiries-google-ads`: plain-language summary to Blake
  and Giselle. **Sent 9 December at 10:21 am** (revision 3).
- `pup-2026-12-08-discover-policy-limit`: reply to Carrie Riessen at Pup.
  **Not sent when this was written** (revision 5). It was held so that Blake
  and Giselle saw the summary first.

## What was changed

| When (Brisbane) | Where | Before | After |
|---|---|---|---|
| 8 Dec | DNS at Crazy Domains | root TXT: SPF only | a `google-site-verification=` TXT added beside SPF. It must stay. |
| 8 Dec | Search Console | not verified since WordPress went | Domain property `thehenley.com.au` verified by DNS; `sitemap-index.xml` submitted; linked to the Analytics stream |
| 8 Dec | Analytics key events | `generate_lead` plus three left from the old site | `generate_lead` only; `find_the_henley_location`, `the_henley_form_submitted` and `conversion_event_contact` are no longer key events |
| 8 Dec, 2:20 pm | Tag Manager users | Carrie and Dani not on the container, though the 7 October email said they were | both invited: account User, container Publish |
| 8 Dec, 5:25 pm | Analytics Google tag `GT-TXH3QGV` | "Name and address" ticked under user-provided data | unticked (tag version 3) |
| 8 Dec, 5:38 pm | Analytics Google tag `GT-TXH3QGV` | automatic detection of user-provided data on | off (tag version 4) |
| 9 Dec, about 6:50 am | Ads account `751-464-6535`, enhanced conversions method | "Google Tag" | "Google Tag Manager" |
| 9 Dec, 6:53 am | Ads Google tag `AW-880243114` | automatic detection on, email only (version 2, published by "System", 5 Aug 2025) | off (version 3). "Allow user-provided data capabilities" stays on: the Tag Manager method needs it. |
| 9 Dec | Salesforce | five held-back enquiries absent | added as leads for Giselle, marked unverified |
| 9 Dec | henley-utils lead job | "uncertain" enquiries went nowhere; one run a night | see `decisions.md`, "Enquiries the classifier cannot place"; hourly run 7 am to 6 pm |

Not changed: the Tag Manager container (live version 3 since 7 October), and
anything in the Ads campaigns. On 9 December Scott decided to leave the
auto-apply settings, the negative keywords and the budgets as they are and to
put the questions to Pup. His recommendation on the brand campaign went to
Blake and Giselle only.

To put the two Ads settings back: set the method to "Google Tag" under Goals
> Conversions > Settings, and tick automatic detection (email) on the Ads
Google tag.

## What was found

### The main campaign shrank on 15 October

- Performance Max went from about 50 clicks a day to about 5 overnight on
  15 October, and the cost of a click rose from about $0.40 to $1.50-$3.
- Discover clicks: 1,075 in September, 721 from 1 to 14 October, 1 from 15 to
  31 October, 0 in November. Since then most of the budget has gone to Search
  partners.
- No website deploy, container publish or account change happened on those
  dates.
- The campaign is "Eligible (Limited)". Its one enabled asset group is
  limited under Google's "Health in personalized advertising" policy. Ads
  shows no start date for the limit, so the link to 15 October fits but is
  not proved.
- Not tested: whether the hashed email the enquiry conversion has sent since
  7 October, which lets Google build a customer list, is what triggered it.

### Conversion tracking works

- Ads recorded 7 "PD* Enquiry Form" conversions from 8 November to
  7 December. The website stored 7 enquiries with a Google click ID on the
  same dates.
- Enhanced conversions coverage for that action was 100% just before the
  method change, so the old method had not been blocking the hashed data.
- Performance Max still bids on five actions. "Submit Contact Form" counts
  any view of the thank-you page and should go; email-link and phone-link
  clicks are still Primary.

### Enquiries that never reached Sales

Six enquiries since October were classed "uncertain" and dropped, five of
them from ad clicks. The cause, the fix and the evidence are in
`decisions.md`. Salesforce holds no click ID: the link is the enquiry id,
which is `WebFormID_c__c` on the lead and `enquiry_id` in
`enquiry_attribution`.

### What enquiries turn into (Salesforce, read 9 December)

For households created since March 2026:

| | From the website form | Entered by hand |
|---|---:|---:|
| Households kept | 47 | 79 |
| Tour or inspection logged | 21 | 42 |
| Settlement | 2 | 6 |

Salesforce keeps no history of stage changes, so there are no dates for each
stage. Leads reached Salesforce a median of ten hours after the enquiry, and
the first logged activity came a median of 46 hours after it.

### Pup Digital's work in the account

- The change history from 10 December 2024 has 180 entries: 171 by people
  (Carrie 151 since 30 July 2025, Alex 16, Dani 4) and 9 by Google. That is
  about 8 a month since August 2025, on about three days a month. Most are
  negative keywords (56) and ad or asset edits (68).
- One campaign was created in two years: the brand search campaign, by
  Carrie on 5 May 2026. The total budget has stayed at $28 a day; the brand
  campaign's $8 came out of Performance Max, which went from $28 to $20.
- Google bills the Henley's own card about $935 a month including GST. Pup's
  fee is not visible from the account.

### Three things in the account that work against each other

1. **The cost target.** The Performance Max target CPA has changed 13 times,
   from $19 in January 2025 to $34.19. Five changes were Google's auto-apply.
   Carrie cut it to $27.35 on 28 July 2026 and auto-apply raised it to $34.19
   on 12 September. Nine auto-apply types are on; "Adjust your CPA targets"
   (on since 14 August 2025, used 4 times) and "Set a target CPA" (29 August
   2025, used once) are the two that move the target.
2. **The village's own name.** Alex added an account-level negative keyword,
   "the henley on broadwater" (broad match), on 16 February 2025. The brand
   campaign of May 2026 advertises on the name and takes about 30% of spend.
   The block was never removed, so an ad shows for "the henley" and "henley on
   broadwater" but not for the full name (ad preview, 9 December). The site
   is the first organic result, and auction insights for 11 September to
   9 December show two other advertisers on the name, each under 10%
   impression share.
3. **Performance Max negatives.** The campaign carries 468 negative keywords.
   Besides competitor names and the brand, the phrase negatives include
   apartment(s), units, for sale, price(s), aged care, assisted living,
   reviews and "immediate move in". "Retirement apartments gold coast" showed
   no Henley ad. Some may have been asked for by Sales: Giselle was asked.

### Account housekeeping

- The Ads account has an Admin who is neither Henley nor Pup: a personal
  Outlook address added in 2021 by a former agency, last active
  18 November 2026.
- The primary payments contact is still a person from that agency.
- Analytics is also linked to Ads account `693-655-6794`, which has had no
  activity this year.
- `alex@pupdigital.com.au` still has Publish on the container.
- The Google tag view shows "Container quality: Urgent" for a
  Content-Security-Policy block of `https://www.google.*` images. A headless
  check from the server found no violation. The likely source is the audience
  pixel sent to other countries' Google domains for overseas visitors, which
  a policy cannot wildcard. Page views and conversions are unaffected, and
  nothing was changed.
- Google's conversion checker requests `/thanks` weekly and gets 404. No Ads
  conversion action refers to that path. Cause unknown; it does no harm.

## Still open

Waiting on other people:

- **Blake and Giselle** were asked three things: whether the ads should
  promote apartments, private aged care or both, and whether the aim is to
  fill vacancies or build the waitlist; what Pup charges and what that
  covers; and who the unknown Admin and the payments contacts are.
- **Pup** will be asked, when the reply goes: when the policy limit began and
  what they recommend; which approach they intend on the village's name;
  the reasoning for the Performance Max negatives; whether to keep the two
  auto-apply types that move the target; removing "Submit Contact Form" and
  demoting the link-click conversions; whether Alex is still with them;
  whether `693-655-6794` is theirs.

When Giselle answers the first question, check the Performance Max negatives
question in the reply to Carrie against it before it is sent.

Ours:

- Read Ads Diagnostics again for "PD* Enquiry Form" and confirm enhanced
  conversions coverage held after the 9 December changes. The first enquiry
  from an ad click under the new settings arrived at 8:02 am that day.
  Review Desk task 34, due back on 14 December, holds the prompt for the
  browser session.
- Build the internal funnel report: a nightly read-only copy of Salesforce in
  Keystone, joined to the click record and to ad cost. Review Desk task 32.
  Sending "kept lead" or "tour" back to Google is a later question; the
  volumes are too small for bidding.
- Proposed and not decided, all in Salesforce: fill Care Type on the
  opportunity from the lead's interest (33 of 47 website opportunities have
  it blank); settle one value for the lead source (the job writes "Website",
  the picklist says "Web"); turn on field history for the opportunity's
  Enquiry Stage.

## How to check things again

- **A Google tag's user-provided data settings**, without signing in: fetch
  `https://www.googletagmanager.com/gtag/js?id=<tag id>` and find the
  `__ogt_1p_data_v2` block (`vtp_isAutoEnabled`, `vtp_autoEmailEnabled` and
  so on). A publish shows there within minutes.
- **Ad cost and clicks** from the Analytics Data API (`advertiserAdCost`,
  `advertiserAdClicks`) are right by `date`. By `yearMonth` they are not:
  add up months in code. `sessionGoogleAdsCampaignName` splits the campaigns.
- **Enquiries from ad clicks**: `enquiry_attribution` in the intake store,
  joined to `enquiries` on the id.
- **Salesforce**, read-only: the connected app in henley-utils
  (`scripts/modules/salesforce_client.py`), GET requests only. Tours are
  Tasks whose subject mentions a tour or inspection; the stage is
  `Sales_Stage__c` on the opportunity; opting out is on the household.
- **Anything inside the Ads account** needs Scott's browser session: the
  server has no Ads access.
