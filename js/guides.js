/* The Top 10 pages. Everything here is extra: without it every word, map and fact is still on the page.
   Level switch, lines that draw themselves, map and list that point at each other, the dot on the trail, sharing. */
(function () {
  'use strict';
  var doc = document;
  var root = doc.documentElement;
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)');
  function all(sel, from) { return [].slice.call((from || doc).querySelectorAll(sel)); }
  function on(el, type, fn, opts) { if (el) el.addEventListener(type, fn, opts || false); }

  /* ---------- Easy / Medium / Hard ---------- */
  var bar = doc.querySelector('.switch');
  var levels = all('.level');
  function levelOf(id) {
    var el = id && doc.getElementById(id);
    return el ? el.closest('.level') : null;
  }
  function show(level, moved) {
    if (!level) return;
    levels.forEach(function (l, i) {
      var here = l === level;
      l.hidden = !here;
      l.classList.toggle('is-new', here && !!moved);
      var tab = bar.querySelector('[data-level="' + l.id + '"]');
      tab.setAttribute('aria-selected', here ? 'true' : 'false');
      tab.tabIndex = here ? 0 : -1;
      if (here) bar.style.setProperty('--at', i);
    });
    if (moved) window.dispatchEvent(new Event('scroll'));
  }
  if (bar && levels.length) {
    var box = bar.querySelector('.switch__box');
    box.setAttribute('role', 'tablist');
    box.setAttribute('aria-label', 'Choose how hard');
    bar.removeAttribute('aria-label');
    bar.setAttribute('role', 'presentation');
    all('.switch__tab').forEach(function (tab, i, tabs) {
      tab.setAttribute('role', 'tab');
      tab.id = 'tab-' + tab.dataset.level;
      tab.setAttribute('aria-controls', tab.dataset.level);
      var panel = doc.getElementById(tab.dataset.level);
      panel.setAttribute('role', 'tabpanel');
      panel.setAttribute('aria-labelledby', tab.id);
      on(tab, 'click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        show(panel, false);
        // Deep in a list, the new level starts at its top
        if (panel.getBoundingClientRect().top < 0) panel.scrollIntoView({ behavior: 'auto', block: 'start' });
        show(panel, true);
        try { history.replaceState(null, '', '#' + panel.id); } catch (err) { /* some previews do not allow it */ }
      });
      on(tab, 'keydown', function (e) {
        var step = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
        if (!step) return;
        e.preventDefault();
        var next = tabs[(i + step + tabs.length) % tabs.length];
        next.click();
        next.focus();
      });
    });
    var goTo = function () {
      var id = decodeURIComponent(location.hash.slice(1));
      var level = levelOf(id);
      if (!level) return false;
      show(level, false);
      if (id !== level.id) doc.getElementById(id).scrollIntoView();
      return true;
    };
    if (!goTo()) show(levels[0], false);
    on(window, 'hashchange', goTo);
    // The switch shrinks a little once it sticks to the header
    var stick = function () { bar.classList.toggle('is-stuck', bar.getBoundingClientRect().top < parseFloat(getComputedStyle(bar).top) + 2); };
    on(window, 'scroll', stick, { passive: true });
    stick();
  }

  /* ---------- Things that start when they come into view ---------- */
  var movers = all('.board, .tile, .trail');
  function start(el) {
    el.classList.add('is-in');
    if (el.classList.contains('board')) setTimeout(function () { el.classList.add('is-done'); }, 1500);
  }
  if ('IntersectionObserver' in window && !calm.matches) {
    var seen = new IntersectionObserver(function (list) {
      list.forEach(function (x) { if (x.isIntersecting) { start(x.target); seen.unobserve(x.target); } });
    }, { rootMargin: '0px 0px -12% 0px', threshold: .15 });
    movers.forEach(function (el) { seen.observe(el); });
  } else {
    movers.forEach(start);
  }

  /* ---------- The 10 on the cover counts up once ----------
     Only the drawing counts (data-n, see guides.css). The text stays "10" all the time, for search engines and screen readers. */
  var ten = doc.querySelector('[data-count]');
  if (ten && !calm.matches && !location.hash) {
    var n = 1;
    (function tick() {
      if (n === 10) return ten.removeAttribute('data-n');
      ten.dataset.n = n;
      n += 1;
      setTimeout(tick, 45 + n * 9);
    }());
  }

  /* ---------- Map and list point at each other ---------- */
  all('.board').forEach(function (board) {
    function mark(id, yes) {
      all('[data-for="' + id + '"]', board).forEach(function (el) { el.classList.toggle('is-on', yes); });
    }
    all('[data-for]', board).forEach(function (el) {
      on(el, 'pointerenter', function (e) { if (e.pointerType !== 'touch') mark(el.dataset.for, true); });
      on(el, 'pointerleave', function () { mark(el.dataset.for, false); });
      on(el, 'focus', function () { mark(el.dataset.for, true); });
      on(el, 'blur', function () { mark(el.dataset.for, false); });
    });
  });

  /* ---------- The number dock ---------- */
  var docks = all('.dock').map(function (d) {
    var links = all('a', d);
    return { el: d, links: links, places: links.map(function (a) { return doc.getElementById(a.dataset.for); }) };
  });
  var waiting = false;
  function follow() {
    waiting = false;
    var line = window.innerHeight * .4;
    docks.forEach(function (d) {
      var live = !(d.el.closest('.level') || {}).hidden;
      d.el.classList.toggle('is-live', live);
      if (!live) return;
      var first = d.places[0].getBoundingClientRect(), last = d.places[9].getBoundingClientRect();
      d.el.classList.toggle('is-up', first.top < line && last.bottom > line);
      var now = -1;
      d.places.forEach(function (p, i) { if (p.getBoundingClientRect().top < line) now = i; });
      d.links.forEach(function (a, i) { if (i === now) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    });
  }
  if (docks.length) {
    on(window, 'scroll', function () { if (!waiting) { waiting = true; requestAnimationFrame(follow); } }, { passive: true });
    on(window, 'resize', follow);
    follow();
  }

  /* ---------- A finger or the mouse on the climb moves a dot along the trail ---------- */
  var data = doc.getElementById('trails');
  var trails = data ? JSON.parse(data.textContent) : {};
  all('.trail').forEach(function (t) {
    var d = trails[t.dataset.trail];
    var climb = t.querySelector('.trail__climb'), dot = t.querySelector('.trail__dot'), say = t.querySelector('.trail__say');
    if (!d) return;
    function move(e) {
      var r = climb.getBoundingClientRect();
      var f = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
      var at = f * (d.xy.length - 1), i = Math.floor(at), k = at - i, a = d.xy[i], b = d.xy[Math.min(i + 1, d.xy.length - 1)];
      dot.hidden = say.hidden = false;
      dot.style.left = (a[0] + (b[0] - a[0]) * k) / 12.8 + '%';
      dot.style.top = (a[1] + (b[1] - a[1]) * k) / 9.6 + '%';
      say.textContent = (f * d.end).toFixed(1) + ' mi, ' + Math.round(d.ft[Math.round(at)]).toLocaleString('en-US') + ' ft';
      say.style.setProperty('--at', Math.max(14, Math.min(86, f * 100)) + '%');
    }
    function stop() { dot.hidden = say.hidden = true; }
    on(climb, 'pointermove', move);
    on(climb, 'pointerdown', move);
    on(climb, 'pointerleave', stop);
    on(climb, 'pointercancel', stop);
  });

  /* ---------- The rest of the facts, on phones ---------- */
  if (root.classList.contains('tj')) all('.facts__more').forEach(function (b) {
    b.hidden = false;
    on(b, 'click', function () {
      var first = b.parentNode.querySelector('.more');
      b.parentNode.classList.add('is-open');
      if (first) { first.tabIndex = -1; first.focus({ preventScroll: true }); }      // the button goes, so the place on the page moves to the first new fact
      b.hidden = true;
    });
  });

  /* ---------- Send to the group ---------- */
  all('[data-share]').forEach(function (b) {
    var label = b.querySelector('span'), words = label.textContent;
    b.hidden = false;
    on(b, 'click', function () {
      var url = location.href.split('#')[0] + '#' + b.dataset.share;
      function done(text) {
        label.textContent = text;
        setTimeout(function () { label.textContent = words; }, 2200);
      }
      if (navigator.share) {
        navigator.share({ title: b.dataset.title, text: b.dataset.title + ', from our Top 10 list:', url: url }).catch(function () { /* closed without sending */ });
      } else if (navigator.clipboard) {
        navigator.clipboard.writeText(url).then(function () { done('Link copied'); }, function () { done('Copy did not work'); });
      } else {
        done(url);
      }
    });
  });

  /* ---------- The row with the other lists: arrow buttons for a mouse ---------- */
  var row = doc.querySelector('[data-rail-row]'), arrows = doc.querySelector('.tt-arrows');
  if (row && arrows) {
    var ends = function () {
      var last = row.scrollWidth - row.clientWidth - 8;
      all('[data-rail]', arrows).forEach(function (b) { b.disabled = b.dataset.rail < 0 ? row.scrollLeft < 8 : row.scrollLeft > last; });
    };
    all('[data-rail]', arrows).forEach(function (b) {
      on(b, 'click', function () { row.scrollBy({ left: b.dataset.rail * row.clientWidth * .75, behavior: calm.matches ? 'auto' : 'smooth' }); });
    });
    on(row, 'scroll', ends, { passive: true });
    on(window, 'resize', ends);
    arrows.hidden = false;
    ends();
  }

  root.classList.add('tj-ready');
}());
