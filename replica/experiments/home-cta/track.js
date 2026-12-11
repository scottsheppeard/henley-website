/* The home page test, "home-cta": does a home page with a call-to-action
   band (variant B) bring more visitors to a way to enquire than today's home
   page (variant A)? A four-week test begun in December 2026. This file exists
   only for it: ending the test removes this file, and its script tag from the
   four pages that load it.

   The server puts each visitor to the home page in A or B and keeps them
   there with the henley_ab_home cookie. This script, served at
   /ab/home-cta.js on /, /contact/, /luxury-retirement-living/ and
   /thank-you/, reports what that visitor then does:

     view       the home page was shown
     cta        the band's button was clicked (B only)
     call       a phone link was clicked
     form_seen  a quarter of the enquiry form came into view
     enquiry    the receiver stored an enquiry
     reached    the first call, form_seen or enquiry, once per visitor: the
                test's measure

   Each event goes to /ab/hit as a beacon, which the proxy's log keeps for the
   report, and to Google Analytics as abhome_<variant>_<event>, a name that
   can be reported without any Analytics setting.

   Nothing is ever sent from a browser that holds the henley_ab_skip cookie,
   which the server sets on every preview (/?ab=a, /?ab=b): staff who look at
   the test are left out of it, on every page, from then on. Nothing is sent
   for a visitor without a variant, for a home page that is not the cookie's
   variant (a stored copy of the other variant, or a request that went
   without the cookie), or from a preview's own address. A page the browser
   prerenders sends nothing until it is shown. It never changes what a click
   does, never throws into the page, and sends nothing personal: a random
   visitor id and the page's path. replica/tests/home-cta-track.test.mjs runs
   it. */
(function () {
  'use strict';

  var EXPERIMENT = 'home-cta';
  // 35 days: the four weeks of the test and a margin. Not HttpOnly, because
  // this script reads and writes them.
  var COOKIE_ATTRIBUTES = '; Path=/; Max-Age=3024000; Secure; SameSite=Lax';
  var ID_CHARACTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
  // The server's ids are 32 characters, this script's 22.
  var ID_PATTERN = /^[A-Za-z0-9_-]{22,32}$/;

  var variant = null;
  var madeId = null;
  var reachedHere = false;

  // Whatever goes wrong in here costs at most an event, never the page.
  function quietly(work) {
    return function () {
      try {
        work.apply(this, arguments);
      } catch (error) {
        // Deliberately ignored.
      }
    };
  }

  function cookie(name) {
    var found = document.cookie.match(new RegExp('(?:^|;\\s*)' + name + '=([^;]*)'));
    return found ? found[1] : null;
  }

  // The server normally sets the id with the variant cookie, because Safari
  // cuts a cookie written by a script to 7 days and the test runs four weeks;
  // a valid stored id is used as it is and never rewritten. Only when none is
  // stored is one made here, the first time there is something to report.
  // The copy in memory holds the page's events together if the cookie is
  // refused.
  function visitorId() {
    var stored = cookie('henley_ab_id');
    if (stored !== null && ID_PATTERN.test(stored)) return stored;
    if (madeId === null) {
      // 64 characters, so each random byte maps to one without bias.
      var bytes = window.crypto.getRandomValues(new Uint8Array(22));
      madeId = '';
      for (var i = 0; i < bytes.length; i++) madeId += ID_CHARACTERS.charAt(bytes[i] % 64);
      document.cookie = 'henley_ab_id=' + madeId + COOKIE_ATTRIBUTES;
    }
    return madeId;
  }

  function send(event) {
    var address = '/ab/hit?t=' + EXPERIMENT + '&v=' + variant + '&e=' + event +
      '&id=' + visitorId() + '&p=' + encodeURIComponent(window.location.pathname);
    try {
      if (typeof navigator.sendBeacon === 'function') {
        navigator.sendBeacon(address);
      } else if (typeof window.fetch === 'function') {
        window.fetch(address, { method: 'POST', keepalive: true, credentials: 'omit' })
          .catch(function () {});
      } else {
        new Image().src = address;
      }
    } catch (error) {
      // A beacon that fails is lost, not retried: it must cost the page nothing.
    }
    try {
      if (typeof window.gtag === 'function') {
        window.gtag('event', 'abhome_' + variant + '_' + event, {
          ab_experiment: EXPERIMENT,
          ab_variant: variant,
        });
      }
    } catch (error) {
      // Analytics is the cross-check; the beacon is the record.
    }
  }

  // A call, the form in view and an enquiry are each a way to enquire. The
  // first of them for this visitor, on any page and in any tab, is also
  // "reached". The cookie is read again here because another tab may have
  // set it since this page loaded.
  function reach(event) {
    send(event);
    if (reachedHere || cookie('henley_ab_reached') === '1') return;
    reachedHere = true;
    document.cookie = 'henley_ab_reached=1' + COOKIE_ATTRIBUTES;
    send('reached');
  }

  // Seen in the capture phase, before the page's own handlers can stop the
  // click; nothing here prevents or stops it.
  function onClick(event) {
    var target = event.target;
    if (!target || typeof target.closest !== 'function') return;
    if (target.closest('[data-ab-cta]')) send('cta');
    if (target.closest('a[href^="tel:"]')) reach('call');
  }

  // At most once per page load: the observer stops at the first quarter, and
  // the load event fires once. The form is on /contact/ and
  // /luxury-retirement-living/ only (tests/test_landing_enquiry.py).
  function watchForm(form) {
    function formSeen() {
      reach('form_seen');
    }
    if (!('IntersectionObserver' in window)) {
      if (document.readyState === 'complete') formSeen();
      else window.addEventListener('load', quietly(formSeen));
      return;
    }
    var observer = new IntersectionObserver(quietly(function (entries) {
      for (var i = 0; i < entries.length; i++) {
        if (entries[i].isIntersecting && entries[i].intersectionRatio >= 0.25) {
          observer.disconnect();
          formSeen();
          return;
        }
      }
    }), { threshold: 0.25 });
    observer.observe(form);
  }

  // The thank-you page's own script runs before this deferred one and pushes
  // enquiry_submitted only when the receiver has just stored an enquiry.
  function enquirySubmitted() {
    var layer = window.dataLayer;
    if (!layer || typeof layer.length !== 'number') return false;
    for (var i = 0; i < layer.length; i++) {
      if (layer[i] && layer[i].event === 'enquiry_submitted') return true;
    }
    return false;
  }

  function begin(home) {
    if (home) send('view');
    document.addEventListener('click', quietly(onClick), true);
    var form = document.querySelector('form[action="/api/enquiry"]');
    if (form) watchForm(form);
    if (enquirySubmitted()) reach('enquiry');
  }

  quietly(function () {
    // First, before anything else: a browser that has opened a preview is
    // never counted, whatever its other cookies say.
    if (cookie('henley_ab_skip') !== null) return;

    variant = cookie('henley_ab_home');
    if (variant !== 'a' && variant !== 'b') return;
    if (new URLSearchParams(window.location.search).has('ab')) return;

    // The server answers / with the cookie's variant, so a home page that is
    // not that variant came some other way: a stale copy, or a request that
    // went without the cookie. Its visitor cannot be counted on either side.
    var marker = document.querySelector('meta[name="henley-ab-home"]');
    var home = marker !== null || window.location.pathname === '/';
    if (home && (marker === null || marker.getAttribute('content') !== variant)) return;

    // A prerendered page (the browser's guess at where the visitor is going)
    // may never be shown: its view, and anything else, waits until it is.
    if (document.prerendering) {
      document.addEventListener('prerenderingchange', quietly(function () {
        begin(home);
      }), { once: true });
    } else {
      begin(home);
    }
  })();
})();
