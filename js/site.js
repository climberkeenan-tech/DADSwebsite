/* Hope Views. Visual motion only. Every word on the page is in the HTML. */
(function () {
  'use strict';

  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var hero = document.getElementById('arrival');
  var video = hero && hero.querySelector('.hero__video');
  var view = document.getElementById('view');
  var bar = document.getElementById('bar');
  var reel = document.getElementById('reel');
  var heroOn = true;

  /* ---- Hero film: pick the right file, never block the page on it ---- */
  function pickFilm() {
    var portrait = window.matchMedia('(max-aspect-ratio: 9/10)').matches;
    if (portrait) return video.getAttribute('data-port');
    var px = Math.max(window.innerWidth, window.innerHeight * 16 / 9) * Math.min(window.devicePixelRatio || 1, 2);
    var c = navigator.connection || {};
    var slow = /^(slow-2g|2g|3g)$/.test(c.effectiveType || '');
    return video.getAttribute(px > 1500 && !slow ? 'data-land-1080' : 'data-land-720');
  }
  function play() { var p = video.play(); if (p && p.catch) p.catch(function () {}); }
  function startFilm() {
    if (!video) return;
    var c = navigator.connection || {};
    if (reduce || c.saveData || /^(slow-2g|2g)$/.test(c.effectiveType || '')) {
      hero.classList.add('no-film'); // keep the photo on reduced motion, data saver or very slow connections
      return;
    }
    video.addEventListener('playing', function () { hero.classList.add('is-playing'); tickReel(); }, { once: true });
    video.addEventListener('error', function () { hero.classList.remove('is-playing'); hero.classList.add('no-film'); });
    var film = pickFilm();
    if (!film) { hero.classList.add('no-film'); return; }
    video.muted = true;
    video.src = film;
    play();
  }
  if (document.readyState === 'complete') startFilm();
  else window.addEventListener('load', startFilm, { once: true });

  /* ---- The reel follows the film ---- */
  var marks = reel ? Array.prototype.slice.call(reel.children) : [];
  var starts = marks.map(function (li) { return parseFloat(li.getAttribute('data-at')); });
  var reelRaf = 0;
  function tickReel() {
    reelRaf = 0;
    if (!video || video.paused || !heroOn || !marks.length) return;
    var t = video.currentTime, d = video.duration || 0, on = 0;
    for (var i = 0; i < starts.length; i++) if (t >= starts[i]) on = i;
    // the last fade back to the opening shot belongs to the first mark
    var end = on + 1 < starts.length ? starts[on + 1] : d;
    for (var j = 0; j < marks.length; j++) {
      marks[j].classList.toggle('is-on', j === on);
      marks[j].classList.toggle('is-done', j < on);
      if (j !== on) marks[j].style.removeProperty('--p');
    }
    if (end > starts[on]) marks[on].style.setProperty('--p', Math.min(1, (t - starts[on]) / (end - starts[on])).toFixed(3));
    reelRaf = window.requestAnimationFrame(tickReel);
  }

  /* ---- Pause the film when the hero is off screen ---- */
  if ('IntersectionObserver' in window && hero) {
    new IntersectionObserver(function (e) {
      heroOn = e[0].isIntersecting;
      if (!video || !video.getAttribute('src')) return;
      if (heroOn) { play(); if (!reelRaf) reelRaf = window.requestAnimationFrame(tickReel); }
      else video.pause();
    }, { threshold: 0.02 }).observe(hero);

    /* One gold button at a time: the bar steps back while a big booking button is visible */
    var big = [document.getElementById('hero-book'), document.getElementById('book-direct')].filter(Boolean);
    var seen = {};
    if (bar && big.length) {
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) { seen[en.target.id] = en.isIntersecting; });
        bar.classList.toggle('is-tucked', big.some(function (b) { return seen[b.id]; }));
      }, { threshold: 0.6 });
      big.forEach(function (b) { io.observe(b); });
    }
  }
  if (video) video.addEventListener('play', function () { if (!reelRaf) reelRaf = window.requestAnimationFrame(tickReel); });

  if (reduce) return;

  /* ---- Scroll-driven motion ---- */
  var rises = view ? Array.prototype.slice.call(view.querySelectorAll('[data-rise]')) : [];
  var shade = view && view.querySelector('.view__shade');
  var img = view && view.querySelector('.view__img');
  var heroMedia = hero && hero.querySelector('.hero__media');
  var heroCopy = hero && hero.querySelector('.hero__copy');
  var ticking = false;
  var zoomBy = window.matchMedia('(max-width: 760px)').matches ? 0.1 : 0.16;
  var stacked = window.matchMedia('(max-width: 760px) and (orientation: portrait)'); // phone layout: film above the title

  function clamp(v) { return v < 0 ? 0 : v > 1 ? 1 : v; }
  function span(p, a, b) { return clamp((p - a) / (b - a)); }
  function ease(t) { return 1 - Math.pow(1 - t, 3); }

  function frame() {
    ticking = false;
    var vh = window.innerHeight;

    if (hero && heroOn) {
      var hp = clamp(window.scrollY / hero.offsetHeight);
      hero.style.setProperty('--dim', (hp * 0.85).toFixed(3));
      if (!stacked.matches) heroMedia.style.transform = 'translate3d(0,' + (hp * 18).toFixed(2) + '%,0)';
      heroCopy.style.setProperty('--lift', (-hp * 90).toFixed(1) + 'px');
      hero.style.setProperty('--fade', (1 - span(hp, 0.12, 0.55)).toFixed(3));
    }

    if (view) {
      var r = view.getBoundingClientRect();
      if (r.bottom > 0 && r.top < vh) {
        var total = view.offsetHeight - vh;
        var p = clamp(-r.top / total);            // 0 when the scene pins, 1 when it lets go
        var enter = clamp(1 - r.top / vh);        // 0 to 1 while the scene slides into view
        img.style.setProperty('--zoom', (1 + enter * 0.03 + ease(p) * zoomBy).toFixed(4));
        shade.style.setProperty('--shade', ease(span(p, 0.1, 0.5)).toFixed(3));
        for (var i = 0; i < rises.length; i++) {
          var a = 0.2 + i * 0.08;
          rises[i].style.setProperty('--r', ease(span(p, a, a + 0.2)).toFixed(3));
        }
      }
    }
  }

  function onScroll() {
    if (!ticking) { ticking = true; window.requestAnimationFrame(frame); }
  }
  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onScroll, { passive: true });
  frame();
})();
