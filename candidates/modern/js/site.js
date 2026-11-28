/* Swannanoa Sanctuary at Hope Views. Vanilla JS, no dependencies.
   Everything here is an enhancement: the page reads and navigates without it.
   A one-line script in the head adds the "js" class before the first paint.
   If this file fails to load or stops on an error, that class is taken away
   again and the page falls back to its plain links. */
(function () {
  'use strict';

  var d = document;
  var w = window;
  var root = d.documentElement;
  var reduceMotion = w.matchMedia('(prefers-reduced-motion: reduce)');

  root.classList.add('js');

  try {

  /* ------------------------------------------------------------------
     1. Tour film in the hero.
     ------------------------------------------------------------------ */
  (function heroFilm() {
    var hero = d.querySelector('.hero');
    if (!hero) return;
    var video = hero.querySelector('.hero__video');
    var btn = hero.querySelector('.hero__toggle');
    if (!video || !btn || !video.canPlayType || !video.canPlayType('video/mp4')) {
      hero.classList.add('no-film');             // the plain "Watch the tour film" link shows instead
      return;
    }

    var base = video.getAttribute('data-base');
    var conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection || null;
    var saveData = !!(conn && conn.saveData);
    // The same two tests choose the poster in the HTML, so film and poster always match.
    var upright = w.matchMedia('(max-aspect-ratio: 5/6)');
    var phone = w.matchMedia('(max-aspect-ratio: 5/6) and (max-width: 600px)');
    var current = '';      // which file is loaded: portrait, tablet, 720 or 1080
    var wanted = false;    // the visitor (or autoplay) wants the film running
    var started = false;   // the film has shown at least one frame
    var ready = false;     // the page has loaded, so the film may start
    var inView = true;
    var resumeAt = 0;      // where to pick up after swapping files
    var smallOnly = false; // the 1080 file stalled, stay on the 720 file
    var stalls = 0;
    var firstFrameAt = 0;

    function pick() {
      if (phone.matches) return 'portrait';      // upright phones
      if (upright.matches) return 'tablet';      // upright tablets
      var slow = smallOnly || !!(conn && conn.saveData) || (!!conn && (
        (typeof conn.effectiveType === 'string' && conn.effectiveType !== '4g') ||
        (typeof conn.downlink === 'number' && conn.downlink > 0 && conn.downlink < 5)
      ));
      // 1080 only where the screen has the pixels to show it
      var realWidth = w.innerWidth * (w.devicePixelRatio || 1);
      return realWidth >= 1600 && !slow ? '1080' : '720';
    }

    function heroInView() {
      var r = hero.getBoundingClientRect();
      var vh = w.innerHeight || root.clientHeight;
      var seen = Math.min(r.bottom, vh) - Math.max(r.top, 0);
      return r.height > 0 && seen >= r.height * 0.15;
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
      btn.setAttribute('aria-label', playing ? 'Pause the tour' : 'Play the tour');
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

    video.addEventListener('playing', function () {
      if (!started) firstFrameAt = Date.now();
      started = true;
      hero.classList.remove('is-idle');
    });
    video.addEventListener('play', function () { show(true); });
    video.addEventListener('pause', function () { show(false); });
    video.addEventListener('error', function () { wanted = false; show(false); });
    // A connection that cannot keep up with the 1080 file: after the second
    // stall in the first 20 seconds, carry on with the 720 file.
    video.addEventListener('waiting', function () {
      if (current !== '1080' || !started || video.seeking || smallOnly) return;
      if (Date.now() - firstFrameAt > 20000) return;
      stalls += 1;
      if (stalls < 2) return;
      smallOnly = true;
      load(video.currentTime);
      if (wanted && inView) play();
    });

    btn.addEventListener('click', function () {
      ready = true;                              // a press before the page has loaded decides it
      if (!video.paused) { wanted = false; video.pause(); return; }
      // Autoplay was still waiting (nothing loaded yet): the visitor pressed pause, so leave the poster.
      if (wanted && !current) { wanted = false; show(false); return; }
      wanted = true;
      play();
    });
    btn.hidden = false;

    // Pause when the hero is scrolled away, resume when it returns.
    if ('IntersectionObserver' in w) {
      new IntersectionObserver(function (entries) {
        inView = entries[entries.length - 1].isIntersecting;
        if (!wanted || !ready) return;
        if (inView) play(); else video.pause();
      }, { threshold: 0.15 }).observe(hero);
    }
    function wake() {
      if (!d.hidden && ready && wanted && inView && video.paused) play();
    }
    d.addEventListener('visibilitychange', wake);
    w.addEventListener('pageshow', wake);

    // Turning the device swaps between the phone, tablet and landscape cuts.
    function onShapeChange() {
      if (!current || pick() === current) return;
      load(video.currentTime || resumeAt);
      if (wanted && inView) play();
    }
    [upright, phone].forEach(function (mq) {
      if (mq.addEventListener) mq.addEventListener('change', onShapeChange);
      else if (mq.addListener) mq.addListener(onShapeChange);
    });

    // The film waits for the page itself: the poster is on screen first and
    // nothing heavy competes with it. A page opened further down (a link to a
    // section, a reload) does not fetch the film until the hero is in view.
    function begin() {
      if (ready) return;
      ready = true;
      inView = heroInView();
      if (wanted && inView) play();
    }

    // A link to a section (#reviews) makes the browser scroll there by itself,
    // smoothly, right after loading. Let that finish before deciding.
    var settling = false;
    function settle() {
      if (settling || ready) return;
      settling = true;
      var id = w.location.hash.length > 1 ? w.location.hash.slice(1) : '';
      var target = null;
      try { target = id ? d.getElementById(decodeURIComponent(id)) : null; } catch (e) { target = null; }
      if (!target || target === hero || hero.contains(target) || target.contains(hero)) { begin(); return; }
      var timer = 0;
      function done() { w.removeEventListener('scroll', onScroll); begin(); }
      function onScroll() { w.clearTimeout(timer); timer = w.setTimeout(done, 250); }
      w.addEventListener('scroll', onScroll, { passive: true });
      timer = w.setTimeout(done, 900);
    }

    if (reduceMotion.matches || saveData) {
      ready = true;
      show(false);            // poster stays, "Play the tour" is offered
    } else {
      wanted = true;
      if (d.readyState === 'complete') settle();
      else {
        w.addEventListener('load', function () { w.setTimeout(settle, 0); });
        // A slow poster should not hold the film back for long. On a first
        // visit (not a reload or a step back, where the browser may still be
        // putting the page back where it was) start after a short wait anyway.
        var nav = w.performance && performance.getEntriesByType ? performance.getEntriesByType('navigation')[0] : null;
        if (!nav || nav.type === 'navigate') w.setTimeout(settle, 700);
      }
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
      root.classList.toggle('menu-open', open);     // holds the page still behind the panel
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (open) nav.scrollTop = 0;
      if (!open && returnFocus) toggle.focus();
    }
    function isOpen() { return header.classList.contains('nav-open'); }

    toggle.addEventListener('click', function (e) {
      var open = !isOpen();
      setOpen(open, false);
      // Opened from the keyboard: the links come before this button in the
      // page, so focus moves to the first of them.
      if (open && e.detail === 0) {
        var first = nav.querySelector('a');
        if (first) first.focus();
      }
    });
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
    // Tabbing out of the bar closes the menu, so focus is never left under it.
    header.addEventListener('focusout', function (e) {
      if (isOpen() && e.relatedTarget && !header.contains(e.relatedTarget)) setOpen(false, false);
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
    var status = navBox.querySelector('.gallery__status');
    if (!slides.length || !prev || !next) return;
    navBox.hidden = false;

    var last = slides.length - 1;
    var shown = -1;      // the photo the counter shows
    var aim = -1;        // where the arrows are heading while the strip is still moving
    var aimTimer = 0;

    function step() {
      return slides.length > 1 ? slides[1].offsetLeft - slides[0].offsetLeft : track.clientWidth;
    }
    // The strip ends with an empty box (see the stylesheet), so every photo can
    // line up at the left edge and this is exact for the last photos too.
    function index() {
      return Math.max(0, Math.min(last, Math.round(track.scrollLeft / step())));
    }
    // The arrows are dimmed at the ends, not disabled: a disabled button would drop keyboard focus.
    function setOff(btn, off) { btn.setAttribute('aria-disabled', off ? 'true' : 'false'); }
    function sync() {
      var i = index();
      if (now) now.textContent = String(i + 1);
      setOff(prev, i <= 0);
      setOff(next, i >= last);
      if (i === shown) return;
      if (shown !== -1 && status) {      // not on load: only once the strip has moved
        var cap = slides[i].querySelector('figcaption');
        status.textContent = 'Photo ' + (i + 1) + ' of ' + slides.length + (cap ? ': ' + cap.textContent : '');
      }
      shown = i;
    }
    function go(dir) {
      var target = Math.max(0, Math.min(last, (aim >= 0 ? aim : index()) + dir));
      aim = target;
      w.clearTimeout(aimTimer);
      aimTimer = w.setTimeout(function () { aim = -1; }, 700);
      track.scrollTo({ left: target * step(), behavior: reduceMotion.matches ? 'auto' : 'smooth' });
    }
    [prev, next].forEach(function (btn) {
      btn.addEventListener('click', function () {
        if (btn.getAttribute('aria-disabled') === 'true') return;
        go(btn === prev ? -1 : 1);
      });
    });

    // A photo that takes keyboard focus while it is only peeking in from the side
    // is brought fully into view. Browsers do not always do this in a sideways strip.
    track.addEventListener('focusin', function (e) {
      var slide = e.target.closest ? e.target.closest('.slide') : null;
      if (!slide) return;
      var box = slide.getBoundingClientRect();
      var view = track.getBoundingClientRect();
      if (box.left >= view.left - 1 && box.right <= view.right + 1) return;
      var i = Array.prototype.indexOf.call(slides, slide);
      track.scrollTo({ left: i * step(), behavior: reduceMotion.matches ? 'auto' : 'smooth' });
    });

    var queued = false;
    track.addEventListener('scroll', function () {
      if (!queued) { queued = true; w.requestAnimationFrame(function () { queued = false; sync(); }); }
    }, { passive: true });
    w.addEventListener('resize', sync);
    sync();
  })();

  /* ------------------------------------------------------------------
     3b. Photo viewer. Every photo is a plain link to its large file. Here a
     click opens it in a full-window viewer instead: previous, next, Close,
     Escape, arrow keys and swipes. Browsers without a native modal dialog
     keep the plain links.
     ------------------------------------------------------------------ */
  (function viewer() {
    var probe = d.createElement('dialog');
    if (!d.querySelector('a.zoom') || typeof probe.showModal !== 'function') return;

    function icon(id) { return '<svg class="icon" aria-hidden="true" focusable="false"><use href="#' + id + '"/></svg>'; }
    var dlg = probe;
    dlg.className = 'viewer';
    dlg.setAttribute('aria-label', 'Photo viewer');
    dlg.innerHTML =
      '<div class="viewer__stage"></div>' +
      '<p class="viewer__count" aria-hidden="true"></p>' +
      '<button class="viewer__btn viewer__close" type="button">' + icon('i-close') + '<span>Close</span></button>' +
      '<button class="viewer__btn viewer__prev" type="button" aria-label="Previous photo">' + icon('i-arrow-left') + '</button>' +
      '<button class="viewer__btn viewer__next" type="button" aria-label="Next photo">' + icon('i-arrow-right') + '</button>' +
      '<p class="viewer__caption"></p>' +
      '<p class="vh" role="status"></p>';
    d.body.appendChild(dlg);
    var stage = dlg.querySelector('.viewer__stage');
    var count = dlg.querySelector('.viewer__count');
    var caption = dlg.querySelector('.viewer__caption');
    var status = dlg.querySelector('[role="status"]');
    var closeBtn = dlg.querySelector('.viewer__close');
    var prevBtn = dlg.querySelector('.viewer__prev');
    var nextBtn = dlg.querySelector('.viewer__next');

    var group = [];      // the photos of the section the opened one is in
    var at = 0;
    var opener = null;
    var pageY = 0;

    function show(i) {
      at = (i + group.length) % group.length;
      var a = group[at];
      var thumb = a.querySelector('img');
      var avif = a.querySelector('source[type="image/avif"]');
      var small = thumb && thumb.currentSrc ? thumb.currentSrc : '';
      var useAvif = !!avif && /\.avif($|[?#])/.test(small);
      var img = d.createElement('img');
      img.className = 'viewer__img';
      img.alt = thumb ? thumb.alt : '';
      img.decoding = 'async';
      // The small picture already on the page fills in until the large file arrives.
      if (small) img.style.backgroundImage = 'url("' + small + '")';
      if (a.hasAttribute('data-full') || !thumb) {
        img.src = useAvif ? a.href.replace(/\.jpg($|[?#])/, '.avif$1') : a.href;   // floor plans: always the largest file
      } else {
        img.sizes = '100vw';
        img.srcset = (useAvif ? avif.getAttribute('srcset') : thumb.getAttribute('srcset')) || '';
        img.src = a.href;
      }
      while (stage.firstChild) stage.removeChild(stage.firstChild);
      stage.appendChild(img);

      var fig = a.closest('figure');
      var cap = a.getAttribute('data-caption') || (fig && fig.querySelector('figcaption') ? fig.querySelector('figcaption').textContent : '');
      var kind = a.getAttribute('data-kind') || 'Photo';
      var many = group.length > 1;
      caption.textContent = cap;
      count.textContent = (at + 1) + ' / ' + group.length;
      count.hidden = prevBtn.hidden = nextBtn.hidden = !many;
      prevBtn.setAttribute('aria-label', 'Previous ' + kind.toLowerCase());
      nextBtn.setAttribute('aria-label', 'Next ' + kind.toLowerCase());
      status.textContent = kind + (many ? ' ' + (at + 1) + ' of ' + group.length : '') + (cap ? ': ' + cap : '');
    }

    function open(a) {
      var scope = a.closest('section') || d;
      group = Array.prototype.slice.call(scope.querySelectorAll('a.zoom'));
      opener = a;
      pageY = w.pageYOffset;
      show(group.indexOf(a));
      root.classList.add('viewer-open');
      dlg.showModal();
      closeBtn.focus();
    }

    // Close, Escape and the browser's own ways of shutting a dialog all end here.
    dlg.addEventListener('close', function () {
      root.classList.remove('viewer-open');
      while (stage.firstChild) stage.removeChild(stage.firstChild);
      status.textContent = '';
      if (w.pageYOffset !== pageY) {             // the page stays where it was
        try { w.scrollTo({ top: pageY, behavior: 'instant' }); } catch (e) { w.scrollTo(0, pageY); }
      }
      if (opener && opener.focus) opener.focus();
      opener = null;
    });

    d.addEventListener('click', function (e) {
      if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      var a = e.target.closest ? e.target.closest('a.zoom') : null;
      if (!a || dlg.open) return;
      e.preventDefault();
      open(a);
    });
    closeBtn.addEventListener('click', function () { dlg.close(); });
    prevBtn.addEventListener('click', function () { show(at - 1); });
    nextBtn.addEventListener('click', function () { show(at + 1); });
    dlg.addEventListener('keydown', function (e) {
      // Tab goes round the viewer's own buttons and nowhere else.
      if (e.key === 'Tab') {
        var stops = [closeBtn, prevBtn, nextBtn].filter(function (btn) { return !btn.hidden; });
        var first = stops[0];
        var end = stops[stops.length - 1];
        if (e.shiftKey && (d.activeElement === first || d.activeElement === dlg)) { e.preventDefault(); end.focus(); }
        else if (!e.shiftKey && d.activeElement === end) { e.preventDefault(); first.focus(); }
        return;
      }
      if (group.length < 2 || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key === 'ArrowLeft' || e.key === 'Left') { e.preventDefault(); show(at - 1); }
      else if (e.key === 'ArrowRight' || e.key === 'Right') { e.preventDefault(); show(at + 1); }
    });

    // Swipe left or right for the next or previous photo. A drag that is mostly
    // up or down, a short one, a pinch, or any drag while zoomed in does nothing.
    var sx = 0, sy = 0, swiping = false;
    function zoomedIn() { return !!(w.visualViewport && w.visualViewport.scale > 1.02); }
    dlg.addEventListener('touchstart', function (e) {
      swiping = e.touches.length === 1 && !zoomedIn();
      if (swiping) { sx = e.touches[0].clientX; sy = e.touches[0].clientY; }
    }, { passive: true });
    dlg.addEventListener('touchmove', function (e) { if (e.touches.length > 1) swiping = false; }, { passive: true });
    dlg.addEventListener('touchcancel', function () { swiping = false; }, { passive: true });
    dlg.addEventListener('touchend', function (e) {
      if (!swiping) return;
      swiping = false;
      var t = e.changedTouches[0];
      var dx = t.clientX - sx;
      var dy = t.clientY - sy;
      if (group.length < 2 || zoomedIn() || Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy) * 1.5) return;
      show(at + (dx < 0 ? 1 : -1));
    }, { passive: true });
  })();

  /* ------------------------------------------------------------------
     3c. Phones: the full list of what is in the house starts folded, and the
     row of reviews can be reached and scrolled from the keyboard.
     ------------------------------------------------------------------ */
  (function phoneLists() {
    var phone = w.matchMedia('(max-width: 39.99rem)');
    var list = d.querySelector('details.amenities');
    if (list && phone.matches) list.open = false;

    var row = d.querySelector('.reviews__list');
    if (!row) return;
    function sync() {
      if (row.scrollWidth > row.clientWidth + 4) row.setAttribute('tabindex', '0');
      else row.removeAttribute('tabindex');
    }
    w.addEventListener('resize', sync);
    w.addEventListener('load', sync);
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

  } catch (err) {
    // Something above failed: hand the page back to its plain links.
    root.classList.remove('js', 'menu-open');
    throw err;
  }
})();
