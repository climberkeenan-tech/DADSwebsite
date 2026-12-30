/* Click-to-edit layer for the PRIVATE PREVIEW of the site. It is never part of the live site.

   tools/build_preview.py adds this file to every preview page. The reader switches on "Edit text", clicks any
   sentence and types. Each change is saved in the preview's own database (collection "edits", one document for
   each piece of text). tools/apply_edits.py later folds those changes into the real sources.

   How a piece of text is recognised: by a short code made from its page section, its tag and its ORIGINAL words.
   So a change survives a new version of the preview as long as the original sentence is still there.

   What is stored is plain text plus the order of the links and spans that were already in the sentence. Stored
   text is only ever written back as text, never as markup. */
(function () {
  'use strict';

  var doc = document;
  var root = doc.documentElement;
  var PAGE = root.getAttribute('data-ed-page') || 'index.html';
  var PAGE_ID = PAGE.replace(/\/index\.html$/, '').replace(/\//g, '~').replace(/\.html$/, '') || 'index';

  // Text the page writes itself, text for screen readers only, and counts the build works out
  var IGNORE = '.visually-hidden, .skip-link, [data-film-label], [data-menu-label], dialog, .gcard__count, ' +
    '.guide-card__count, [data-ed-ignore], button, select, svg, script, style, noscript, template';
  // Words that belong to other people: they stay exactly as they were written
  var LOCKED = '.review, [data-ed-lock]';
  // Pieces inside a sentence that are kept as they are
  var FIXED = 'svg, .visually-hidden, time, .place__num, [data-ed-fixed]';

  /* ------------------------------------------------------------------ small helpers */
  function hash(s) { // cyrb53: short, stable, good enough to tell sentences apart
    var a = 0xdeadbeef, b = 0x41c6ce57;
    for (var i = 0; i < s.length; i++) {
      var c = s.charCodeAt(i);
      a = Math.imul(a ^ c, 2654435761);
      b = Math.imul(b ^ c, 1597334677);
    }
    a = Math.imul(a ^ (a >>> 16), 2246822507) ^ Math.imul(b ^ (b >>> 13), 3266489909);
    b = Math.imul(b ^ (b >>> 16), 2246822507) ^ Math.imul(a ^ (a >>> 13), 3266489909);
    return (4294967296 * (2097151 & b) + (a >>> 0)).toString(36);
  }
  function squash(s) { return String(s).replace(/\u200b/g, '').replace(/[\s\u00a0]+/g, ' '); }
  function store(op, key, value) { // a convenience copy in this browser: may be missing, never required
    try {
      if (op === 'get') return window.localStorage.getItem(key);
      if (op === 'set') window.localStorage.setItem(key, value);
      if (op === 'del') window.localStorage.removeItem(key);
    } catch (e) { /* private window or blocked storage */ }
    return null;
  }
  function remember(on) {
    try {
      if (on === undefined) return window.sessionStorage.getItem('ed-on') === '1';
      if (on) window.sessionStorage.setItem('ed-on', '1');
      else window.sessionStorage.removeItem('ed-on');
    } catch (e) { /* the switch then starts off on each page */ }
    return false;
  }

  /* ------------------------------------------------------------------ reading and writing one piece of text */
  // DOM -> [{t: 'words'}, {a: 2, c: [...]}, {a: 3}]. a = the n-th element the sentence had to begin with.
  function read(node) {
    var out = [];
    function text(s) {
      if (!s) return;
      var last = out[out.length - 1];
      if (last && last.t !== undefined) last.t += s;
      else out.push({ t: s });
    }
    [].forEach.call(node.childNodes, function (n) {
      if (n.nodeType === 3) { text(n.nodeValue); return; }
      if (n.nodeType !== 1) return;
      var id = n.getAttribute('data-ed-a');
      if (id === null) { // something the browser added while typing: keep only its words
        if (n.tagName === 'BR') text(' ');
        else read(n).forEach(function (p) { if (p.t !== undefined) text(p.t); else out.push(p); });
        return;
      }
      if (n.tagName === 'BR' || n.matches(FIXED)) out.push({ a: +id });
      else out.push({ a: +id, c: read(n) });
    });
    return out;
  }
  // What comes back from the database is checked piece by piece before anything uses it
  function clean(parts, depth) {
    return (Array.isArray(parts) ? parts : []).filter(function (p) { return p && typeof p === 'object'; }).map(function (p) {
      if (typeof p.t === 'string') return { t: p.t.slice(0, 20000) };
      if (typeof p.a !== 'number' || p.a < 0 || p.a % 1) return null;
      return Array.isArray(p.c) && (depth || 0) < 6 ? { a: p.a, c: clean(p.c, (depth || 0) + 1) } : { a: p.a };
    }).filter(Boolean);
  }
  // One space between words, none at the two ends, no empty pieces
  function tidy(parts) {
    var flat = [];
    (function walk(list) {
      list.forEach(function (p) {
        if (p.t !== undefined) { p.t = squash(p.t); flat.push(p); }
        else if (p.c) walk(p.c);
        else flat.push(p);
      });
    })(parts);
    var texts = flat.filter(function (p) { return p.t !== undefined; });
    for (var i = 1; i < flat.length; i++) {
      if (flat[i].t !== undefined && flat[i - 1].t !== undefined && / $/.test(flat[i - 1].t)) flat[i].t = flat[i].t.replace(/^ /, '');
    }
    if (texts.length) {
      if (flat[0] === texts[0]) texts[0].t = texts[0].t.replace(/^ /, '');
      var end = texts[texts.length - 1];
      if (flat[flat.length - 1] === end) end.t = end.t.replace(/ $/, '');
    }
    return (function prune(list) {
      return list.filter(function (p) {
        if (p.t !== undefined) return p.t !== '';
        if (p.c) { p.c = prune(p.c); return p.c.length > 0; }
        return true;
      });
    })(parts);
  }
  function build(block, parts, depth) {
    var frag = doc.createDocumentFragment();
    (Array.isArray(parts) ? parts : []).forEach(function (p) {
      if (!p || typeof p !== 'object') return;
      if (typeof p.t === 'string') { frag.appendChild(doc.createTextNode(p.t)); return; }
      var src = block.atoms[p.a];
      if (!src) return;
      if (Array.isArray(p.c) && (depth || 0) < 6) {
        var n = src.cloneNode(false);
        n.appendChild(build(block, p.c, (depth || 0) + 1));
        frag.appendChild(n);
      } else {
        frag.appendChild(src.cloneNode(true));
      }
    });
    return frag;
  }
  // The words a reader sees
  function words(block, parts) {
    var s = '';
    (function walk(list) {
      list.forEach(function (p) {
        if (p.t !== undefined) { s += p.t; return; }
        if (p.c) { walk(p.c); return; }
        var src = block.atoms[p.a];
        if (src && src.tagName === 'BR') s += ' ';
        else if (src && !src.matches('svg, .visually-hidden')) s += src.textContent;
      });
    })(parts);
    return squash(s).trim();
  }

  /* ------------------------------------------------------------------ finding every piece of text on the page */
  var blocks = {};     // key -> block
  var order = [];
  var seen = {};
  function sectionOf(el) {
    var s = el.parentElement && el.parentElement.closest('[id]');
    return s ? s.id : '';
  }
  function headingOf(el) {
    var s = el.closest('article, section, header, footer, nav, main') || doc.body;
    var h = s.querySelector('h1, h2, h3');
    return h && h !== el ? squash(h.textContent).trim().slice(0, 80) : (s.id || s.tagName.toLowerCase());
  }
  function addKey(raw) {
    var k = hash(raw);
    seen[k] = (seen[k] || 0) + 1;
    return seen[k] > 1 ? k + '-' + seen[k] : k;
  }
  function register(el) {
    var atoms = [].slice.call(el.querySelectorAll('*'));
    atoms.forEach(function (n, i) { n.setAttribute('data-ed-a', i); });
    var tpl = el.cloneNode(true);
    var block = { kind: 'text', el: el, tag: el.tagName.toLowerCase(), atoms: [].slice.call(tpl.querySelectorAll('*')) };
    block.original = tidy(read(el));
    block.before = words(block, block.original);
    if (!block.before) return;
    block.sig = JSON.stringify(block.original);
    block.where = headingOf(el);
    block.key = addKey(sectionOf(el) + '|' + block.tag + '|' + block.before);
    el.setAttribute('data-ed-k', block.key);
    blocks[block.key] = block;
    order.push(block);
  }
  function registerCaption(link) {
    var text = squash(link.getAttribute('data-caption') || '').trim();
    var block = { kind: 'caption', el: link, tag: 'caption', atoms: [], original: [{ t: text }], before: text };
    if (!text) return;
    block.sig = JSON.stringify(block.original);
    block.where = 'Photo caption' + (link.closest('[data-album]') ? ', ' + link.closest('[data-album]').getAttribute('data-album') : '');
    block.key = addKey('caption|' + link.getAttribute('data-stem') + '|' + text);
    link.setAttribute('data-ed-cap', block.key);
    blocks[block.key] = block;
    order.push(block);
  }
  (function walk(el) {
    if (el.matches(IGNORE) || el.matches(LOCKED)) return;
    var owns = [].some.call(el.childNodes, function (n) { return n.nodeType === 3 && n.nodeValue.trim(); });
    if (owns) { register(el); return; }
    [].slice.call(el.children).forEach(walk);
  })(doc.body);
  [].forEach.call(doc.querySelectorAll('a[data-stem][data-caption]'), registerCaption);

  /* ------------------------------------------------------------------ showing a change on the page */
  function show(block, parts) {
    block.now = JSON.stringify(parts);
    var text = words(block, parts);
    if (block.kind === 'caption') {
      block.el.setAttribute('data-caption', text);
    } else {
      block.el.textContent = '';
      block.el.appendChild(build(block, parts));
      if (on) freeze(block.el);
      if (block.el.classList.contains('gcard__title')) { // the photo viewer takes a room's name from here
        var room = block.el.closest('[data-album]');
        if (room && text) room.setAttribute('data-album', text);
      }
    }
    var changed = block.now !== block.sig;
    block.el.classList.toggle('ed-changed', changed);
    block.el.classList.toggle('ed-gone', changed && !text && block.kind === 'text');
  }
  function freeze(el) { // links keep their icon and their screen reader note while the words around them change
    [].forEach.call(el.querySelectorAll('[data-ed-a]'), function (n) {
      if (n.matches(FIXED)) n.setAttribute('contenteditable', 'false');
    });
  }

  /* ------------------------------------------------------------------ saving */
  var db = null;
  var dbState = 'connecting';   // connecting, ready, off
  var remote = {};              // id -> saved change, for every page
  var queue = {};               // id -> {busy, next}
  var failed = {};
  function idOf(block) { return PAGE_ID + '.' + block.key; }
  function draftKey(id) { return 'ed:' + id; }

  function record(block) {
    var parts = JSON.parse(block.now);
    var links = [];
    block.atoms.forEach(function (n, i) {
      if (!n.matches('svg, svg *')) links.push({ a: i, tag: n.tagName.toLowerCase(), text: squash(n.textContent).trim().slice(0, 200), href: n.getAttribute('href') || '' });
    });
    return {
      page: PAGE, key: block.key, kind: block.kind, tag: block.tag, where: block.where,
      before: block.before, after: words(block, parts), parts: parts, inside: links, at: Date.now()
    };
  }
  function commit(block) {
    var id = idOf(block);
    var changed = block.now !== undefined && block.now !== block.sig;
    var had = remote[id];
    if (changed && had && JSON.stringify(had.parts) === block.now) return;
    if (!changed && !had && !queue[id]) return;
    var data = changed ? record(block) : null;
    if (data) remote[id] = data; else delete remote[id];
    store('set', draftKey(id), JSON.stringify(data));
    write(id, data);
    count();
  }
  function write(id, data) {
    var q = queue[id] || (queue[id] = { busy: false, next: undefined });
    q.next = data;
    if (!q.busy) pump(id);
    status();
  }
  function pump(id) {
    var q = queue[id];
    if (!q || q.next === undefined) { if (q && !q.busy) delete queue[id]; status(); return; }
    if (!db) { status(); return; }
    var data = q.next;
    q.next = undefined;
    q.busy = true;
    status();
    var ref = db.doc('edits/' + id);
    (data ? ref.set(data) : ref.delete()).then(function () {
      q.busy = false; q.tries = 0; delete failed[id];
      if (q.next === undefined) store('del', draftKey(id));
      pump(id);
    }, function (err) {
      q.busy = false;
      if (q.next === undefined) q.next = data;
      var code = err && err.code;
      if (code === 'unavailable' || code === 'resource_exhausted') {
        q.tries = (q.tries || 0) + 1;
        setTimeout(function () { pump(id); }, Math.min(30000, 1500 * Math.pow(2, q.tries)) + Math.random() * 1000);
      } else {
        failed[id] = code || 'error';
      }
      status();
    });
  }

  function receive(all) { // every saved change, for every page
    var next = {};
    all.forEach(function (d) {
      if (!d.data || typeof d.data !== 'object') return;
      var copy = {};
      Object.keys(d.data).forEach(function (k) { copy[k] = d.data[k]; });
      if (Array.isArray(copy.parts)) copy.parts = clean(copy.parts);
      next[d.id] = copy;
    });
    // a change made here that is still on its way counts as it stands here
    Object.keys(queue).forEach(function (id) { if (remote[id]) next[id] = remote[id]; else delete next[id]; });
    remote = next;
    order.forEach(function (block) {
      var id = idOf(block);
      if (block === active || queue[id]) return;
      var saved = remote[id];
      if (saved && Array.isArray(saved.parts)) {
        if (JSON.stringify(saved.parts) !== block.now) show(block, saved.parts);
      } else if (block.now !== undefined && block.now !== block.sig) {
        show(block, block.original);
      }
    });
    store('set', 'ed-cache', JSON.stringify(remote).slice(0, 2000000));
    count();
  }

  function connect() {
    var api = window.claude;
    if (!api || typeof api.use !== 'function') { dbState = 'off'; loadDrafts(); status(); return; }
    var slow = setTimeout(function () { if (dbState === 'connecting') status('Still connecting. Your changes are kept on this device.'); }, 10000);
    api.use('db').then(function (space) {
      if (!space) { clearTimeout(slow); dbState = 'off'; loadDrafts(); status(); return; }
      db = space;
      db.collection('edits').onSnapshot(function (snap) {
        if (!snap.metadata.fromCache) clearTimeout(slow);
        receive(snap.docs.map(function (d) { return { id: d.id, data: d.data() }; }));
        if (dbState !== 'ready' && !snap.metadata.fromCache) { dbState = 'ready'; loadDrafts(); }
        Object.keys(queue).forEach(function (id) { if (!queue[id].busy) pump(id); });
        status();
      }, function () { clearTimeout(slow); dbState = 'off'; db = null; status(); });
    }, function () { clearTimeout(slow); dbState = 'off'; loadDrafts(); status(); });
  }
  function loadDrafts() { // changes typed earlier in this browser that never reached the database
    order.forEach(function (block) {
      var id = idOf(block);
      var raw = store('get', draftKey(id));
      if (!raw || queue[id]) return;
      var data;
      try { data = JSON.parse(raw); } catch (e) { store('del', draftKey(id)); return; }
      var saved = remote[id];
      if (data && saved && saved.at >= data.at) { store('del', draftKey(id)); return; }
      if (data && Array.isArray(data.parts)) { data.parts = clean(data.parts); show(block, data.parts); remote[id] = data; }
      write(id, data);
    });
    count();
  }

  /* ------------------------------------------------------------------ the small bar and the list of changes */
  var host = doc.createElement('div');
  host.className = 'ed-ui';
  host.setAttribute('data-ed-ignore', '');
  var shadow = host.attachShadow({ mode: 'open' });
  function h(tag, attrs, kids) {
    var n = doc.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') n.textContent = attrs[k];
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  var css = h('style', { text: [
    ':host { all: initial; }',
    '* { box-sizing: border-box; font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif; }',
    'button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; border-radius: 999px; }',
    'button:focus-visible, a:focus-visible { outline: 2px solid #f2c572; outline-offset: 2px; }',
    '.dock { position: fixed; left: 50%; bottom: calc(14px + env(safe-area-inset-bottom, 0px)); transform: translateX(-50%); z-index: 2147483000; display: flex; flex-direction: column; align-items: center; gap: 10px; width: max-content; max-width: calc(100vw - 20px); }',
    '@media (max-width: 84.99em) { .dock.up { bottom: calc(76px + env(safe-area-inset-bottom, 0px)); } }', // above the row of numbers on the Top 10 pages
    '.bar { display: flex; align-items: center; gap: 4px; padding: 5px; border-radius: 999px; background: #0b1626; color: #fff; box-shadow: 0 10px 34px rgba(4, 10, 22, .42), 0 0 0 1px rgba(242, 197, 114, .55); font-size: 15px; line-height: 1.2; }',
    '.main { display: inline-flex; align-items: center; gap: 8px; padding: 11px 18px; font-weight: 650; }',
    '.main svg { width: 17px; height: 17px; }',
    '.on .main { background: #f2c572; color: #0b1626; }',
    '.say { padding: 0 6px 0 12px; font-size: 13.5px; color: #cfd8e6; white-space: nowrap; }',
    '.say b { color: #fff; font-weight: 600; }',
    '.list { padding: 11px 14px; font-size: 13.5px; font-weight: 600; color: #f2c572; white-space: nowrap; }',
    '.list:hover, .main:hover { filter: brightness(1.08); }',
    '.panel { width: min(560px, calc(100vw - 20px)); max-height: min(64vh, 560px); overflow: auto; overscroll-behavior: contain; border-radius: 18px; background: #fff; color: #14202f; box-shadow: 0 20px 60px rgba(4, 10, 22, .4); padding: 16px; font-size: 14px; line-height: 1.45; }',
    '.panel h2 { margin: 0 0 4px; font-size: 17px; }',
    '.panel p { margin: 0; }',
    '.hint { color: #4a586b; }',
    '.item { border-top: 1px solid #e3e8ef; padding: 12px 0; }',
    '.item small { display: block; color: #5b6a7e; margin-bottom: 4px; }',
    '.old { color: #7a8797; text-decoration: line-through; }',
    '.new { margin-top: 3px !important; font-weight: 550; }',
    '.row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }',
    '.row button, .foot button { padding: 8px 13px; font-size: 13px; font-weight: 600; background: #eef2f7; color: #14202f; }',
    '.foot { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; border-top: 1px solid #e3e8ef; padding-top: 12px; }',
    '.foot .hint { flex: 1 1 220px; }',
    '.toast { padding: 10px 16px; border-radius: 999px; background: #0b1626; color: #fff; font-size: 14px; box-shadow: 0 10px 34px rgba(4, 10, 22, .42); max-width: 100%; text-align: center; }',
    // Not editing: a small tab on the right edge, so that it never covers a button of the page or the arrows of the photo viewer
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) { left: auto; right: 0; top: 64%; bottom: auto; transform: translateY(-50%); }',
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) .bar { flex-direction: column; gap: 0; padding: 4px 2px 4px 4px; border-radius: 16px 0 0 16px; }',
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) .main { flex-direction: column; gap: 5px; padding: 9px 8px; border-radius: 12px; font-size: 12px; line-height: 1.1; }',
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) .main span { width: min-content; text-align: center; }',
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) .list { padding: 7px 6px 9px; font-size: 12px; line-height: 1.15; width: min-content; white-space: normal; }',
    '.dock:not(:has(.on, .panel:not([hidden]), .toast:not([hidden]), .say.warn:not(:empty))) .say { display: none; }',
    '.chip { position: fixed; z-index: 2147483000; padding: 7px 13px; font-size: 13px; font-weight: 600; background: #0b1626; color: #f2c572; box-shadow: 0 6px 18px rgba(4, 10, 22, .35); }',
    '[hidden] { display: none !important; }',
    '@media (max-width: 520px) { .say { display: none; } .on .say.warn { display: block; white-space: normal; } }',
    '@media (prefers-reduced-motion: no-preference) { .toast, .panel { animation: up .18s ease-out; } @keyframes up { from { transform: translateY(8px); } } }'
  ].join('\n') });

  var icon = doc.createElementNS('http://www.w3.org/2000/svg', 'svg');
  icon.setAttribute('viewBox', '0 0 20 20'); icon.setAttribute('fill', 'none'); icon.setAttribute('aria-hidden', 'true');
  var path = doc.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', 'M13.4 3.6 16.4 6.6 7 16l-3.8.8.8-3.8 9.4-9.4Z');
  path.setAttribute('stroke', 'currentColor'); path.setAttribute('stroke-width', '1.7'); path.setAttribute('stroke-linejoin', 'round');
  icon.appendChild(path);
  var mainLabel = h('span', { text: 'Edit text' });
  var mainBtn = h('button', { class: 'main', type: 'button', 'aria-pressed': 'false', onclick: function () { toggle(!on); if (on && !savedOnce) toast('Click any words and type. It saves by itself.'); } }, [icon, mainLabel]);
  var say = h('span', { class: 'say', role: 'status' });
  var listBtn = h('button', { class: 'list', type: 'button', 'aria-expanded': 'false', hidden: '', onclick: function () { openPanel(panel.hidden); } });
  var bar = h('div', { class: 'bar', role: 'group', 'aria-label': 'Edit the text on this page' }, [mainBtn, say, listBtn]);
  var toastEl = h('div', { class: 'toast', role: 'status', hidden: '' });
  var panel = h('div', { class: 'panel', role: 'dialog', 'aria-label': 'Your text changes', hidden: '' });
  var chip = h('button', { class: 'chip', type: 'button', hidden: '' });
  shadow.appendChild(css);
  shadow.appendChild(h('div', { class: doc.querySelector('nav.dock') ? 'dock up' : 'dock' }, [toastEl, panel, bar]));
  shadow.appendChild(chip);

  var pageCss = doc.createElement('style');
  pageCss.textContent = [
    '.ed-on [data-ed-k] { pointer-events: auto !important; cursor: text; outline: 1px dashed transparent; outline-offset: 4px; border-radius: 3px; transition: outline-color .12s; -webkit-user-select: text; user-select: text; }',
    '.ed-on [data-ed-k]:hover { outline-color: rgba(214, 160, 60, .95); }',
    '.ed-on [data-ed-k]:focus { outline: 2px solid #d99b2b; background: rgba(242, 197, 114, .16); }',
    '.ed-on [data-ed-k].ed-changed { outline: 1px solid rgba(217, 155, 43, .7); }',
    '.ed-on .lightbox [data-lb-title]:hover, .ed-on .lightbox [data-lb-text]:hover, .ed-on .lightbox [data-lb-caption]:hover { outline: 1px dashed rgba(242, 197, 114, .9); outline-offset: 4px; }',
    '.ed-on .lightbox [contenteditable]:focus { outline: 2px solid #f2c572; outline-offset: 4px; background: rgba(242, 197, 114, .14); }',
    '.ed-gone { display: none !important; }',
    '.ed-on .ed-gone { display: block !important; min-height: 1.4em; opacity: .6; }',
    '.ed-on .ed-gone:empty::before { content: "Removed. Click here and type to bring text back."; font-style: italic; }',
    '.ed-on .is-waiting { opacity: 1 !important; transform: none !important; }',
    '.ed-note { position: absolute; left: 50%; top: 12px; transform: translateX(-50%); z-index: 5; padding: 7px 14px; border-radius: 999px; background: #f2c572; color: #0b1626; font: 600 13px/1.2 ui-sans-serif, system-ui, sans-serif; pointer-events: none; white-space: nowrap; }',
    '@media print { .ed-ui { display: none !important; } }'
  ].join('\n');

  var toastTimer;
  function toast(text) {
    toastEl.textContent = text;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 3600);
  }
  function pending() { return Object.keys(queue).filter(function (id) { return queue[id].busy || queue[id].next !== undefined; }).length; }
  function status(force) {
    var n = pending();
    var bad = Object.keys(failed).length;
    say.classList.toggle('warn', !!bad || dbState === 'off');
    if (typeof force === 'string') say.textContent = force;
    else if (bad || (dbState === 'off' && Object.keys(remote).length)) say.textContent = 'Kept on this device only. Open Changes and copy them to Claude.';
    else if (!on) say.textContent = '';
    else if (n && dbState === 'ready') say.textContent = 'Saving';
    else if (n) say.textContent = 'Connecting';
    else if (savedOnce) say.textContent = 'Saved';
    else say.textContent = 'Click any text and type';
    if (note) note.textContent = n ? 'Saving' : savedOnce ? 'Saved' : 'Click the words to change them';
  }
  function live() { // changes that differ from what the page now says by itself
    return Object.keys(remote).map(function (id) { return { id: id, d: remote[id] }; }).filter(function (x) {
      if (!x.d || typeof x.d.before !== 'string') return false;
      if (x.d.page !== PAGE) return true;
      var b = blocks[x.d.key];
      return b ? true : !order.some(function (o) { return o.before === x.d.after && x.d.after; });
    }).sort(function (a, b) { return (b.d.at || 0) - (a.d.at || 0); });
  }
  function count() {
    var n = live().length;
    listBtn.hidden = !n;
    listBtn.textContent = n === 1 ? '1 change' : n + ' changes';
    if (!panel.hidden) draw();
  }
  function pageName(p) {
    if (p === 'index.html') return 'Homepage';
    var bits = String(p).replace(/\/?index\.html$/, '').split('/');
    var last = bits[bits.length - 1].replace(/-/g, ' ');
    return last.charAt(0).toUpperCase() + last.slice(1);
  }
  function draw() {
    panel.textContent = '';
    var items = live();
    panel.appendChild(h('h2', { text: 'Your changes' }));
    panel.appendChild(h('p', { class: 'hint', text: 'They are saved here in the preview. To put them on the real site, tell Claude: apply my edits.' }));
    items.forEach(function (x) {
      var here = x.d.page === PAGE && blocks[x.d.key];
      panel.appendChild(h('div', { class: 'item' }, [
        h('small', { text: pageName(x.d.page) + (x.d.where ? ', ' + x.d.where : '') + (x.d.page === PAGE && !here ? ' (this sentence has changed on the page since)' : '') }),
        h('p', { class: 'old', text: String(x.d.before) }),
        h('p', { class: 'new', text: x.d.after ? String(x.d.after) : 'Removed' }),
        h('div', { class: 'row' }, [
          h('button', { type: 'button', text: 'Undo this', onclick: function () { undo(x.id); } }),
          here && here.kind === 'text' && here.el.offsetParent ? h('button', { type: 'button', text: 'Show me', onclick: function () { openPanel(false); here.el.scrollIntoView({ block: 'center', behavior: 'smooth' }); } }) : null
        ])
      ]));
    });
    panel.appendChild(h('div', { class: 'foot' }, [
      h('p', { class: 'hint', text: items.length ? '' : 'Nothing changed yet.' }),
      items.length ? h('button', { type: 'button', text: 'Copy all as text', onclick: copyAll }) : null,
      h('button', { type: 'button', text: 'Close', onclick: function () { openPanel(false); listBtn.focus(); } })
    ]));
  }
  function openPanel(open) {
    panel.hidden = !open;
    listBtn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) draw();
  }
  function copyAll() {
    var text = live().map(function (x) {
      return pageName(x.d.page) + (x.d.where ? ' / ' + x.d.where : '') + '\nOLD: ' + x.d.before + '\nNEW: ' + (x.d.after || '(remove this)');
    }).join('\n\n');
    var done = function () { toast('Copied. Paste it to Claude in the chat.'); };
    var no = function () { toast('Copying is blocked here. Tell Claude: apply my edits.'); };
    try { navigator.clipboard.writeText(text).then(done, no); } catch (e) { no(); }
  }
  function undo(id) {
    var d = remote[id];
    if (!d) return;
    delete remote[id];
    store('set', draftKey(id), 'null');
    write(id, null);
    if (d.page === PAGE && blocks[d.key]) show(blocks[d.key], blocks[d.key].original);
    count();
  }

  /* ------------------------------------------------------------------ edit mode */
  var on = false;
  var active = null;
  var savedOnce = false;
  var startParts = null;
  var timer;
  var folded = [];
  var bypass = false;
  var note = null;
  var MODE = (function () {
    var t = doc.createElement('div');
    t.setAttribute('contenteditable', 'plaintext-only');
    return t.contentEditable === 'plaintext-only' ? 'plaintext-only' : 'true';
  })();

  function toggle(next) {
    if (!next && doc.activeElement && doc.activeElement !== doc.body && doc.activeElement !== host) doc.activeElement.blur();
    on = next;
    remember(on);
    root.classList.toggle('ed-on', on);
    bar.classList.toggle('on', on);
    mainBtn.setAttribute('aria-pressed', on ? 'true' : 'false');
    mainLabel.textContent = on ? 'Done' : 'Edit text';
    order.forEach(function (b) {
      if (b.kind !== 'text') return;
      if (on) { b.el.setAttribute('contenteditable', MODE); b.el.setAttribute('spellcheck', 'true'); freeze(b.el); }
      else { b.el.removeAttribute('contenteditable'); b.el.removeAttribute('spellcheck'); }
    });
    [].forEach.call(doc.querySelectorAll('a'), function (a) { if (on) a.setAttribute('draggable', 'false'); else a.removeAttribute('draggable'); });
    // Answers and lists that fold are opened, so every word can be reached
    if (on) {
      folded = [].filter.call(doc.querySelectorAll('details'), function (d) { return !d.open; });
      folded.forEach(function (d) { d.open = true; });
      [].forEach.call(doc.querySelectorAll('.facts__more:not([hidden])'), function (b) { b.click(); });
    } else {
      folded.forEach(function (d) { d.open = false; });
      folded = [];
      chip.hidden = true;
      openPanel(false);
    }
    viewerText();
    status();
  }

  function blockAt(target) {
    var el = target && target.closest ? target.closest('[data-ed-k]') : null;
    return el ? blocks[el.getAttribute('data-ed-k')] : null;
  }
  // Every fixed piece the sentence began with is still there: put back what was deleted by accident
  function restoreFixed(block) {
    var have = {};
    [].forEach.call(block.el.querySelectorAll('[data-ed-a]'), function (n) { have[n.getAttribute('data-ed-a')] = 1; });
    block.atoms.forEach(function (n, i) {
      if (have[i] || !n.matches(FIXED) || n.matches('svg *')) return;
      var p = n.parentNode;
      var home = p.hasAttribute('data-ed-a') ? block.el.querySelector('[data-ed-a="' + p.getAttribute('data-ed-a') + '"]') : block.el;
      if (!home) return;
      var first = [].every.call(p.childNodes, function (c) { return c === n || (c.compareDocumentPosition(n) & 2) || !String(c.textContent).trim(); });
      var copy = n.cloneNode(true);
      if (first) home.insertBefore(copy, home.firstChild); else home.appendChild(copy);
    });
  }
  function take(block, final) {
    var parts = tidy(read(block.el));
    if (final) {
      if (words(block, parts)) { restoreFixed(block); parts = tidy(read(block.el)); } else parts = [];
    }
    var was = block.now === undefined ? block.sig : block.now;
    var next = JSON.stringify(parts);
    if (final) show(block, parts); else block.now = next;
    if (next !== was || final) commit(block);
  }

  on_(doc, 'click', function (e) {
    var link = e.target.closest && e.target.closest('a[data-stem]');
    if (link) lastPhoto = link;
    if (!on || bypass || (e.target.closest && e.target.closest('.ed-ui'))) return;
    if (blockAt(e.target) || (e.target.closest && e.target.closest('summary'))) { e.preventDefault(); e.stopPropagation(); return; }
    if (e.target.closest && e.target.closest('.review')) toast('Guest reviews stay word for word, so they cannot be edited.');
  }, true);
  on_(doc, 'focusin', function (e) {
    var b = on && blockAt(e.target);
    if (!b || e.target !== b.el) return;
    if (b.el.classList.contains('ed-gone')) b.el.textContent = '';
    active = b;
    startParts = b.now || b.sig;
    var a = b.el.closest('a[href]') || (b.el.closest('details') && null);
    chip.hidden = !a;
    if (a) {
      chip.textContent = a.matches('[data-stem]') ? 'Open the photos' : 'Open this link';
      placeChip(b.el);
      chip.onmousedown = function (ev) { ev.preventDefault(); };
      chip.onclick = function () { b.el.blur(); chip.hidden = true; bypass = true; a.click(); bypass = false; };
    }
  });
  function placeChip(el) {
    var r = el.getBoundingClientRect();
    var top = r.top - 42;
    if (top < 8) top = Math.min(r.bottom + 10, window.innerHeight - 100);
    chip.style.top = top + 'px';
    chip.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 150)) + 'px';
  }
  on_(window, 'scroll', function () { if (!chip.hidden && active) placeChip(active.el); }, { passive: true });
  on_(doc, 'input', function (e) {
    var b = on && blockAt(e.target);
    if (!b) return;
    active = b;
    clearTimeout(timer);
    timer = setTimeout(function () { if (active === b && words(b, tidy(read(b.el)))) { savedOnce = true; take(b, false); } }, 900);
    say.textContent = 'Typing';
  });
  on_(doc, 'focusout', function (e) {
    var b = blockAt(e.target);
    if (!b || b !== active) return;
    clearTimeout(timer);
    active = null;
    var now = JSON.stringify(tidy(read(b.el)));
    if (now !== (b.now || b.sig) || b.now !== undefined) { savedOnce = savedOnce || now !== b.sig; take(b, true); }
    setTimeout(function () { if (!active) chip.hidden = true; }, 200);
    status();
  });
  on_(doc, 'keydown', function (e) {
    if (!on) return;
    var el = e.target;
    var editable = el && el.isContentEditable && !(el.closest && el.closest('.ed-ui'));
    if (!editable) return;
    e.stopPropagation(); // the photo viewer and the menu listen for keys too
    if (e.isComposing) return;
    if (/^(Arrow|Home|End|Page)/.test(e.key)) retyping = null;
    if (e.key === 'Enter') { e.preventDefault(); el.blur(); }
    if (e.key === 'Escape') {
      e.preventDefault();
      var b = blockAt(el);
      if (b) { b.el.textContent = ''; b.el.appendChild(build(b, JSON.parse(startParts))); freeze(b.el); }
      else if (el.getAttribute('data-ed-start') !== null) el.textContent = el.getAttribute('data-ed-start');
      el.blur();
    }
    if ((e.metaKey || e.ctrlKey) && /^[biu]$/i.test(e.key)) e.preventDefault();
  }, true);
  /* When all the words of a link are selected and typed over, browsers keep the first letter inside the link and put
     the rest behind it. So the words of a link (or any other marked piece) are replaced here by hand, and what is typed
     next stays inside it until the caret is moved. */
  var retyping = null;
  function wholePiece(block, range) {
    var picked = squash(range.toString()).trim();
    if (!picked || picked === squash(block.el.textContent).trim() && !block.el.querySelector('a')) return null;
    return [].filter.call(block.el.querySelectorAll('[data-ed-a]'), function (n) {
      return !n.matches(FIXED) && !n.querySelector('[data-ed-a]:not(svg):not(svg *)') && range.intersectsNode(n) && squash(n.textContent).trim() === picked;
    })[0] || null;
  }
  function caretInto(textNode) {
    var sel = window.getSelection();
    sel.collapse(textNode, textNode.length);
  }
  function wordsNode(piece) { // the text of a piece as one node, in front of any icon it carries
    var keep = [].filter.call(piece.childNodes, function (n) { return n.nodeType === 1 && n.matches(FIXED); });
    piece.textContent = '';
    var t = doc.createTextNode('');
    piece.appendChild(t);
    keep.forEach(function (n) { piece.appendChild(n); });
    return t;
  }
  on_(doc, 'beforeinput', function (e) {
    if (!on || e.isComposing) return;
    var b = blockAt(e.target);
    var sel = window.getSelection();
    if (!b || !sel.rangeCount) return;
    var range = sel.getRangeAt(0);
    var typed = e.inputType === 'insertText' || e.inputType === 'insertFromPaste' || e.inputType === 'insertReplacementText';
    var text = typed ? e.data || (e.dataTransfer && e.dataTransfer.getData('text/plain')) || '' : '';
    var piece = range.collapsed ? null : wholePiece(b, range);
    if (piece && (typed || /^delete/.test(e.inputType)) && e.cancelable) {
      e.preventDefault();
      retyping = wordsNode(piece);
      retyping.data = squash(text) || '\u200b';
      caretInto(retyping);
    } else if (retyping && range.collapsed && typed && e.cancelable && doc.contains(retyping) && range.startContainer === retyping && range.startOffset === retyping.length) {
      e.preventDefault();
      retyping.data = retyping.data.replace(/\u200b/g, '') + text.replace(/\s/g, ' ');
      caretInto(retyping);
    } else {
      retyping = null;
      return;
    }
    b.el.dispatchEvent(new InputEvent('input', { bubbles: true }));
  }, true);
  on_(doc, 'mousedown', function () { retyping = null; }, true);
  on_(doc, 'paste', function (e) {
    if (!on || MODE !== 'true' || !(e.target.isContentEditable)) return;
    e.preventDefault();
    var text = squash((e.clipboardData && e.clipboardData.getData('text/plain')) || '');
    doc.execCommand('insertText', false, text);
  }, true);
  on_(doc, 'drop', function (e) { if (on && e.target.isContentEditable) e.preventDefault(); }, true);

  function on_(el, type, fn, opts) { el.addEventListener(type, fn, opts || false); }

  /* ------------------------------------------------------------------ the photo viewer: room name, room text, caption */
  var lastPhoto = null;
  var dialog = doc.getElementById('lightbox');
  var lb = dialog && {
    title: dialog.querySelector('[data-lb-title]'),
    text: dialog.querySelector('[data-lb-text]'),
    caption: dialog.querySelector('[data-lb-caption]')
  };
  function stemShown() {
    var img = dialog.querySelector('.lightbox__img');
    var m = img && String(img.getAttribute('src') || img.getAttribute('srcset') || '').match(/([^\/\s]+)-\d+\.\w+/);
    return m ? m[1] : '';
  }
  function partner(which) { // the piece of text on the page that the viewer is showing
    var room = lastPhoto && lastPhoto.closest('[data-album]');
    if (which === 'caption') {
      var stem = stemShown();
      var links = [].filter.call((room || doc).querySelectorAll('a[data-stem]'), function (a) {
        return (room || !a.closest('[data-album]')) && a.getAttribute('data-stem').split('/').pop() === stem;
      });
      return links[0] ? blocks[links[0].getAttribute('data-ed-cap')] : null;
    }
    var el = room && room.querySelector(which === 'title' ? '.gcard__title' : '[data-album-text]');
    return el ? blocks[el.getAttribute('data-ed-k')] : null;
  }
  function viewerText() {
    if (!lb) return;
    ['title', 'text', 'caption'].forEach(function (k) {
      if (!lb[k]) return;
      if (on) lb[k].setAttribute('contenteditable', MODE); else lb[k].removeAttribute('contenteditable');
    });
    if (on && !note) { note = h('div', { class: 'ed-note', role: 'status' }); dialog.appendChild(note); }
    if (note) note.hidden = !on;
  }
  if (lb) {
    ['title', 'text', 'caption'].forEach(function (k) {
      var el = lb[k];
      if (!el) return;
      var target = null;
      on_(el, 'focusin', function () { target = partner(k); el.setAttribute('data-ed-start', el.textContent); });
      on_(el, 'focusout', function () {
        var text = squash(el.textContent).trim();
        var start = squash(el.getAttribute('data-ed-start') || '').trim();
        el.removeAttribute('data-ed-start');
        if (!on || !target || text === start) return;
        if (!text) { el.textContent = start; return; } // the viewer needs its words
        savedOnce = true;
        show(target, text === target.before ? target.original : [{ t: text }]);
        commit(target);
        status();
      });
      on_(el, 'click', function (e) { if (on) e.stopPropagation(); });
    });
  }

  /* ------------------------------------------------------------------ start */
  doc.head.appendChild(pageCss);
  doc.body.appendChild(host);
  var cached = store('get', 'ed-cache');
  if (cached) { // the last known changes, so the page does not flicker from the old words to the new ones
    try {
      var c = JSON.parse(cached);
      receive(Object.keys(c).map(function (id) { return { id: id, data: c[id] }; }));
    } catch (e) { store('del', 'ed-cache'); }
  }
  if (remember()) toggle(true);
  connect();
  status();
})();
