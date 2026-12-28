// The picture that shows when somebody shares a link to a Top 10 page: 1200 x 630, one for each list and one for the page with all of them.
// It looks like the cover of the page. Run it again after a cover photo or a list name changes.
//
// Usage: node tools/guides/share_images.js [slug ...]      writes assets/img/guides/share-<slug|index>.jpg
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const REPO = path.resolve(__dirname, '../..'), at = (...p) => path.join(REPO, ...p);
const X = JSON.parse(fs.readFileSync(at('content/guides/index.json'), 'utf8')), P = JSON.parse(fs.readFileSync(at('content/guides/photos.json'), 'utf8')).photos;
const data = (file, type) => `data:${type};base64,${fs.readFileSync(file).toString('base64')}`;
const font = f => data(at('fonts', f), 'font/woff2'), safe = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/'/g, '\u2019');
const only = process.argv.slice(2);
const jobs = [{ slug: 'index', name: 'lists', where: X.where, photo: X.photo }, ...X.lists.map(l => ({ slug: l.slug, name: l.name, where: l.where, photo: l.photo }))].filter(j => !only.length || only.includes(j.slug));
const page = j => {
  const p = P[j.photo], file = at('assets/img/guides', `photo-${j.photo}-${p.sizes.filter(s => s <= 1600).pop()}.webp`);
  return `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:S;src:url(${font('libre-caslon-display-latin-400-normal.woff2')})}
@font-face{font-family:F;src:url(${font('figtree-latin-wght-normal.woff2')});font-weight:300 900}
*{margin:0;box-sizing:border-box}
body{position:relative;width:1200px;height:630px;overflow:hidden;background:#081120;color:#F6F1E7;font-family:F}
img{position:absolute;inset:0 0 0 auto;width:920px;height:100%;object-fit:cover;object-position:${p.focus}}
i{position:absolute;inset:0;background:linear-gradient(0deg,rgba(8,17,32,.6),rgba(8,17,32,0) 45%),linear-gradient(90deg,#081120 24%,rgba(8,17,32,.88) 38%,rgba(8,17,32,.45) 60%,rgba(8,17,32,.05) 85%)}
div{position:absolute;left:64px;top:52px;bottom:54px;display:flex;flex-direction:column;justify-content:space-between}
.t{color:#DDC28A;font-size:30px;font-weight:700;letter-spacing:.42em;margin-left:6px}
.n{margin:0 0 0 -14px;font:400 372px/.78 S;letter-spacing:-.035em;background:linear-gradient(178deg,#FBEFCF 8%,#E3C98F 38%,#C8A45C 62%,#9C7A35 96%);background-clip:text;-webkit-background-clip:text;color:transparent}
h1{position:absolute;left:470px;bottom:150px;width:660px;font:400 84px/1.02 S;text-wrap:balance;text-shadow:0 2px 30px rgba(8,17,32,.85),0 0 8px rgba(8,17,32,.5)}
h1 small{display:block;margin-top:20px;color:#EBD6A4;font:600 30px/1.3 F}
.h{font:400 30px/1 S;letter-spacing:.01em}
</style><img src="${data(file, 'image/webp')}"><i></i><div><p class="t">TOP</p><p class="n">10</p><p class="h">Swannanoa Sanctuary at Hope Views</p></div><h1>${safe(j.name)}<small>${safe(j.where)}</small></h1>`;
};
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  for (const j of jobs) {
    await p.setContent(page(j), { waitUntil: 'load' }); await p.evaluate(() => document.fonts.ready);
    const out = at('assets/img/guides', `share-${j.slug}.jpg`);
    await p.screenshot({ path: out, type: 'jpeg', quality: 84 });
    console.log(path.relative(REPO, out), Math.round(fs.statSync(out).size / 1024), 'KB');
  }
  await b.close();
})();
