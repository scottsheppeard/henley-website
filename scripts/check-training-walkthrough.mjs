#!/usr/bin/env node
/**
 * check-training-walkthrough.mjs — take the fire module from start to record
 * in a real browser, the way a staff member does.
 *
 * check-training.sh proves the headers. This proves the page still works under
 * them: the module is inline script, inline style and inline handlers, and a
 * Content-Security-Policy that is one directive too tight fails silently, as a
 * button that does nothing. Any policy violation, script error or failed
 * request fails the run.
 *
 *   scripts/with-node.sh node scripts/check-training-walkthrough.mjs http://localhost:8080
 *   scripts/with-node.sh node scripts/check-training-walkthrough.mjs https://thehenley.com.au
 */
import { chromium } from 'playwright';

const base = (process.argv[2] ?? 'http://localhost:8080').replace(/\/$/, '');
const url = `${base}/training/fire/`;
const failures = [];
const check = (ok, what) => {
  console.log(`  ${ok ? 'ok   ' : 'FAIL '} ${what}`);
  if (!ok) failures.push(what);
};

async function walk(browser, width) {
  console.log(`At ${width}px`);
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  await context.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (event) => {
      console.error(`CSP ${event.violatedDirective} blocked ${event.blockedURI}`);
    });
  });
  const page = await context.newPage();
  const problems = [];
  page.on('console', (m) => { if (m.type() === 'error') problems.push(`console: ${m.text()}`); });
  page.on('pageerror', (e) => problems.push(`script error: ${e.message}`));
  page.on('requestfailed', (r) => {
    // A headless browser has no mail program, so it abandons the mailto:
    // navigation. That is the test machine, not the page; the address the
    // page asked for is checked below.
    if (r.url().startsWith('mailto:')) return;
    problems.push(`request failed: ${r.url()} ${r.failure()?.errorText ?? ''}`);
  });
  const fontResponses = [];
  page.on('response', (r) => { if (r.url().includes('fonts.g')) fontResponses.push(r.status()); });

  // Where the page asks the browser to go when the record is emailed.
  const cdp = await context.newCDPSession(page);
  await cdp.send('Page.enable');
  const requested = [];
  cdp.on('Page.frameRequestedNavigation', (e) => requested.push(e.url));

  const response = await page.goto(url, { waitUntil: 'networkidle' });
  check(response?.status() === 200, 'the module loads');

  const next = page.locator('#nextbtn');
  const active = () => page.locator('.slide.active').getAttribute('id');

  // Start: a name is required before anything else.
  check(await next.isDisabled(), 'Next is locked until a name is entered');
  await page.fill('#uname', 'Walkthrough Check');
  await page.fill('#udept', 'Technology');
  check(await next.isEnabled(), 'entering a name unlocks Next');
  await next.click();
  check((await active()) === 's-building', 'Next moves to "Your building"');
  await next.click();

  // Alarm tones: both must be played.
  check((await active()) === 's-alarm' && (await next.isDisabled()), 'the alarm slide waits for both tones');
  for (const tone of await page.locator('#s-alarm button').all()) await tone.click();
  check(await next.isEnabled(), 'playing both tones unlocks Next');
  await next.click();

  // Who is in charge: both shifts.
  await page.click('#tg-day');
  check((await page.locator('#wardencard').innerText()).includes('Maintenance Officer'), 'the day shift card fills in');
  await page.click('#tg-night');
  check((await page.locator('#wardencard').innerText()).includes('RN on duty'), 'the after-hours card fills in');
  await next.click();

  // RACE: four tiles.
  check((await active()) === 's-race', 'Next moves to RACE');
  for (const tile of await page.locator('#s-race .tile').all()) await tile.click();
  const race = await page.locator('#s-race').innerText();
  check(/Contact Reception: say where the fire is/.test(race), 'the Alarm step tells staff to contact Reception');
  check(!/\b\d{4}\b/.test(race), 'and gives no internal extension number');
  const photo = await page.locator('#s-race img.photo').evaluate((img) => ({ w: img.naturalWidth, h: img.naturalHeight }));
  check(photo.w > photo.h && photo.w > 0, `the call point photo is shown (${photo.w}x${photo.h})`);
  check(await next.isEnabled(), 'opening all four tiles unlocks Next');
  await next.click(); // fight or leave
  await next.click(); // evacuation rules
  await next.click(); // prevention
  await next.click(); // quiz
  check((await active()) === 's-quiz', 'Next reaches the quiz');

  // Quiz: answer every question correctly. The answers are in the page.
  const total = await page.evaluate(() => QUIZ.length);
  for (let i = 0; i < total; i += 1) {
    const answer = await page.evaluate(() => QUIZ[qi].a);
    await page.click(`#qopts .opt[data-i="${answer}"]`);
    await page.click('#qnext');
  }
  check((await active()) === 's-done', 'finishing the quiz shows the training record');
  check((await page.locator('#c-name').innerText()) === 'Walkthrough Check', 'the record carries the name entered');
  check((await page.locator('#c-score').innerText()).startsWith(`${total} / ${total}`), `the record shows ${total} of ${total}`);

  // The record is a mailto: link to Reception. Nothing is sent by the page.
  await page.click('text=Email my record to Reception');
  await page.waitForTimeout(500);
  const mail = requested.find((u) => u.startsWith('mailto:')) ?? '';
  check(mail.startsWith('mailto:reception@thehenley.com.au?subject='), 'the email button opens a message to Reception');
  check(decodeURIComponent(mail).includes('Team member: Walkthrough Check'), 'with the record in its body');

  check(fontResponses.length > 0 && fontResponses.every((s) => s === 200), 'the typeface loads from Google Fonts');
  check(problems.length === 0, `no policy violation, script error or failed request${problems.length ? `: ${problems.join(' | ')}` : ''}`);
  await context.close();
}

const browser = await chromium.launch();
try {
  console.log(`Fire module walkthrough on ${url}`);
  await walk(browser, 390);
  await walk(browser, 1280);
} finally {
  await browser.close();
}
if (failures.length) {
  console.log(`Walkthrough FAILED (${failures.length}).`);
  process.exit(1);
}
console.log('Walkthrough passed.');
