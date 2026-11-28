// Standard capture of a candidate page: screenshots at fixed steps plus a screen recording.
// Usage: node capture.js <url> <outDir> <name>
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');
const [url, outDir, name] = process.argv.slice(2);
fs.mkdirSync(outDir, { recursive: true });

async function shots(kind, ctxOpts) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext(ctxOpts);
  const page = await ctx.newPage();
  const errs = [];
  page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 200)); });
  page.on('pageerror', e => errs.push('PAGEERROR ' + e.message.slice(0, 200)));
  page.on('requestfailed', r => errs.push('FAILED ' + r.url().slice(-80)));
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForFunction(() => { const v = document.querySelector('video'); return v && v.currentTime > 3; }, null, { timeout: 25000 }).catch(() => errs.push('film did not reach 3s'));
  await page.screenshot({ path: path.join(outDir, `${name}-${kind}-01-hero.png`) });
  const info = await page.evaluate(() => ({ vh: innerHeight, vw: innerWidth, docH: document.documentElement.scrollHeight, docW: document.documentElement.scrollWidth, film: (document.querySelector('video') || {}).currentSrc || '', h1: (document.querySelector('h1') || {}).innerText || '', title: document.title }));
  // step through the page one viewport at a time (with a little overlap)
  const step = Math.round(info.vh * 0.9);
  let i = 2;
  for (let y = step; y < info.docH - info.vh * 0.2 && i <= 24; y += step, i++) {
    await page.evaluate(y => window.scrollTo({ top: y, behavior: 'instant' }), y);
    await page.waitForTimeout(650);
    await page.screenshot({ path: path.join(outDir, `${name}-${kind}-${String(i).padStart(2, '0')}.png`) });
  }
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'instant' }));
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(outDir, `${name}-${kind}-full.png`), fullPage: true });
  console.log(name, kind, JSON.stringify(info), 'shots:', i - 1, errs.length ? 'ERRORS ' + JSON.stringify(errs.slice(0, 6)) : 'no errors');
  await browser.close();
}

async function record(kind, ctxOpts, size) {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...ctxOpts, recordVideo: { dir: outDir, size } });
  const page = await ctx.newPage();
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(7000);                       // the opening, untouched
  const docH = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  const secs = Math.min(34, Math.max(14, docH / 420));    // slow, even scroll to the bottom
  await page.evaluate(({ docH, secs }) => new Promise(res => {
    const t0 = performance.now();
    (function tick(now) { const p = Math.min(1, (now - t0) / (secs * 1000)); window.scrollTo(0, docH * p); p < 1 ? requestAnimationFrame(tick) : res(); })(t0);
  }), { docH, secs });
  await page.waitForTimeout(1200);
  const video = page.video();
  await ctx.close();
  const p = await video.path();
  fs.renameSync(p, path.join(outDir, `${name}-${kind}.webm`));
  await browser.close();
}

(async () => {
  await shots('desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  await shots('phone', { ...devices['iPhone 14'] });
  if (process.argv.includes('--record')) {
    await record('desktop', { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 }, { width: 1280, height: 800 });
    const ph = devices['iPhone 14'];
    await record('phone', { ...ph }, { width: ph.viewport.width, height: ph.viewport.height });
  }
})();
