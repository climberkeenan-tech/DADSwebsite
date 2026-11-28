/* Swannanoa Sanctuary at Hope Views. Vanilla JS, no dependencies.
   Everything here is an enhancement: the page reads and navigates without it. */
(function () {
  'use strict';

  var d = document;
  var w = window;
  var root = d.documentElement;
  var reduceMotion = w.matchMedia('(prefers-reduced-motion: reduce)');

  root.classList.add('js');

  /* ------------------------------------------------------------------
     1. Tour film in the hero. Runs first so the film starts early.
     ------------------------------------------------------------------ */
  (function heroFilm() {
    var hero = d.querySelector('.hero');
    if (!hero) return;
    var video = hero.querySelector('.hero__video');
    var btn = hero.querySelector('.hero__toggle');
    if (!video || !btn || !video.canPlayType || !video.canPlayType('video/mp4')) return;

    var base = video.getAttribute('data-base');
    var conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection || null;
    var saveData = !!(conn && conn.saveData);
    var upright = w.matchMedia('(max-aspect-ratio: 5/6)');
    var current = '';      // which file is loaded: portrait, 720 or 1080
    var wanted = false;    // the visitor (or autoplay) wants the film running
    var started = false;   // the film has shown at least one frame
    var inView = true;
    var resumeAt = 0;      // where to pick up after swapping files

    function pick() {
      // Upright phones and tablets get the portrait cut.
      if (upright.matches) return 'portrait';
      var slow = !!conn && (
        (typeof conn.effectiveType === 'string' && conn.effectiveType !== '4g') ||
        (typeof conn.downlink === 'number' && conn.downlink > 0 && conn.downlink < 5)
      );
      var cssWidth = w.innerWidth;
      var realWidth = cssWidth * (w.devicePixelRatio || 1);
      var large = cssWidth >= 1200 || (cssWidth >= 900 && realWidth >= 1800);
      return large && !slow ? '1080' : '720';
    }

    // The files fade in from night blue over their first 0.6 s. Keep the poster
    // on screen until that has passed, then fade the film in over it.
    function reveal() {
      if (video.currentTime >= 0.6 && !video.seeking) {
        hero.classList.add('is-live');
        video.removeEventListener('timeupdate', reveal);
      }
    }

    function load(from) {
      current = pick();
      resumeAt = from || 0;
      hero.classList.remove('is-live');          // poster shows until the new file is running
      video.removeEventListener('timeupdate', reveal);
      video.addEventListener('timeupdate', reveal);
      video.src = base + current + '.mp4';
    }
    video.addEventListener('loadedmetadata', function () {
      if (resumeAt > 0) {
        try { video.currentTime = resumeAt; } catch (e) { /* ignore */ }
        resumeAt = 0;
      }
    });

    // is-idle: nothing has played yet, so the poster shows with a labelled
    // "Play the tour" button. After that the button is a plain pause/play icon.
    function show(playing) {
      hero.classList.toggle('is-playing', playing);
      hero.classList.toggle('is-paused', !playing);
      hero.classList.toggle('is-idle', !playing && !started);
      btn.setAttribute('aria-label', playing ? 'Pause the tour film' : 'Play the tour');
    }

    function play() {
      if (!current || video.error) load(0);
      video.muted = true;
      var attempt = video.play();
      if (attempt && typeof attempt.catch === 'function') {
        attempt.catch(function (err) {
          // An AbortError only means a pause or a file swap got in first.
          if (err && err.name === 'AbortError') return;
          // Refused (for example an iPhone in Low Power Mode): keep the poster
          // and offer the button instead.
          wanted = false;
          show(false);
        });
      }
    }

    video.addEventListener('playing', function () { started = true; hero.classList.remove('is-idle'); });
    video.addEventListener('play', function () { show(true); });
    video.addEventListener('pause', function () { show(false); });
    video.addEventListener('error', function () { wanted = false; show(false); });

    btn.addEventListener('click', function () {
      if (video.paused) { wanted = true; play(); }
      else { wanted = false; video.pause(); }
    });
    btn.hidden = false;

    // Pause when the hero is scrolled away, resume when it returns.
    if ('IntersectionObserver' in w) {
      new IntersectionObserver(function (entries) {
        inView = entries[entries.length - 1].isIntersecting;
        if (!wanted) return;
        if (inView) play(); else video.pause();
      }, { threshold: 0.15 }).observe(hero);
    }
    function wake() {
      if (!d.hidden && wanted && inView && video.paused) play();
    }
    d.addEventListener('visibilitychange', wake);
    w.addEventListener('pageshow', wake);

    // Turning the device swaps between the portrait and landscape cuts.
    function onShapeChange() {
      if (!current || pick() === current) return;
      load(video.currentTime || resumeAt);
      if (wanted && inView) play();
    }
    if (upright.addEventListener) upright.addEventListener('change', onShapeChange);
    else if (upright.addListener) upright.addListener(onShapeChange);

    if (reduceMotion.matches || saveData) {
      show(false);            // poster stays, "Play the tour" is offered
    } else {
      wanted = true;
      play();
    }
  })();

  /* ------------------------------------------------------------------
     2. Header: solid once the page scrolls, and the phone menu.
     ------------------------------------------------------------------ */
  (function header() {
    var header = d.querySelector('.site-header');
    if (!header) return;

    var ticking = false;
    function update() {
      header.classList.toggle('is-scrolled', (w.pageYOffset || root.scrollTop) > 8);
      ticking = false;
    }
    w.addEventListener('scroll', function () {
      if (!ticking) { ticking = true; w.requestAnimationFrame(update); }
    }, { passive: true });
    update();

    var toggle = header.querySelector('.menu-toggle');
    var nav = header.querySelector('.site-nav');
    if (!toggle || !nav) return;
    toggle.hidden = false;

    function setOpen(open, returnFocus) {
      header.classList.toggle('nav-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (!open && returnFocus) toggle.focus();
    }
    function isOpen() { return header.classList.contains('nav-open'); }

    toggle.addEventListener('click', function () { setOpen(!isOpen(), false); });
    nav.addEventListener('click', function (e) {
      if (e.target.closest && e.target.closest('a')) setOpen(false, false);
    });
    d.addEventListener('keydown', function (e) {
      if ((e.key === 'Escape' || e.key === 'Esc') && isOpen()) setOpen(false, true);
    });
    d.addEventListener('click', function (e) {
      // a tap on the dimmed page (or anywhere outside the bar and panel) closes the menu
      if (isOpen() && !(e.target.closest && e.target.closest('.site-header__bar'))) setOpen(false, false);
    });
    var desktop = w.matchMedia('(min-width: 72rem)');
    function onDesktop() { if (desktop.matches) setOpen(false, false); }
    if (desktop.addEventListener) desktop.addEventListener('change', onDesktop);
    else if (desktop.addListener) desktop.addListener(onDesktop);
  })();

  /* ------------------------------------------------------------------
     3. Gallery arrows and counter. The strip scrolls natively without them.
     ------------------------------------------------------------------ */
  (function gallery() {
    var track = d.querySelector('.gallery__track');
    var navBox = d.querySelector('.gallery__nav');
    if (!track || !navBox) return;
    var slides = track.querySelectorAll('.slide');
    var prev = navBox.querySelector('[data-dir="-1"]');
    var next = navBox.querySelector('[data-dir="1"]');
    var now = navBox.querySelector('.gallery__now');
    if (!slides.length || !prev || !next) return;
    navBox.hidden = false;

    function step() {
      return slides.length > 1 ? slides[1].offsetLeft - slides[0].offsetLeft : track.clientWidth;
    }
    function index() {
      return Math.max(0, Math.min(slides.length - 1, Math.round(track.scrollLeft / step())));
    }
    function sync() {
      var i = index();
      var atEnd = track.scrollLeft + track.clientWidth >= track.scrollWidth - 4;
      if (atEnd) i = slides.length - 1;
      if (now) now.textContent = String(i + 1);
      prev.disabled = track.scrollLeft <= 4;
      next.disabled = atEnd;
    }
    function go(dir) {
      var target = Math.max(0, Math.min(slides.length - 1, index() + dir));
      track.scrollTo({ left: target * step(), behavior: reduceMotion.matches ? 'auto' : 'smooth' });
    }
    prev.addEventListener('click', function () { go(-1); });
    next.addEventListener('click', function () { go(1); });

    var queued = false;
    track.addEventListener('scroll', function () {
      if (!queued) { queued = true; w.requestAnimationFrame(function () { queued = false; sync(); }); }
    }, { passive: true });
    w.addEventListener('resize', sync);
    sync();
  })();

  /* ------------------------------------------------------------------
     4. One short fade and rise as blocks enter the screen.
     ------------------------------------------------------------------ */
  (function reveal() {
    var items = d.querySelectorAll('[data-reveal]');
    if (!items.length || !('IntersectionObserver' in w) || reduceMotion.matches) return;
    root.classList.add('reveal-on');
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('is-in');
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
    for (var i = 0; i < items.length; i++) io.observe(items[i]);
  })();
})();
