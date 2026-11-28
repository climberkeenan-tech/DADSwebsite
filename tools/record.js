// Screen-record a page: hold on the opening, then scroll slowly to the bottom.
const { chromium, devices } = require('playwright');
const fs = require('fs'); const path = require('path');
const [url, outDir, name, kind] = process.argv.slice(2);
(async () => {
  const ph = devices['iPhone 14'];
  const opts = kind === 'phone' ? { ...ph } : { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1 };
  const size = kind === 'phone' ? { width: ph.viewport.width, height: ph.viewport.height } : { width: 1280, height: 800 };
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...opts, recordVideo: { dir: outDir, size } });
  const page = await ctx.newPage();
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(9000);
  const docH = await page.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  const secs = Math.min(40, Math.max(16, docH / 380));
  await page.evaluate(({ docH, secs }) => new Promise(res => {
    const t0 = performance.now();
    (function tick(now) { const p = Math.min(1, (now - t0) / (secs * 1000)); window.scrollTo({ top: docH * p, behavior: 'instant' }); p < 1 ? requestAnimationFrame(tick) : res(); })(t0);
  }), { docH, secs });
  await page.waitForTimeout(1500);
  const v = page.video();
  await ctx.close();
  fs.renameSync(await v.path(), path.join(outDir, `${name}-${kind}.webm`));
  await browser.close();
  console.log(name, kind, 'recorded', secs.toFixed(0) + 's scroll');
})();
