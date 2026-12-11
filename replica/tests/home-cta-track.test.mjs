// The home page test's tracker, replica/experiments/home-cta/track.js, run in
// a node:vm sandbox whose global object is a stub window, as a browser's is.
// The stubs record instead of sending: every beacon, every gtag call and every
// cookie written, so each test sees exactly what a visitor's browser would
// have reported. What only a browser can show (the real IntersectionObserver,
// the site's Content-Security-Policy, Google's tag turning a gtag call into a
// request) was checked in a real browser when the tracker was written.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8');
const tracker = read('../experiments/home-cta/track.js');
// The thank-you page's own script, which pushes enquiry_submitted. The
// tracker's tag is deferred, so in a browser this always runs first.
const enquiryEvent = read('../site/thank-you/index.html')
  .match(/<script id="enquiry-submitted-event">([\s\S]*?)<\/script>/)[1];

const HOME = 'https://thehenley.com.au/';
const CONTACT = 'https://thehenley.com.au/contact/';
const APARTMENTS = 'https://thehenley.com.au/luxury-retirement-living/';
const THANK_YOU = 'https://thehenley.com.au/thank-you/';

const ATTRIBUTES = '; Path=/; Max-Age=3024000; Secure; SameSite=Lax';
const VISITOR_ID = /^[A-Za-z0-9_-]{22}$/;
const STORED_ENQUIRY = `henley_enquiry=v1.Zk3_x-9QpLm2Ab7c.${'a'.repeat(64)}.${'b'.repeat(64)}`;

// Just enough of an element for the tracker to find what was clicked and
// what to watch. Only simple selectors are understood; any other throws, so a
// changed selector fails here instead of quietly matching nothing.
function element(tag, attributes = {}, parent = null) {
  const node = {
    nodeType: 1,
    tagName: tag.toUpperCase(),
    parentElement: parent,
    getAttribute: (name) => (Object.hasOwn(attributes, name) ? attributes[name] : null),
    matches: (selector) => matches(node, selector),
    closest(selector) {
      for (let at = node; at; at = at.parentElement) if (at.matches(selector)) return at;
      return null;
    },
  };
  return node;
}

function matches(node, selector) {
  const parsed = selector.match(/^([a-z]*)\[([a-z-]+)(?:(\^?=)"([^"]*)")?\]$/);
  if (!parsed) throw new Error(`the stub does not understand the selector ${selector}`);
  const [, tag, name, operator, expected] = parsed;
  const actual = node.getAttribute(name);
  if ((tag && node.tagName !== tag.toUpperCase()) || actual === null) return false;
  if (operator === '=') return actual === expected;
  if (operator === '^=') return actual.startsWith(expected);
  return true;
}

// The parts of the tracked pages the tracker looks at.
const marker = (variant) => element('meta', { name: 'henley-ab-home', content: variant });
const enquiryForm = () => element('form', { method: 'post', id: 'gform_1', action: '/api/enquiry' });
const phoneLink = (href = 'tel:+61755912111') => element('a', { href, class: 'henley-call' });
function band() {
  const button = element('a', { href: '/luxury-retirement-living/', 'data-ab-cta': 'tour' });
  return { button, label: element('span', {}, button) };
}

// One visitor's cookies, shared by the pages they load. A write is applied,
// so the next read sees it, and kept, so a test can see exactly what was
// asked for. Paths are ignored: every cookie here is for the whole site.
function jar(header = '') {
  const values = new Map();
  const set = (pair) => {
    const at = pair.indexOf('=');
    values.set(pair.slice(0, at), pair.slice(at + 1));
  };
  header.split(/;\s*/).filter(Boolean).forEach(set);
  const written = [];
  return {
    written,
    header: () => [...values].map(([name, value]) => `${name}=${value}`).join('; '),
    write(cookie) {
      written.push(cookie);
      const [pair] = cookie.split(';');
      if (/;\s*Max-Age=0(;|$)/i.test(cookie)) values.delete(pair.slice(0, pair.indexOf('=')));
      else set(pair);
    },
  };
}

const ours = (written) => written.filter((cookie) => cookie.startsWith('henley_ab_'));

// Loads `href` with the tracker on it. `elements` are what document.querySelector
// can find; `pageScript` runs first, as the page's own inline script would.
function visit(href, {
  cookies = jar(),
  elements = [],
  dataLayer,
  gtag = 'record',
  observer = true,
  readyState = 'interactive',
  prerendering,
  transport = {},
  pageScript,
} = {}) {
  const url = new URL(href);
  const record = { sent: [], analytics: [], listeners: [], observers: [], loads: [], randoms: 0 };
  const window = {
    location: { href, pathname: url.pathname, search: url.search, hash: url.hash },
    history: { state: null, replaceState() {} },
    navigator: {},
    crypto: {
      getRandomValues(bytes) {
        record.randoms += 1;
        for (let i = 0; i < bytes.length; i++) bytes[i] = Math.floor(Math.random() * 256);
        return bytes;
      },
    },
    URL,
    URLSearchParams,
    addEventListener(type, listener) {
      if (type === 'load') record.loads.push(listener);
    },
  };
  window.window = window;
  window.document = {
    readyState,
    get cookie() { return cookies.header(); },
    set cookie(value) { cookies.write(value); },
    querySelector: (selector) => elements.find((node) => node.matches(selector)) || null,
    addEventListener(type, listener, options) {
      record.listeners.push({
        type, listener, capture: options === true || options?.capture === true, once: options?.once === true,
      });
    },
  };
  // A browser without prerendering has no such property at all.
  if (prerendering !== undefined) window.document.prerendering = prerendering;
  const ways = {
    sendBeacon(address) {
      // A browser refuses sendBeacon called on anything but navigator.
      if (this !== window.navigator) throw new TypeError('Illegal invocation');
      record.sent.push({ via: 'beacon', address });
      return true;
    },
    fetch(address, init) {
      record.sent.push({ via: 'fetch', address, init });
      return Promise.resolve();
    },
    Image: function Image() {
      return { set src(address) { record.sent.push({ via: 'image', address }); } };
    },
    ...transport,
  };
  if (ways.sendBeacon) window.navigator.sendBeacon = ways.sendBeacon;
  if (ways.fetch) window.fetch = ways.fetch;
  if (ways.Image) window.Image = ways.Image;
  if (gtag === 'record') window.gtag = (...call) => record.analytics.push(call);
  else if (gtag !== null) window.gtag = gtag;
  if (dataLayer) window.dataLayer = dataLayer;
  if (observer) {
    window.IntersectionObserver = class {
      constructor(callback, options) {
        Object.assign(this, { callback, options, targets: [] });
        record.observers.push(this);
      }
      observe(target) { this.targets.push(target); }
      unobserve(target) { this.targets = this.targets.filter((at) => at !== target); }
      disconnect() { this.targets = []; }
    };
  }

  vm.createContext(window);
  if (pageScript) vm.runInContext(pageScript, window);
  vm.runInContext(tracker, window);

  return {
    ...record,
    get randoms() { return record.randoms; },
    window,
    events: () => record.sent.map(({ address }) => query(address).e),
    names: () => record.analytics.map(([, name]) => name),
    // Returns what the tracker asked of the click event, which must be nothing.
    click(target) {
      const asked = [];
      const event = {
        type: 'click',
        target,
        preventDefault: () => asked.push('preventDefault'),
        stopPropagation: () => asked.push('stopPropagation'),
        stopImmediatePropagation: () => asked.push('stopImmediatePropagation'),
      };
      for (const { type, listener } of record.listeners) if (type === 'click') listener(event);
      return asked;
    },
    // What a browser does when a prerendered page is shown: prerendering ends,
    // then the document's prerenderingchange listeners run, those added with
    // `once` only the first time.
    activate() {
      window.document.prerendering = false;
      for (const entry of [...record.listeners]) {
        if (entry.type !== 'prerenderingchange') continue;
        if (entry.once) record.listeners.splice(record.listeners.indexOf(entry), 1);
        entry.listener({ type: 'prerenderingchange' });
      }
    },
    // What a browser's observer reports when the watched element's visible
    // share changes. A disconnected observer hears nothing more.
    intersect(ratio) {
      for (const watching of record.observers) {
        if (!watching.targets.length) continue;
        const entries = watching.targets.map((target) => ({
          target, isIntersecting: ratio > 0, intersectionRatio: ratio,
        }));
        watching.callback(entries, watching);
      }
    },
    load: () => record.loads.forEach((listener) => listener({ type: 'load' })),
  };
}

const query = (address) => Object.fromEntries(new URL(address, 'https://thehenley.com.au').searchParams);

// Objects made inside the sandbox have the sandbox's prototypes, which strict
// deep equality rejects even when the data matches; compare the data.
const plain = (value) => JSON.parse(JSON.stringify(value));

// 1
test('the home page sends one view, as a beacon and to Analytics', () => {
  const visitor = jar('henley_ab_home=a');
  const page = visit(HOME, { cookies: visitor, elements: [marker('a')] });
  const id = visitor.header().match(/henley_ab_id=([^;]*)/)[1];
  assert.match(id, VISITOR_ID);
  assert.deepEqual(page.sent, [{ via: 'beacon', address: `/ab/hit?t=home-cta&v=a&e=view&id=${id}&p=%2F` }]);
  assert.deepEqual(plain(page.analytics), [
    ['event', 'abhome_a_view', { ab_experiment: 'home-cta', ab_variant: 'a' }],
  ]);
});

test('variant B is reported as B', () => {
  const page = visit(HOME, { cookies: jar('henley_ab_home=b'), elements: [marker('b')] });
  assert.deepEqual(page.sent.map(({ address }) => query(address).v), ['b']);
  assert.deepEqual(plain(page.analytics), [
    ['event', 'abhome_b_view', { ab_experiment: 'home-cta', ab_variant: 'b' }],
  ]);
});

test('an advert\'s query string changes nothing', () => {
  const page = visit(`${HOME}?gclid=abc&utm_source=google`, {
    cookies: jar('henley_ab_home=a'), elements: [marker('a')],
  });
  assert.deepEqual(page.events(), ['view']);
  assert.equal(query(page.sent[0].address).p, '/');
});

// 2
for (const [label, header] of [
  ['no cookie at all', ''],
  ['a variant the test does not have', 'henley_ab_home=c'],
  ['an empty variant', 'henley_ab_home='],
  ['a cookie whose name only ends like ours', 'old_henley_ab_home=a'],
]) {
  test(`a visitor with ${label} is not in the test, and nothing is sent or written`, () => {
    const visitor = jar(header);
    const { button } = band();
    const call = phoneLink();
    const home = visit(HOME, { cookies: visitor, elements: [marker('a')] });
    home.click(button);
    const apartments = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });
    apartments.click(call);
    apartments.intersect(1);
    const thanks = visit(`${THANK_YOU}?sent=1`, {
      cookies: jar(`${header}; ${STORED_ENQUIRY}`), pageScript: enquiryEvent,
    });
    for (const page of [home, apartments, thanks]) {
      assert.deepEqual(page.sent, []);
      assert.deepEqual(page.analytics, []);
      assert.deepEqual(page.listeners, []);
      assert.deepEqual(page.observers, []);
    }
    assert.deepEqual(visitor.written, []);
  });
}

// 3
for (const [label, header, page] of [
  ['the cookie says B and the page is A', 'henley_ab_home=b', [marker('a')]],
  ['the cookie says A and the page is B', 'henley_ab_home=a', [marker('b')]],
  ['the home page has no marker', 'henley_ab_home=a', []],
]) {
  test(`a home page that is not the cookie's variant sends nothing: ${label}`, () => {
    // The server serves the cookie's variant, so a mismatch means a stored
    // copy of the other variant, or a request that went without the cookie.
    const visitor = jar(header);
    const { button } = band();
    const call = phoneLink();
    const home = visit(HOME, { cookies: visitor, elements: page });
    home.click(button);
    home.click(call);
    assert.deepEqual(home.sent, []);
    assert.deepEqual(home.analytics, []);
    assert.deepEqual(visitor.written, []);
  });
}

// 4
for (const [href, header, elements] of [
  [`${HOME}?ab=b`, 'henley_ab_home=b', [marker('b')]],
  [`${HOME}?ab=a`, 'henley_ab_home=a', [marker('a')]],
  [`${HOME}?utm_source=google&ab=b`, 'henley_ab_home=b', [marker('b')]],
  [`${HOME}?ab=`, 'henley_ab_home=a', [marker('a')]],
  [`${CONTACT}?ab=b`, 'henley_ab_home=a', []],
  [`${APARTMENTS}?ab=a`, 'henley_ab_home=b', []],
]) {
  test(`a preview is never counted: ${href}`, () => {
    const visitor = jar(header);
    const { button } = band();
    const call = phoneLink();
    const form = enquiryForm();
    const page = visit(href, { cookies: visitor, elements: [...elements, form, call] });
    page.click(button);
    page.click(call);
    page.intersect(1);
    page.load();
    assert.deepEqual(page.sent, []);
    assert.deepEqual(page.analytics, []);
    assert.deepEqual(visitor.written, []);
  });
}

// 5
test('the visitor id is made once, the first time there is something to send, and reused', () => {
  const visitor = jar('henley_ab_home=b');
  const call = phoneLink();
  const apartments = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });
  assert.deepEqual(visitor.written, [], 'nothing sent yet, so no id yet');
  apartments.click(call);
  const home = visit(HOME, { cookies: visitor, elements: [marker('b')] });

  const ids = [...apartments.sent, ...home.sent].map(({ address }) => query(address).id);
  assert.deepEqual([...apartments.events(), ...home.events()], ['call', 'reached', 'view']);
  assert.match(ids[0], VISITOR_ID);
  assert.deepEqual(ids, [ids[0], ids[0], ids[0]]);
  assert.deepEqual(visitor.written.filter((cookie) => cookie.startsWith('henley_ab_id=')), [
    `henley_ab_id=${ids[0]}${ATTRIBUTES}`,
  ]);
  assert.equal(apartments.randoms + home.randoms, 1);
});

// The server normally sets the id (nginx's $request_id) with the variant
// cookie, because Safari cuts a cookie written by a script to 7 days. The
// tracker makes its own only when no valid one is stored.
const SERVER_ID = 'a3f9c2e81b7d4e6f9a0c5b2d8e1f7a4c';
const TRACKER_ID = 'Zk3_x-9QpLm2Ab7cQ1w2E3';

for (const [label, stored] of [
  ['32 lowercase hex characters, as the server sets it', SERVER_ID],
  ['22 URL-safe characters, as the tracker makes it', TRACKER_ID],
]) {
  test(`a stored id of ${label} is sent unchanged and never rewritten`, () => {
    assert.match(stored, /^[A-Za-z0-9_-]{22,32}$/);
    const visitor = jar(`henley_ab_home=a; henley_ab_id=${stored}`);
    const call = phoneLink();
    const apartments = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });
    apartments.click(call);
    const home = visit(HOME, { cookies: visitor, elements: [marker('a')] });
    const ids = [...apartments.sent, ...home.sent].map(({ address }) => query(address).id);
    assert.deepEqual(ids, [stored, stored, stored]);
    assert.ok(!visitor.written.some((cookie) => cookie.startsWith('henley_ab_id=')));
    assert.equal(apartments.randoms + home.randoms, 0);
  });
}

for (const [label, stored] of [
  ['far too short', 'short'],
  ['21 characters', TRACKER_ID.slice(0, 21)],
  ['33 characters', `${SERVER_ID}0`],
  ['32 characters, one not URL-safe', `${SERVER_ID.slice(0, 31)}.`],
]) {
  test(`a stored id of ${label} is replaced with one of the tracker's`, () => {
    const visitor = jar(`henley_ab_home=a; henley_ab_id=${stored}`);
    const page = visit(HOME, { cookies: visitor, elements: [marker('a')] });
    const { id } = query(page.sent[0].address);
    assert.match(id, VISITOR_ID);
    assert.deepEqual(ours(visitor.written), [`henley_ab_id=${id}${ATTRIBUTES}`]);
  });
}

// 6
test('a click on a phone link sends call, then reached; a second click sends call only', () => {
  const visitor = jar('henley_ab_home=b');
  const call = phoneLink();
  const number = element('span', {}, call);
  const page = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });

  page.click(call);
  assert.deepEqual(page.events(), ['call', 'reached']);
  assert.deepEqual(page.names(), ['abhome_b_call', 'abhome_b_reached']);
  assert.deepEqual(plain(page.analytics[1][2]), { ab_experiment: 'home-cta', ab_variant: 'b' });
  assert.equal(query(page.sent[0].address).p, '/luxury-retirement-living/');
  assert.ok(visitor.written.includes(`henley_ab_reached=1${ATTRIBUTES}`));

  page.click(number);
  assert.deepEqual(page.events(), ['call', 'reached', 'call']);
  assert.equal(visitor.written.filter((cookie) => cookie.startsWith('henley_ab_reached=')).length, 1);
});

test('the contact page\'s own phone link counts too', () => {
  // The contact page's link was exported from WordPress as "tel:07 5591 2111".
  const call = phoneLink('tel:07 5591 2111');
  const page = visit(CONTACT, { cookies: jar('henley_ab_home=a'), elements: [enquiryForm(), call] });
  page.click(call);
  assert.deepEqual(page.events(), ['call', 'reached']);
  assert.equal(query(page.sent[0].address).p, '/contact/');
});

// 7
test('a click on the call-to-action, or on what is inside it, sends cta and is not a way to enquire', () => {
  const visitor = jar('henley_ab_home=b');
  const { button, label } = band();
  const page = visit(HOME, { cookies: visitor, elements: [marker('b')] });
  page.click(button);
  page.click(label);
  assert.deepEqual(page.events(), ['view', 'cta', 'cta']);
  assert.deepEqual(page.names(), ['abhome_b_view', 'abhome_b_cta', 'abhome_b_cta']);
  assert.ok(!visitor.written.some((cookie) => cookie.startsWith('henley_ab_reached=')));
});

// 8
test('the form a quarter in view sends form_seen once, then reached', () => {
  const visitor = jar('henley_ab_home=a');
  const form = enquiryForm();
  const page = visit(CONTACT, { cookies: visitor, elements: [form, phoneLink('tel:07 5591 2111')] });
  assert.equal(page.observers.length, 1);
  assert.deepEqual([page.observers[0].options.threshold].flat(), [0.25]);
  assert.deepEqual(page.observers[0].targets, [form]);

  page.intersect(0.1);
  assert.deepEqual(page.events(), [], 'a glimpse is not a quarter');
  page.intersect(0.25);
  assert.deepEqual(page.events(), ['form_seen', 'reached']);
  assert.deepEqual(page.names(), ['abhome_a_form_seen', 'abhome_a_reached']);
  page.intersect(0.6);
  page.intersect(0.3);
  assert.deepEqual(page.events(), ['form_seen', 'reached']);
  assert.ok(visitor.written.includes(`henley_ab_reached=1${ATTRIBUTES}`));
});

test('without IntersectionObserver, form_seen is sent once the page has loaded', () => {
  const page = visit(APARTMENTS, {
    cookies: jar('henley_ab_home=b'), elements: [enquiryForm()], observer: false,
  });
  assert.deepEqual(page.events(), []);
  page.load();
  assert.deepEqual(page.events(), ['form_seen', 'reached']);

  // Should the script ever run after the load event, it does not wait for one.
  const late = visit(APARTMENTS, {
    cookies: jar('henley_ab_home=b'), elements: [enquiryForm()], observer: false, readyState: 'complete',
  });
  assert.deepEqual(late.events(), ['form_seen', 'reached']);
});

test('a page without the form watches nothing', () => {
  const page = visit(THANK_YOU, { cookies: jar('henley_ab_home=a') });
  assert.deepEqual(page.observers, []);
  assert.deepEqual(page.loads, []);
});

// 9
test('an enquiry the receiver stored sends enquiry, then reached', () => {
  const visitor = jar(`henley_ab_home=b; ${STORED_ENQUIRY}`);
  const page = visit(`${THANK_YOU}?sent=1`, { cookies: visitor, pageScript: enquiryEvent });
  assert.deepEqual(page.events(), ['enquiry', 'reached']);
  assert.deepEqual(page.names(), ['abhome_b_enquiry', 'abhome_b_reached']);
  assert.equal(query(page.sent[0].address).p, '/thank-you/');
});

test('a thank-you page without a stored enquiry sends nothing and writes nothing', () => {
  // ?sent=1 alone is not an enquiry: the spam trap, a refresh and a shared
  // link all arrive with it, and the page pushes nothing for them.
  const visitor = jar('henley_ab_home=b');
  const plainVisit = visit(`${THANK_YOU}?sent=1`, { cookies: visitor, pageScript: enquiryEvent });
  const othersOnly = visit(THANK_YOU, {
    cookies: visitor,
    dataLayer: [{ 'gtm.start': 1, event: 'gtm.js' }, ['config', 'GT-TXH3QGV'], null],
  });
  for (const page of [plainVisit, othersOnly]) assert.deepEqual(page.sent, []);
  assert.deepEqual(visitor.written, []);
});

// 10
for (const [label, gtag] of [
  ['missing', null],
  ['not a function', {}],
  ['throwing', () => { throw new Error('gtag failed'); }],
]) {
  test(`with gtag ${label}, the beacons still go and nothing throws`, () => {
    const call = phoneLink();
    const page = visit(APARTMENTS, { cookies: jar('henley_ab_home=a'), elements: [enquiryForm(), call], gtag });
    page.click(call);
    assert.deepEqual(page.events(), ['call', 'reached']);
  });
}

// 11
test('a visitor already counted as reached is never counted again', () => {
  const visitor = jar('henley_ab_home=a; henley_ab_id=Zk3_x-9QpLm2Ab7cQ1w2E3; henley_ab_reached=1');
  const call = phoneLink();
  const apartments = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });
  apartments.click(call);
  apartments.intersect(1);
  const thanks = visit(`${THANK_YOU}?sent=1`, {
    cookies: jar(`${visitor.header()}; ${STORED_ENQUIRY}`), pageScript: enquiryEvent,
  });
  assert.deepEqual(apartments.events(), ['call', 'form_seen']);
  assert.deepEqual(thanks.events(), ['enquiry']);
  for (const { address } of [...apartments.sent, ...thanks.sent]) {
    assert.equal(query(address).id, 'Zk3_x-9QpLm2Ab7cQ1w2E3');
  }
  assert.deepEqual(ours(visitor.written), []);
});

test('reached in another tab after this page loaded still counts', () => {
  const visitor = jar('henley_ab_home=a');
  const call = phoneLink();
  const page = visit(APARTMENTS, { cookies: visitor, elements: [enquiryForm(), call] });
  visitor.write(`henley_ab_reached=1${ATTRIBUTES}`);
  page.click(call);
  assert.deepEqual(page.events(), ['call']);
});

// 12
test('clicks anywhere else send nothing', () => {
  const visitor = jar('henley_ab_home=a');
  const section = element('div', { class: 'elementor-widget-container' });
  const targets = [
    section,
    element('a', { href: '/contact/' }, section),
    element('a', { href: 'mailto:info@thehenley.com.au' }),
    element('button', { type: 'submit' }),
    { nodeType: 3, parentElement: section },
    { nodeType: 9, parentElement: null },
    null,
  ];
  const page = visit(CONTACT, { cookies: visitor, elements: [enquiryForm(), phoneLink('tel:07 5591 2111')] });
  for (const target of targets) page.click(target);
  assert.deepEqual(page.sent, []);
  assert.deepEqual(page.analytics, []);
  assert.deepEqual(visitor.written, []);
});

test('it listens for clicks once, on the document, before the page does, and leaves every click alone', () => {
  const { button, label } = band();
  const call = phoneLink();
  const page = visit(HOME, { cookies: jar('henley_ab_home=b'), elements: [marker('b')] });
  assert.deepEqual(page.listeners.map(({ type, capture }) => [type, capture]), [['click', true]]);
  for (const target of [button, label, call, element('div')]) {
    assert.deepEqual(page.click(target), [], 'the click must reach the page untouched');
  }
});

test('without sendBeacon the beacon goes by fetch, and without fetch as an image', () => {
  const home = { cookies: jar('henley_ab_home=a'), elements: [marker('a')] };
  const fetched = visit(HOME, { ...home, transport: { sendBeacon: undefined } });
  assert.deepEqual(fetched.sent.map(({ via }) => via), ['fetch']);
  assert.deepEqual(plain(fetched.sent[0].init), { method: 'POST', keepalive: true, credentials: 'omit' });
  assert.match(fetched.sent[0].address, /^\/ab\/hit\?t=home-cta&v=a&e=view&id=[A-Za-z0-9_-]{22}&p=%2F$/);

  const pictured = visit(HOME, { ...home, transport: { sendBeacon: undefined, fetch: undefined } });
  assert.deepEqual(pictured.sent.map(({ via }) => via), ['image']);
  assert.equal(pictured.sent[0].address, fetched.sent[0].address);
});

test('a beacon that fails is ignored, and Analytics still hears of the event', async () => {
  const home = { cookies: jar('henley_ab_home=a'), elements: [marker('a')] };
  const refused = visit(HOME, { ...home, transport: { sendBeacon: () => false } });
  assert.deepEqual(refused.sent, [], 'a refused beacon is not retried another way');
  assert.deepEqual(refused.names(), ['abhome_a_view']);

  const thrown = visit(HOME, { ...home, transport: { sendBeacon: () => { throw new TypeError('blocked'); } } });
  assert.deepEqual(thrown.names(), ['abhome_a_view']);

  // A rejected fetch must be caught, or the browser reports it as an error.
  const rejected = visit(HOME, {
    ...home, transport: { sendBeacon: undefined, fetch: () => Promise.reject(new TypeError('offline')) },
  });
  assert.deepEqual(rejected.names(), ['abhome_a_view']);
  await new Promise((resolve) => setImmediate(resolve));
});

test('it never throws into the page, even when cookies cannot be read', () => {
  // A browser that refuses cookies to the page can throw on document.cookie.
  const refusing = {
    written: [],
    header() { throw new Error('The operation is insecure.'); },
    write() { throw new Error('The operation is insecure.'); },
  };
  const page = visit(HOME, { cookies: refusing, elements: [marker('a')] });
  assert.deepEqual(page.sent, []);
});

// Not counted: every answer to a preview (/?ab=a, /?ab=b) sets henley_ab_skip,
// so staff who look at the test are left out of it from then on, on every
// page, even when they come back to / without the preview and follow the
// band's button.
test('a browser holding the not-counted cookie sends nothing on any page and writes nothing', () => {
  const header = 'henley_ab_home=b; henley_ab_id=Zk3_x-9QpLm2Ab7cQ1w2E3; henley_ab_skip=1';
  const visitor = jar(header);
  const { button } = band();
  const call = phoneLink();
  const home = visit(HOME, { cookies: visitor, elements: [marker('b')] });
  home.click(button);
  home.click(call);
  const contactCall = phoneLink('tel:07 5591 2111');
  const contact = visit(CONTACT, { cookies: visitor, elements: [enquiryForm(), contactCall] });
  contact.intersect(1);
  contact.load();
  contact.click(contactCall);
  const thanksJar = jar(`${header}; ${STORED_ENQUIRY}`);
  const thanks = visit(`${THANK_YOU}?sent=1`, { cookies: thanksJar, pageScript: enquiryEvent });
  assert.ok(thanks.window.dataLayer.some((entry) => entry && entry.event === 'enquiry_submitted'),
    'the page did push enquiry_submitted, so there was an enquiry to report');
  for (const page of [home, contact, thanks]) {
    assert.deepEqual(page.sent, []);
    assert.deepEqual(page.analytics, []);
    assert.deepEqual(page.listeners, []);
    assert.deepEqual(page.observers, []);
    assert.deepEqual(page.loads, []);
  }
  assert.deepEqual(visitor.written, []);
  assert.deepEqual(ours(thanksJar.written), []);
});

for (const skip of ['henley_ab_skip=0', 'henley_ab_skip=', 'henley_ab_skip=yes']) {
  test(`the not-counted cookie works whatever its value: ${skip}`, () => {
    // No id is stored, so a counted visitor would have one made and written.
    const visitor = jar(`henley_ab_home=a; ${skip}`);
    const page = visit(HOME, { cookies: visitor, elements: [marker('a')] });
    assert.deepEqual(page.sent, []);
    assert.deepEqual(page.listeners, []);
    assert.deepEqual(visitor.written, []);
    assert.equal(page.randoms, 0);
  });
}

// Prerendering: a browser can load a page before the visitor asks for it (the
// address bar's best guess), and may never show it. Nothing is sent until
// the page is shown.
test('a prerendered home page sends its view only once it is shown, and only once', () => {
  const visitor = jar('henley_ab_home=a; henley_ab_id=Zk3_x-9QpLm2Ab7cQ1w2E3');
  const page = visit(HOME, { cookies: visitor, elements: [marker('a')], prerendering: true });
  assert.deepEqual(page.sent, []);
  assert.deepEqual(page.analytics, []);
  assert.deepEqual(page.listeners.map(({ type }) => type), ['prerenderingchange']);

  page.activate();
  assert.deepEqual(page.events(), ['view']);
  assert.deepEqual(page.names(), ['abhome_a_view']);
  page.activate();
  assert.deepEqual(page.events(), ['view']);
  // Shown, it listens for clicks as any page does.
  assert.deepEqual(page.listeners.map(({ type, capture }) => [type, capture]), [['click', true]]);
  page.click(phoneLink());
  assert.deepEqual(page.events(), ['view', 'call', 'reached']);
});

test('a prerendered page watches no form and reports no enquiry until it is shown', () => {
  const contact = visit(CONTACT, { cookies: jar('henley_ab_home=a'), elements: [enquiryForm()], prerendering: true });
  assert.deepEqual(contact.observers, []);
  contact.intersect(1);
  assert.deepEqual(contact.sent, []);
  contact.activate();
  assert.equal(contact.observers.length, 1);
  contact.intersect(1);
  assert.deepEqual(contact.events(), ['form_seen', 'reached']);

  const thanks = visit(`${THANK_YOU}?sent=1`, {
    cookies: jar(`henley_ab_home=b; ${STORED_ENQUIRY}`), pageScript: enquiryEvent, prerendering: true,
  });
  assert.deepEqual(thanks.sent, []);
  thanks.activate();
  assert.deepEqual(thanks.events(), ['enquiry', 'reached']);
});

test('a page that is not prerendering does not wait', () => {
  const page = visit(HOME, { cookies: jar('henley_ab_home=b'), elements: [marker('b')], prerendering: false });
  assert.deepEqual(page.events(), ['view']);
  assert.deepEqual(page.listeners.map(({ type }) => type), ['click']);
});

for (const [label, href, header] of [
  ['not in the test', HOME, ''],
  ['holding the not-counted cookie', HOME, 'henley_ab_home=a; henley_ab_skip=1'],
  ['on a preview', `${HOME}?ab=a`, 'henley_ab_home=a'],
]) {
  test(`a prerendered page for a browser ${label} does not even wait`, () => {
    const visitor = jar(header);
    const page = visit(href, { cookies: visitor, elements: [marker('a')], prerendering: true });
    assert.deepEqual(page.listeners, []);
    page.activate();
    assert.deepEqual(page.sent, []);
    assert.deepEqual(visitor.written, []);
  });
}
