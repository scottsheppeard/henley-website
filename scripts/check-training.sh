#!/usr/bin/env bash
#
# check-training.sh — assert the staff training pages on a running site.
#
# /training/ is public but unlinked: staff are given the address, nothing on
# the site points to it, and search engines are told to keep it out. This
# checks a deployment for exactly that, and for the headers the module needs
# to run (it is one self-contained file of inline script and style, so it
# carries its own Content-Security-Policy rather than the site's).
#
#   scripts/check-training.sh http://localhost:8080
#   scripts/check-training.sh https://dev.thehenley.com.au
#   scripts/check-training.sh https://thehenley.com.au
#
# Exit 0 when every check passes, 1 when any fails. Every failure is printed;
# it does not stop at the first.
set -uo pipefail

BASE="${1:-http://localhost:8080}"
BASE="${BASE%/}"
FAILED=0
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ok()   { printf '  ok    %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; FAILED=1; }

# fetch <name> <path>: body to $TMP/<name>.body, headers to $TMP/<name>.head,
# status to stdout. Redirects are not followed: a redirect is an answer.
fetch() {
  curl -sS -o "$TMP/$1.body" -D "$TMP/$1.head" -w '%{http_code}' \
    --max-time 20 "$BASE$2" 2>"$TMP/$1.err" || echo "000"
}

header() { # header <name> <header-name>: the value, lower-cased name match
  grep -i "^$2:" "$TMP/$1.head" | tail -1 | cut -d: -f2- | tr -d '\r' | sed 's/^ *//'
}

echo "Staff training pages on $BASE"

# ── The fire module answers, as HTML ────────────────────────────────────────
status="$(fetch fire /training/fire/)"
[[ "$status" == "200" ]] && ok "/training/fire/ answers 200" \
  || fail "/training/fire/ answered $status, expected 200"

ctype="$(header fire content-type)"
[[ "$ctype" == text/html* ]] && ok "it is served as HTML" \
  || fail "content type is '${ctype}', expected text/html"

grep -q 'Fire Safety at The Henley' "$TMP/fire.body" 2>/dev/null \
  && ok "it is the fire safety module" \
  || fail "the body is not the fire safety module"

# ── Kept out of search engines ──────────────────────────────────────────────
robots="$(header fire x-robots-tag)"
[[ "$robots" == *noindex* ]] && ok "X-Robots-Tag says noindex" \
  || fail "X-Robots-Tag is '${robots}', expected noindex"

count="$(grep -ci '^x-robots-tag:' "$TMP/fire.head")"
[[ "$count" == "1" ]] && ok "X-Robots-Tag is sent once" \
  || fail "X-Robots-Tag is sent $count times, expected once"

# ── Its own policy: nothing loads from, or reports to, anywhere else ────────
csp="$(header fire content-security-policy)"
[[ "$csp" == *"default-src 'none'"* ]] && ok "the policy starts from default-src 'none'" \
  || fail "Content-Security-Policy does not start from default-src 'none': '${csp}'"
[[ "$csp" == *"connect-src 'none'"* ]] && ok "the page may not call out (connect-src 'none')" \
  || fail "Content-Security-Policy allows connections: '${csp}'"
[[ "$csp" != *googletagmanager* ]] && ok "the site's tracking hosts are not in the policy" \
  || fail "Content-Security-Policy carries the site's tracking hosts"

cache="$(header fire cache-control)"
[[ "$cache" == *no-cache* ]] && ok "a correction reaches staff at once (no-cache)" \
  || fail "Cache-Control is '${cache}', expected no-cache"

[[ "$(header fire x-content-type-options)" == "nosniff" ]] && ok "nosniff is set" \
  || fail "X-Content-Type-Options is not nosniff"

# ── Nothing internal in the public copy ─────────────────────────────────────
# Internal extension numbers stay off the public site (Scott, 9 Dec 2026).
# 000 is the only phone number the module may carry.
if grep -Eqi '(ext(ension)?\.? *[0-9]{3,5}|reception on [0-9]{3,5})' "$TMP/fire.body" 2>/dev/null; then
  fail "the page names an internal extension number"
else
  ok "no internal extension number in the page"
fi

# ── The folder itself gives nothing away ────────────────────────────────────
status="$(fetch dir /training/)"
[[ "$status" == "404" ]] && ok "/training/ answers 404, not a listing" \
  || fail "/training/ answered $status, expected 404"

status="$(fetch noslash /training/fire)"
loc="$(header noslash location)"
[[ "$status" == "301" && "$loc" == "/training/fire/" ]] \
  && ok "/training/fire redirects to /training/fire/" \
  || fail "/training/fire answered $status (Location '${loc}'), expected 301 to /training/fire/"

status="$(fetch missing /training/no-such-module/)"
[[ "$status" == "404" ]] && ok "an unknown module answers 404" \
  || fail "/training/no-such-module/ answered $status, expected 404"

# ── Unlinked: nothing the public or a crawler reads points at it ────────────
for path in / /robots.txt /sitemap-index.xml /sitemap-pages.xml /sitemap-posts.xml; do
  name="link$(echo "$path" | tr -c 'a-z0-9' '_')"
  status="$(fetch "$name" "$path")"
  if [[ "$status" != "200" ]]; then
    fail "$path answered $status while checking it for links"
  elif grep -qi '/training' "$TMP/$name.body"; then
    fail "$path mentions /training"
  else
    ok "$path does not mention /training"
  fi
done

if [[ "$FAILED" == "0" ]]; then
  echo "All training page checks passed."
else
  echo "Training page checks FAILED."
fi
exit "$FAILED"
