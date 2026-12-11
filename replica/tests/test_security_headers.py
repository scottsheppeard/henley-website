"""The live site's Content-Security-Policy, against the hosts Google's tags use.

A host missing from the policy fails silently in the visitor's browser: the
page looks right and a measurement request never leaves. Google publishes the
hosts its Analytics and Ads tags report to
(https://developers.google.com/tag-platform/security/guides/csp), and its tag
diagnostics flagged this site on 8 December 2026 for blocking images to
`https://www.google.*`, the per-country addresses a policy cannot wildcard.

These tests pin the directives in the file. What a running site sends, and
whether a browser is content with it, is replica/console-check.mjs.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HEADERS = ROOT / "deploy" / "security-headers.replica.conf"


def _policy() -> dict[str, set[str]]:
    """The one Content-Security-Policy the file sends, as directive -> sources."""
    found = re.findall(
        r'^add_header\s+Content-Security-Policy\s+"([^"]+)"\s+always;',
        HEADERS.read_text(encoding="utf-8"),
        flags=re.M,
    )
    assert len(found) == 1, "expected exactly one Content-Security-Policy header"
    policy = {}
    for directive in found[0].split(";"):
        name, *sources = directive.split()
        policy[name] = set(sources)
    return policy


def test_images_may_come_from_any_https_host():
    # Google's audience pixel goes to www.google.<country> for wherever the
    # visitor is, and there are about 190 of those. Naming them all would make
    # the header several kilobytes; an image cannot run code, so any HTTPS
    # image is allowed instead. Scripts stay limited to named hosts below.
    assert _policy()["img-src"] == {"'self'", "data:", "https:"}


def test_scripts_may_load_from_the_hosts_google_names_and_no_wider():
    scripts = _policy()["script-src"]
    for host in (
        "https://www.googletagmanager.com",
        "https://www.googleadservices.com",
        "https://www.google.com",
    ):
        assert host in scripts, host
    assert not scripts & {"https:", "http:", "*", "'unsafe-eval'"}


def test_connections_cover_the_analytics_and_ads_hosts_google_names():
    connections = _policy()["connect-src"]
    for host in (
        "https://www.googletagmanager.com",
        "https://*.google-analytics.com",
        "https://*.analytics.google.com",
        "https://analytics.google.com",
        "https://*.g.doubleclick.net",
        "https://pagead2.googlesyndication.com",
        "https://www.googleadservices.com",
        "https://ad.doubleclick.net",
        "https://www.google.com",
        "https://www.google.com.au",
    ):
        assert host in connections, host
    assert not connections & {"https:", "http:", "*"}


def test_the_rest_of_the_policy_is_as_strict_as_it_was():
    policy = _policy()
    assert policy["default-src"] == {"'self'"}
    assert policy["base-uri"] == {"'self'"}
    assert policy["object-src"] == {"'none'"}
    assert policy["frame-ancestors"] == {"'none'"}
    assert policy["form-action"] == {"'self'"}
    assert policy["frame-src"] == {
        "https://www.googletagmanager.com",
        "https://td.doubleclick.net",
    }
