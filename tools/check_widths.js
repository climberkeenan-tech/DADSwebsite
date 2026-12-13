// Opens every page of the sitemap in a real browser at eight screen widths, from a small phone to a desktop,
// and fails if a page scrolls sideways, if something sticks out past the edge of the screen,
// or if a link to a section of the same page points at a section that is not there.
// tools/check_site.py reads the raw HTML and cannot see layout. This is the layout half of the check.
//
// Usage: node tools/check_widths.js <address of a served copy>
//   node tools/serve.js 8860 &                      (serves the repo)
//   node tools/check_widths.js http://127.0.0.1:8860/
const { chromium } = require('playwright');

const base = (process.argv[2] || '').replace(/\/?$/, '/');
if (!/^https?:\/\//.test(base)) {
  console.error('Usage: node tools/check_widths.js <address of a served copy, for example http://127.0.0.1:8860/>');
  process.exit(2);
}
const WIDTHS = [320, 360, 390, 414, 768, 1024, 1280, 1440];

(async () => {
  const sitemap = await (await fetch(base + 'sitemap.xml')).text();
  const pages = [...sitemap.matchAll(/<loc>https?:\/\/[^/]+\/([^<]*)<\/loc>/g)].map(m => m[1]);
  if (!pages.length) { console.error('No pages found in ' + base + 'sitemap.xml'); process.exit(2); }

  const browser = await chromium.launch();
  let failed = 0;
  for (const width of WIDTHS) {
    const ctx = await browser.newContext({ viewport: { width, height: 800 }, deviceScaleFactor: 1 });
    const page = await ctx.newPage();
    const bad = [];
    for (const rel of pages) {
      await page.goto(base + rel, { waitUntil: 'load' });
      await page.waitForTimeout(250);
      const r = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const over = [];
        for (const e of document.querySelectorAll('body *')) {
          const b = e.getBoundingClientRect();
          if (!b.width || (b.right <= vw + 1 && b.left >= -1)) continue;
          const cs = getComputedStyle(e);
          if (cs.position === 'fixed' || cs.visibility === 'hidden') continue;
          // something inside a strip that scrolls or clips on purpose is not a fault
          let p = e.parentElement, clipped = false;
          while (p && p !== document.body) {
            if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(p).overflowX)) { clipped = true; break; }
            p = p.parentElement;
          }
          if (!clipped) over.push(e.tagName.toLowerCase() + (e.className ? '.' + String(e.className).split(' ')[0] : ''));
        }
        return { docW: document.documentElement.scrollWidth, vw, over: [...new Set(over)].slice(0, 4) };
      });
      if (r.docW > r.vw || r.over.length) bad.push(`/${rel} is ${r.docW}px wide on a ${r.vw}px screen` + (r.over.length ? ` (${r.over.join(', ')})` : ''));
    }
    if (bad.length) { failed += bad.length; console.log(`FAIL  ${width}px: ` + bad.join(' | ')); }
    else console.log(`ok    ${width}px: no sideways scroll on ${pages.length} pages`);
    await ctx.close();
  }

  const ctx = await browser.newContext({ viewport: { width: 390, height: 800 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  for (const rel of pages) {
    await page.goto(base + rel, { waitUntil: 'load' });
    const r = await page.evaluate(() => {
      const out = { total: 0, missing: [] };
      for (const a of document.querySelectorAll('a[href]')) {
        const u = new URL(a.getAttribute('href'), location.href);
        if (u.origin !== location.origin || u.pathname !== location.pathname || !u.hash) continue;
        out.total++;
        if (!document.getElementById(decodeURIComponent(u.hash.slice(1)))) out.missing.push(u.hash);
      }
      return out;
    });
    if (r.missing.length) { failed += r.missing.length; console.log(`FAIL  /${rel}: links to sections that are not on the page: ${[...new Set(r.missing)].join(', ')}`); }
    else console.log(`ok    /${rel}: ${r.total} links to sections of the same page, all present`);
  }
  await browser.close();
  console.log(failed ? `${failed} layout problems.` : 'All layout checks passed.');
  process.exit(failed ? 1 : 0);
})().catch(e => { console.error(e); process.exit(2); });
