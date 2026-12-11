#!/usr/bin/env bash
#
# check-home-cta.sh — assert the home page test's server rules on a running site.
#
# The home page test ("home-cta", four weeks from December 2026) shows half of
# the visitors to / today's home page (A) and half the same page with a
# call-to-action band (B). The server does the split, keeps each visitor on
# their side with the henley_ab_home cookie, and gives each a visitor id,
# henley_ab_id, that the tracker reports with. A preview (/?ab=a, /?ab=b)
# sets henley_ab_skip instead, and the tracker never counts that browser
# again. Traffic is small, so a visitor counted on the wrong side, or twice,
# or a member of staff counted at all, matters. This checks every rule the
# server has to keep (deploy/experiment-home-cta.conf and replica/README.md,
# "The home page test (December 2026)") against a deployment:
#
#   scripts/check-home-cta.sh http://127.0.0.1:8080
#   scripts/check-home-cta.sh https://dev.thehenley.com.au
#   scripts/check-home-cta.sh https://thehenley.com.au
#
# It sends only plain curl requests: about 300 GETs and HEADs of /, and a
# few dozen to other addresses. It never posts an enquiry, and the two requests
# it makes to /ab/hit carry no query string, so the results report, which
# counts only hits that name the test, never sees them.
#
# Exit 0 when every check passes, 1 when any fails. Every failure is printed;
# it does not stop at the first.
set -uo pipefail

BASE="${1:-}"
[[ -n "$BASE" ]] || { echo "usage: scripts/check-home-cta.sh <base-url>" >&2; exit 2; }
BASE="${BASE%/}"
FAILURES=0
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

# The attributes every cookie of the test is set with: 35 days, the four weeks
# and a margin; not HttpOnly, because the tracker reads them.
ATTRIBUTES='Path=/; Max-Age=3024000; Secure; SameSite=Lax'
# What a preview sets, and the only cookie it sets.
SKIP_COOKIE="henley_ab_skip=1; $ATTRIBUTES"
# Both variants share the one address, so a browser must ask every time and a
# shared cache must never hand one visitor's variant to another.
PAGE_CACHE='private, max-age=0, must-revalidate'
# What every other page sends. The pages here must send exactly the same.
SECURITY_HEADERS=(content-security-policy x-content-type-options referrer-policy
                  permissions-policy cross-origin-opener-policy x-robots-tag)
# A visitor id as the tracker makes one (22 URL-safe characters); any stored id
# of 22 to 32 such characters is kept.
KNOWN_ID='Zk3_x-9QpLm2Ab7cQ1w2E3'
GOOGLEBOT='Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)'

pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; FAILURES=$((FAILURES + 1)); }

# fetch <name> <path> [curl options...]: body to $TMP/<name>.body, headers to
# $TMP/<name>.head, status to stdout. Redirects are not followed: a redirect is
# an answer.
fetch() {
  local name="$1" path="$2" code
  shift 2
  rm -f "$TMP/$name.body" "$TMP/$name.head"
  code="$(curl -sS -o "$TMP/$name.body" -D "$TMP/$name.head" -w '%{http_code}' \
    --max-time 20 "$@" "$BASE$path" 2>"$TMP/$name.err")"
  echo "${code:-000}"
}

# header <name> <header>: the last value of that header, or nothing.
header() {
  grep -i "^$2:" "$TMP/$1.head" 2>/dev/null | tail -1 | cut -d: -f2- | tr -d '\r' | sed 's/^ *//'
}

# all_values <name> <header>: every value of that header, joined with " | ".
all_values() {
  grep -i "^$2:" "$TMP/$1.head" 2>/dev/null | cut -d: -f2- | tr -d '\r' | sed 's/^ *//' \
    | paste -sd'|' | sed 's/|/ | /g'
}

# cookies <name>: each Set-Cookie value the response sent, one per line.
cookies() {
  grep -i '^set-cookie:' "$TMP/$1.head" 2>/dev/null | cut -d: -f2- | tr -d '\r' | sed 's/^ *//'
}

# set_cookie <name> <cookie>: the value the response set that cookie to, when
# it set it once and with exactly the test's attributes; "bad" when it set it
# any other way; nothing when it did not set it.
set_cookie() {
  local lines value
  lines="$(cookies "$1" | grep "^$2=")"
  [[ -n "$lines" ]] || return 0
  value="${lines%%;*}"
  value="${value#*=}"
  if [[ "$lines" == "$2=$value; $ATTRIBUTES" ]]; then echo "$value"; else echo "bad"; fi
}

# marker <name>: which variant the body says it is: a, b, or nothing.
marker() {
  grep -o '<meta name="henley-ab-home" content="[ab]">' "$TMP/$1.body" 2>/dev/null \
    | head -1 | sed 's/.*content="\(.\)".*/\1/'
}

# names_cookie <name>: whether any Vary header the response sent names Cookie.
names_cookie() {
  grep -i '^vary:' "$TMP/$1.head" 2>/dev/null | cut -d: -f2- | tr ',' '\n' | tr -d ' \r' \
    | grep -qix cookie
}

# security_differences <name>: the security headers whose value, or number of
# copies, differs from what /contact/ sent. Nothing when all agree.
security_differences() {
  local h out=""
  for h in "${SECURITY_HEADERS[@]}"; do
    if [[ "$(grep -ic "^$h:" "$TMP/$1.head" 2>/dev/null)|$(header "$1" "$h")" \
       != "$(grep -ic "^$h:" "$TMP/contact.head" 2>/dev/null)|$(header contact "$h")" ]]; then
      out="$out $h"
    fi
  done
  echo "${out# }"
}

is_hex32() { [[ "$1" =~ ^[0-9a-f]{32}$ ]]; }

# answered <status>: whether the server answered at all. fetch gives 000 when
# curl got no answer, and a check that only asks for "not 200", or for no
# cookie, must not pass on a request that never arrived.
answered() { [[ "$1" =~ ^[1-5][0-9][0-9]$ ]]; }

echo "Home page test (home-cta) on $BASE"

# ── Every other page, which the home page's headers are measured against ────
echo
for path in /contact/ /luxury-retirement-living/; do
  name="$(echo "$path" | tr -dc 'a-z')"
  status="$(fetch "$name" "$path")"
  cache="$(header "$name" cache-control)"
  [[ "$status" == "200" && "$cache" == "public, max-age=0, must-revalidate" ]] \
    && pass "$path still answers 200 with Cache-Control: $cache" \
    || fail "$path answered $status with Cache-Control '$cache', expected 200 and 'public, max-age=0, must-revalidate'"
  [[ "$status" == "200" && -z "$(cookies "$name")" ]] && pass "$path sets no cookie" \
    || fail "$path answered $status and set '$(cookies "$name" | tr '\n' ' ')', expected 200 and no cookie"
done
[[ -n "$(header contact content-security-policy)" ]] \
  && pass "/contact/ sends a Content-Security-Policy to compare with" \
  || fail "/contact/ sends no Content-Security-Policy, so the comparisons below prove nothing"

status="$(fetch index /index.html -H "Cookie: henley_ab_home=b; henley_ab_id=$KNOWN_ID")"
[[ "$status" == "200" && "$(marker index)" == "a" \
   && "$(header index cache-control)" == "public, max-age=0, must-revalidate" && -z "$(cookies index)" ]] \
  && pass "/index.html is still A, as before: 200, public, max-age=0, no cookie, even to a B visitor" \
  || fail "/index.html answered $status, marker '$(marker index)', Cache-Control '$(header index cache-control)', cookies '$(cookies index | tr '\n' ' ')'"

# ── The split: visitors without cookies ─────────────────────────────────────
#
# 200 requests put about 100 on each side; 35% to 65% is about four standard
# deviations either way, so a fair split fails here about once in 70,000 runs,
# while one side only, or a split as uneven as 80/20, practically always fails.
echo
not_ok=0; wrong_variant=0; wrong_id=0; extra=0; b_count=0
: > "$TMP/ids"
for _ in $(seq 1 200); do
  status="$(fetch split /)"
  served="$(marker split)"
  variant="$(set_cookie split henley_ab_home)"
  id="$(set_cookie split henley_ab_id)"
  [[ "$status" == "200" && -n "$served" ]] || not_ok=$((not_ok + 1))
  [[ -n "$served" && "$variant" == "$served" ]] || wrong_variant=$((wrong_variant + 1))
  is_hex32 "$id" && echo "$id" >> "$TMP/ids" || wrong_id=$((wrong_id + 1))
  [[ "$(cookies split | wc -l)" == "2" ]] || extra=$((extra + 1))
  [[ "$served" == "b" ]] && b_count=$((b_count + 1))
done
((not_ok == 0)) && pass "200 requests without cookies: every one answered 200 with A or B" \
  || fail "200 requests without cookies: $not_ok did not answer 200 with A or B"
((wrong_variant == 0)) && pass "each set henley_ab_home, with exactly '$ATTRIBUTES', to the variant in its body" \
  || fail "$wrong_variant of 200 did not set henley_ab_home exactly, to the variant in the body"
((wrong_id == 0)) && pass "each set henley_ab_id to 32 lowercase hex characters, with exactly the same attributes" \
  || fail "$wrong_id of 200 did not set henley_ab_id to 32 lowercase hex characters with exactly '$ATTRIBUTES'"
((extra == 0)) && pass "each set those two cookies and no other" \
  || fail "$extra of 200 did not send exactly two Set-Cookie headers"
distinct="$(sort -u "$TMP/ids" | wc -l)"
((distinct == 200)) && pass "the 200 visitor ids are all different" \
  || fail "only $distinct different, well-formed visitor ids came back from 200 requests"
((b_count >= 70 && b_count <= 130)) && pass "B was served $b_count times in 200 ($((b_count / 2))%), within 35% to 65%" \
  || fail "B was served $b_count times in 200 ($((b_count / 2))%), outside 35% to 65%"

# ── Stickiness: a visitor stays on their side ───────────────────────────────
echo
for v in a b; do
  wrong=0; set_any=0
  for _ in $(seq 1 10); do
    status="$(fetch stick / -H "Cookie: henley_ab_home=$v; henley_ab_id=$KNOWN_ID")"
    [[ "$status" == "200" && "$(marker stick)" == "$v" ]] || wrong=$((wrong + 1))
    [[ "$status" == "200" && -z "$(cookies stick)" ]] || set_any=$((set_any + 1))
  done
  ((wrong == 0)) && pass "cookie $v and a visitor id: all 10 requests answered $v" \
    || fail "cookie $v and a visitor id: $wrong of 10 requests did not answer $v"
  ((set_any == 0)) && pass "cookie $v and a visitor id: none of the 10 sent Set-Cookie" \
    || fail "cookie $v and a visitor id: $set_any of 10 sent Set-Cookie or did not answer 200"
done

# ── The visitor id ──────────────────────────────────────────────────────────
#
# The server sets it, because Safari cuts a cookie a script writes to 7 days
# and the test runs four weeks. It is set on any answer to / that is not a
# preview and whose request carried no valid id, and never replaced.
echo
for v in a b; do
  status="$(fetch noid / -H "Cookie: henley_ab_home=$v")"
  id="$(set_cookie noid henley_ab_id)"
  [[ "$status" == "200" && "$(marker noid)" == "$v" ]] \
    && pass "cookie $v without a visitor id: answered $v" \
    || fail "cookie $v without a visitor id: answered $status, variant '$(marker noid)'"
  is_hex32 "$id" && [[ -z "$(set_cookie noid henley_ab_home)" ]] \
    && pass "cookie $v without a visitor id: set henley_ab_id ($id) and not the variant cookie" \
    || fail "cookie $v without a visitor id: Set-Cookie was '$(cookies noid | tr '\n' ' ')', expected henley_ab_id only"
done

for kept in "$KNOWN_ID" 0123456789abcdef0123456789abcdef; do
  status="$(fetch keep / -H "Cookie: henley_ab_id=$kept")"
  served="$(marker keep)"
  [[ "$status" == "200" && -n "$served" && "$(set_cookie keep henley_ab_home)" == "$served" ]] \
    && pass "a valid id ($kept) without a variant: given $served, and the cookie says so" \
    || fail "a valid id ($kept) without a variant: answered $status, variant '$served', Set-Cookie '$(cookies keep | tr '\n' ' ')'"
  [[ "$status" == "200" && -z "$(set_cookie keep henley_ab_id)" ]] \
    && pass "a valid id ($kept) without a variant: the id is kept, not set again" \
    || fail "a valid id ($kept) without a variant: answered $status, Set-Cookie '$(cookies keep | tr '\n' ' ')', expected 200 and no henley_ab_id"
done

for invalid in short-id 'Zk3_x-9QpLm2Ab7cQ1w2E3.' 0123456789abcdef0123456789abcdef0; do
  fetch badid / -H "Cookie: henley_ab_home=b; henley_ab_id=$invalid" >/dev/null
  id="$(set_cookie badid henley_ab_id)"
  is_hex32 "$id" && [[ "$(marker badid)" == "b" && -z "$(set_cookie badid henley_ab_home)" ]] \
    && pass "an id that is not 22 to 32 URL-safe characters ($invalid) is replaced; the variant is kept" \
    || fail "an invalid id ($invalid) with cookie b: variant '$(marker badid)', Set-Cookie '$(cookies badid | tr '\n' ' ')'"
done

# ── A cookie that is not a or b is no cookie ────────────────────────────────
echo
# "A" too: nginx compares map strings without regard to case, and the tracker
# counts only a lower-case a or b.
for nonsense in c A ab ''; do
  status="$(fetch nonsense / -H "Cookie: henley_ab_home=$nonsense; henley_ab_id=$KNOWN_ID")"
  served="$(marker nonsense)"
  variant="$(set_cookie nonsense henley_ab_home)"
  [[ "$status" == "200" && -n "$served" && "$variant" == "$served" && -z "$(set_cookie nonsense henley_ab_id)" ]] \
    && pass "henley_ab_home='$nonsense' is treated as no cookie: given $served, cookie set to $served, id kept" \
    || fail "henley_ab_home='$nonsense': answered $status, variant '$served', Set-Cookie '$(cookies nonsense | tr '\n' ' ')'"
done

# ── The preview, and query strings that are not one ─────────────────────────
#
# A preview sets henley_ab_skip and nothing else: neither the variant nor the
# id. The tracker then never counts that browser again, on any page.
echo
# preview <path> <cookie header or empty> <expected variant> <what it is>
preview() {
  local args=()
  [[ -n "$2" ]] && args=(-H "Cookie: $2")
  status="$(fetch preview "$1" "${args[@]}")"
  [[ "$status" == "200" && "$(marker preview)" == "$3" && "$(cookies preview)" == "$SKIP_COOKIE" ]] \
    && pass "$1 $4: answered $3 and set only henley_ab_skip=1, with exactly the test's attributes" \
    || fail "$1 $4: answered $status, variant '$(marker preview)', Set-Cookie '$(cookies preview | tr '\n' ' ')', expected $3 and '$SKIP_COOKIE' alone"
}
preview '/?ab=a' "henley_ab_home=b; henley_ab_id=$KNOWN_ID" a "with cookie b"
preview '/?ab=b' "henley_ab_home=a; henley_ab_id=$KNOWN_ID" b "with cookie a"
preview '/?ab=b' '' b "with no cookies at all"
preview '/?ab=a' '' a "with no cookies at all"
preview '/?ab=a' 'henley_ab_home=b' a "with cookie b and no visitor id"
preview '/?utm_source=check&ab=b' "henley_ab_home=a; henley_ab_id=$KNOWN_ID" b "with cookie a"
preview '/?ab=b' 'henley_ab_skip=1' b "from a browser already not counted"
# not_preview <path> <cookie header> <expected variant> <what it is>: these
# change nothing.
not_preview() {
  status="$(fetch notpreview "$1" -H "Cookie: $2")"
  [[ "$status" == "200" && "$(marker notpreview)" == "$3" && -z "$(cookies notpreview)" ]] \
    && pass "$1 $4: answered $3 and set no cookie" \
    || fail "$1 $4: answered $status, variant '$(marker notpreview)', Set-Cookie '$(cookies notpreview | tr '\n' ' ')', expected $3 and none"
}
not_preview '/?gclid=check' "henley_ab_home=b; henley_ab_id=$KNOWN_ID" b "(not a preview) with cookie b"
not_preview '/?ab=c' "henley_ab_home=b; henley_ab_id=$KNOWN_ID" b "(not a preview) with cookie b"
not_preview '/?AB=a' "henley_ab_home=b; henley_ab_id=$KNOWN_ID" b "(not a preview: the tracker's ab is lower case) with cookie b"

status="$(fetch gclid '/?gclid=check')"
served="$(marker gclid)"
[[ "$status" == "200" && -n "$served" && "$(set_cookie gclid henley_ab_home)" == "$served" ]] \
  && is_hex32 "$(set_cookie gclid henley_ab_id)" \
  && pass "/?gclid=check with no cookies is split like any visitor: given $served, both cookies set" \
  || fail "/?gclid=check with no cookies: answered $status, variant '$served', Set-Cookie '$(cookies gclid | tr '\n' ' ')'"

# The server does not read henley_ab_skip: only the tracker does. A browser
# holding it is answered exactly as one without it.
status="$(fetch skipnew / -H 'Cookie: henley_ab_skip=1')"
served="$(marker skipnew)"
[[ "$status" == "200" && -n "$served" && "$(set_cookie skipnew henley_ab_home)" == "$served" \
   && "$(cookies skipnew | wc -l)" == "2" ]] && is_hex32 "$(set_cookie skipnew henley_ab_id)" \
  && pass "/ with henley_ab_skip alone is split like any new visitor: given $served, the two cookies set and no other" \
  || fail "/ with henley_ab_skip alone: answered $status, variant '$served', Set-Cookie '$(cookies skipnew | tr '\n' ' ')'"
for v in a b; do
  status="$(fetch skipkept / -H "Cookie: henley_ab_skip=1; henley_ab_home=$v; henley_ab_id=$KNOWN_ID")"
  [[ "$status" == "200" && "$(marker skipkept)" == "$v" && -z "$(cookies skipkept)" ]] \
    && pass "/ with henley_ab_skip, cookie $v and an id: answered $v and set no cookie, as without henley_ab_skip" \
    || fail "/ with henley_ab_skip, cookie $v and an id: answered $status, variant '$(marker skipkept)', Set-Cookie '$(cookies skipkept | tr '\n' ' ')'"
done

# ── Each variant's own answer, its validator, and its headers ───────────────
echo
fetch page_a / -H "Cookie: henley_ab_home=a; henley_ab_id=$KNOWN_ID" >/dev/null
fetch page_b / -H "Cookie: henley_ab_home=b; henley_ab_id=$KNOWN_ID" >/dev/null
fetch page_new / >/dev/null
fetch page_preview '/?ab=b' >/dev/null
ETAG_A="$(header page_a etag)"; ETAG_B="$(header page_b etag)"
MODIFIED_A="$(header page_a last-modified)"; MODIFIED_B="$(header page_b last-modified)"

for name in page_a page_b page_new page_preview; do
  case "$name" in
    page_a) what="A (cookie a)" ;; page_b) what="B (cookie b)" ;;
    page_new) what="a new visitor ($(marker page_new))" ;; page_preview) what="the preview of B" ;;
  esac
  ctype="$(header "$name" content-type)"
  [[ "$(head -1 "$TMP/$name.head" | tr -d '\r')" == HTTP*" 200"* && "$ctype" == text/html* ]] \
    && pass "$what: 200 text/html" || fail "$what: '$(head -1 "$TMP/$name.head" | tr -d '\r')', '$ctype'"
  differs="$(security_differences "$name")"
  [[ -z "$differs" && -n "$(header "$name" content-security-policy)" ]] \
    && pass "$what: the same security headers as /contact/, Content-Security-Policy included" \
    || fail "$what: these security headers differ from /contact/'s, or there are none: '$differs'"
  [[ "$(grep -ic '^cache-control:' "$TMP/$name.head")" == "1" && "$(header "$name" cache-control)" == "$PAGE_CACHE" ]] \
    && pass "$what: Cache-Control: $PAGE_CACHE" \
    || fail "$what: Cache-Control is '$(all_values "$name" cache-control)', expected one, '$PAGE_CACHE'"
  names_cookie "$name" && pass "$what: Vary names Cookie" \
    || fail "$what: Vary is '$(all_values "$name" vary)', which does not name Cookie"
done

[[ -n "$ETAG_A" && -n "$ETAG_B" && "$ETAG_A" != "$ETAG_B" ]] \
  && pass "A and B have different ETags ($ETAG_A, $ETAG_B)" \
  || fail "A's ETag '$ETAG_A' and B's '$ETAG_B' must both exist and differ"
[[ -n "$MODIFIED_A" && -n "$MODIFIED_B" && "$MODIFIED_A" != "$MODIFIED_B" ]] \
  && pass "A and B have different Last-Modified ($MODIFIED_A; $MODIFIED_B)" \
  || fail "A's Last-Modified '$MODIFIED_A' and B's '$MODIFIED_B' must both exist and differ"

# ── HEAD / ─────────────────────────────────────────────────────────────────
echo
for v in a b; do
  [[ "$v" == "a" ]] && etag="$ETAG_A" || etag="$ETAG_B"
  status="$(fetch head / -I -H "Cookie: henley_ab_home=$v; henley_ab_id=$KNOWN_ID")"
  [[ "$status" == "200" && "$(header head content-type)" == text/html* && "$(header head etag)" == "$etag" \
     && -z "$(cookies head)" && "$(header head cache-control)" == "$PAGE_CACHE" ]] && names_cookie head \
    && pass "HEAD / with cookie $v and an id: 200, $v's ETag, the page's headers, no Set-Cookie" \
    || fail "HEAD / with cookie $v: $status, ETag '$(header head etag)', Cache-Control '$(header head cache-control)', Vary '$(all_values head vary)', Set-Cookie '$(cookies head | tr '\n' ' ')'"
done
status="$(fetch head / -I)"
variant="$(set_cookie head henley_ab_home)"
case "$variant" in a) etag="$ETAG_A" ;; b) etag="$ETAG_B" ;; *) etag="(none)" ;; esac
[[ "$status" == "200" && "$(header head etag)" == "$etag" ]] && is_hex32 "$(set_cookie head henley_ab_id)" \
  && pass "HEAD / without cookies: 200, sets henley_ab_home=$variant and an id, with $variant's ETag" \
  || fail "HEAD / without cookies: $status, ETag '$(header head etag)', Set-Cookie '$(cookies head | tr '\n' ' ')'"

# ── Conditional requests ────────────────────────────────────────────────────
#
# Both variants live at one address and must revalidate, so a browser asks
# with the ETag of whatever copy it holds, and a client that keeps only the
# date asks with that. A copy of the other variant must never be confirmed
# with a 304: that would go on showing it.
echo
# conditional <cookie variant> <If-None-Match or empty> <If-Modified-Since or empty> <expected status> <what>
conditional() {
  local args=(-H "Cookie: henley_ab_home=$1; henley_ab_id=$KNOWN_ID")
  [[ -n "$2" ]] && args+=(-H "If-None-Match: $2")
  [[ -n "$3" ]] && args+=(-H "If-Modified-Since: $3")
  status="$(fetch cond / "${args[@]}")"
  if [[ "$4" == "304" ]]; then
    [[ "$status" == "304" ]] && pass "cookie $1, $5: 304" || fail "cookie $1, $5: answered $status, expected 304"
  else
    [[ "$status" == "200" && "$(marker cond)" == "$1" ]] && pass "cookie $1, $5: 200 with $1's page" \
      || fail "cookie $1, $5: answered $status with variant '$(marker cond)', expected 200 with $1"
  fi
}
conditional b "$ETAG_A" "" 200 "If-None-Match with A's ETag"
conditional b "$ETAG_B" "" 304 "If-None-Match with B's own ETag"
conditional a "$ETAG_B" "" 200 "If-None-Match with B's ETag"
conditional a "$ETAG_A" "" 304 "If-None-Match with A's own ETag"
# As a browser asks: both validators of the copy it holds.
conditional b "$ETAG_A" "$MODIFIED_A" 200 "A's ETag and Last-Modified, as a browser holding A sends them"
conditional b "$ETAG_B" "$MODIFIED_B" 304 "B's own ETag and Last-Modified"
# The date alone: the image gives B a time of its own, one second after A's.
conditional b "" "$MODIFIED_A" 200 "only If-Modified-Since, with A's Last-Modified"
conditional a "" "$MODIFIED_B" 200 "only If-Modified-Since, with B's Last-Modified"
conditional b "" "$MODIFIED_B" 304 "only If-Modified-Since, with B's own Last-Modified"

# ── Googlebot is a visitor like any other ───────────────────────────────────
echo
seen=""; wrong=0
for _ in $(seq 1 40); do
  status="$(fetch bot / -A "$GOOGLEBOT")"
  served="$(marker bot)"
  [[ "$status" == "200" && -n "$served" && "$(set_cookie bot henley_ab_home)" == "$served" ]] || wrong=$((wrong + 1))
  [[ "$seen" == *"$served"* ]] || seen="$seen$served"
done
((wrong == 0)) && [[ ${#seen} == 2 ]] \
  && pass "40 requests as Googlebot without cookies: split between A and B, each setting its cookie" \
  || fail "40 requests as Googlebot: variants seen '$seen', $wrong without a matching cookie"
status="$(fetch bot / -A "$GOOGLEBOT" -H "Cookie: henley_ab_home=b; henley_ab_id=$KNOWN_ID")"
[[ "$status" == "200" && "$(marker bot)" == "b" && -z "$(cookies bot)" ]] \
  && pass "Googlebot with cookie b: answered b, no Set-Cookie" \
  || fail "Googlebot with cookie b: answered $status, variant '$(marker bot)', Set-Cookie '$(cookies bot | tr '\n' ' ')'"

# ── The tracker and the beacon ──────────────────────────────────────────────
echo
status="$(fetch tracker /ab/home-cta.js)"
ctype="$(header tracker content-type)"
[[ "$status" == "200" && "$ctype" =~ ^(application|text)/javascript ]] \
  && pass "/ab/home-cta.js: 200, $ctype" || fail "/ab/home-cta.js answered $status, '$ctype'"
[[ "$(header tracker cache-control)" == "no-cache" ]] && pass "/ab/home-cta.js: Cache-Control: no-cache" \
  || fail "/ab/home-cta.js: Cache-Control is '$(header tracker cache-control)', expected no-cache"
differs="$(security_differences tracker)"
[[ -z "$differs" && -n "$(header tracker content-security-policy)" ]] \
  && pass "/ab/home-cta.js: the same security headers as /contact/" \
  || fail "/ab/home-cta.js: these security headers differ from /contact/'s, or there are none: '$differs'"
grep -q "henley_ab_home" "$TMP/tracker.body" && grep -q "/ab/hit" "$TMP/tracker.body" \
  && pass "/ab/home-cta.js is the tracker" || fail "/ab/home-cta.js is not the tracker"

for method in GET POST; do
  if [[ "$method" == "POST" ]]; then
    status="$(fetch beacon /ab/hit -X POST --data-binary '')"
  else
    status="$(fetch beacon /ab/hit)"
  fi
  differs="$(security_differences beacon)"
  [[ "$status" == "204" && "$(header beacon cache-control)" == "no-store" && -z "$differs" \
     && ! -s "$TMP/beacon.body" && -z "$(cookies beacon)" ]] \
    && pass "$method /ab/hit: 204, Cache-Control: no-store, the security headers, no body, no cookie" \
    || fail "$method /ab/hit: $status, Cache-Control '$(header beacon cache-control)', differing: '$differs', Set-Cookie '$(cookies beacon | tr '\n' ' ')'"
done

# ── B's file is reachable only through / ───────────────────────────────────
echo
for path in /b.html /experiments/home-cta/b.html /home-cta/b.html /ab/b.html /ab/home-cta/b.html \
            /ab/home-cta.html /ab/home-cta /html/../experiments/home-cta/b.html \
            /../experiments/home-cta/b.html /%2e%2e/experiments/home-cta/b.html \
            /experiments/home-cta/track.js; do
  status="$(fetch direct "$path" --path-as-is)"
  if answered "$status" && [[ "$status" != "200" ]] && ! grep -q 'data-ab-cta' "$TMP/direct.body" 2>/dev/null \
     && [[ -z "$(marker direct)" ]]; then
    pass "$path does not serve the test's files ($status)"
  else
    fail "$path answered $status with variant '$(marker direct)'"
  fi
done
status="$(fetch direct /ab/)"
[[ "$status" == "404" ]] && pass "/ab/ is not a page: 404, as before" \
  || fail "/ab/ answered $status, expected 404"
status="$(fetch direct '/index.html?ab=b')"
[[ "$status" == "200" && "$(marker direct)" == "a" && -z "$(cookies direct)" ]] \
  && pass "/index.html?ab=b is A: the preview is only at /" \
  || fail "/index.html?ab=b answered $status with variant '$(marker direct)'"

echo
if ((FAILURES)); then
  echo "$FAILURES check(s) failed"
  exit 1
fi
echo "home page test: the server keeps every rule"
