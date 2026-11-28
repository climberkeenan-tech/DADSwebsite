/* Swannanoa Sanctuary at Hope Views: homepage behavior.
   Plain JavaScript, no dependencies. Everything on the page is readable without it. */
(function () {
  'use strict';

  var doc = document;
  var root = doc.documentElement;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  function on(el, type, fn, opts) {
    if (el) el.addEventListener(type, fn, opts || false);
  }
  function onMediaChange(mq, fn) {
    if (mq.addEventListener) mq.addEventListener('change', fn);
    else if (mq.addListener) mq.addListener(fn);
  }

  /* ------------------------------------------------------------------
     1. The tour film in the hero
     ------------------------------------------------------------------ */
  (function film() {
    var hero = doc.querySelector('[data-hero]');
    if (!hero) return;
    var video = hero.querySelector('video');
    var btn = hero.querySelector('[data-film-toggle]');
    var label = hero.querySelector('[data-film-label]');
    if (!video || !btn || typeof video.play !== 'function') return;

    var base = video.getAttribute('data-base') || '';
    var files = { portrait: 'tour-portrait.mp4', '720': 'tour-720.mp4', '1080': 'tour-1080.mp4' };
    var FADE = 0.6; // each file fades in from night blue over its first 0.6 s
    var portrait = window.matchMedia('(max-aspect-ratio: 4/5)');
    var conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection || {};

    var current = '';       // which file is loaded
    var tried = {};
    var started = false;    // a source has been set
    var live = false;       // the film is showing over the poster
    var userPaused = false; // paused with the button
    var inView = true;
    var revealAt = FADE;
    var seekTo = 0;         // where to pick the film up after a change of file
    var frameWatch = false;

    function pick() {
      var w = window.innerWidth;
      var dpr = Math.min(window.devicePixelRatio || 1, 3);
      var slow = /(^|-)(2g|3g)$/.test(conn.effectiveType || '') ||
        (typeof conn.downlink === 'number' && conn.downlink > 0 && conn.downlink < 5);
      // Upright phones get the portrait file. An upright tablet is wide enough that the
      // wide film shows more of each room, and shows it sharper.
      if (portrait.matches) return w >= 700 && !slow ? '1080' : 'portrait';
      return w >= 1100 && w * dpr >= 1400 && !slow ? '1080' : '720';
    }

    function setState(state) {
      hero.setAttribute('data-film', state);
      label.textContent = state === 'playing' ? 'Pause the tour' : 'Play the tour';
      btn.hidden = state === 'off' || state === 'loading';
    }

    function reveal() {
      if (live) return;
      live = true;
      hero.classList.add('is-live');
    }
    function watchForReveal() {
      if (live) return;
      if (video.currentTime >= revealAt && video.readyState >= 2) { reveal(); return; }
      if (video.requestVideoFrameCallback && !frameWatch) {
        frameWatch = true;
        video.requestVideoFrameCallback(function (now, meta) {
          frameWatch = false;
          if (meta.mediaTime >= revealAt) reveal();
          else watchForReveal();
        });
      }
    }

    function canSeekTo(t) {
      var ranges = video.seekable;
      for (var i = 0; i < ranges.length; i++) {
        if (ranges.start(i) <= t && ranges.end(i) >= t) return true;
      }
      return false;
    }

    function load(which, at) {
      current = which;
      tried[which] = true;
      live = false;
      hero.classList.remove('is-live');
      seekTo = at > FADE ? at : 0;
      revealAt = Math.max(FADE, seekTo + 0.05);
      video.muted = true;
      video.defaultMuted = true;
      video.loop = true;
      video.playsInline = true;
      video.src = base + files[which];
      started = true;
    }
    on(video, 'loadedmetadata', function () {
      var at = seekTo;
      seekTo = 0;
      if (!at) return;
      // Carry on from the same moment if the server allows jumping, otherwise start over
      if (at < video.duration - 1 && canSeekTo(at)) video.currentTime = at;
      else revealAt = FADE;
    });

    function play() {
      var attempt;
      try { attempt = video.play(); } catch (err) { needTap(); return; }
      if (attempt && typeof attempt.then === 'function') {
        attempt.then(function () {
          if (!video.paused) setState('playing');
          watchForReveal();
        }).catch(function (err) {
          // iPhones in Low Power Mode and some browsers refuse autoplay: offer a button instead
          if (err && err.name === 'NotAllowedError') needTap();
        });
      } else {
        setState('playing');
      }
    }

    function needTap() {
      userPaused = true;
      setState(live ? 'paused' : 'waiting');
    }

    function sync() {
      if (!started) return;
      if (inView && !userPaused && !doc.hidden) {
        if (video.paused) play();
      } else if (!video.paused) {
        video.pause();
      }
    }

    function begin() {
      userPaused = false;
      if (!started) {
        // On the automatic start the button stays out of the way until the film runs.
        // If the visitor pressed "Play the tour", it stays put so that focus is not lost.
        if (hero.getAttribute('data-film') !== 'waiting') setState('loading');
        load(pick(), 0);
      }
      play();
    }

    on(btn, 'click', function () {
      if (!started || video.paused) {
        begin();
      } else {
        userPaused = true;
        video.pause();
        setState('paused');
      }
    });

    on(video, 'timeupdate', watchForReveal);
    on(video, 'playing', function () { setState('playing'); watchForReveal(); });
    on(video, 'pause', function () {
      if (!started) return;
      // Paused by the browser itself while on screen (to save power, say): offer the button
      if (!userPaused && inView && !doc.hidden) userPaused = true;
      if (userPaused) setState(live ? 'paused' : 'waiting');
    });
    on(video, 'seeked', function () { if (userPaused && started && video.readyState >= 2) reveal(); });
    on(video, 'error', function () {
      // If a file cannot be played, fall back to the 720 file, then to the poster alone
      if (!started) return;
      if (!tried['720']) {
        load('720', 0);
        if (!userPaused) play();
      } else {
        started = false;
        hero.classList.remove('is-live');
        setState('off');
      }
    });

    // Pause when the hero is scrolled out of view, resume when it returns
    if ('IntersectionObserver' in window) {
      new IntersectionObserver(function (entries) {
        var e = entries[entries.length - 1];
        inView = e.isIntersecting && e.intersectionRatio >= 0.15;
        sync();
      }, { threshold: [0, 0.15, 0.3] }).observe(hero);
    }
    on(doc, 'visibilitychange', sync);

    // Phone turned on its side (or a window reshaped): switch between the upright and wide files
    onMediaChange(portrait, function () {
      if (!started) return;
      var next = pick();
      if ((next === 'portrait') === (current === 'portrait')) return;
      var at = video.currentTime || 0;
      tried = {};
      load(next, at);
      if (!userPaused && inView) play();
    });

    onMediaChange(reduceMotion, function () {
      if (reduceMotion.matches && started && !video.paused) {
        userPaused = true;
        video.pause();
        setState('paused');
      }
    });

    // Start as soon as the page is parsed, unless the visitor asked for less motion or less data
    if (reduceMotion.matches || conn.saveData === true) {
      setState('waiting');
    } else {
      begin();
    }
  })();

  /* ------------------------------------------------------------------
     2. Header: transparent over the film, solid once the page scrolls
     ------------------------------------------------------------------ */
  var header = doc.getElementById('site-header');
  (function headerState() {
    var sentinel = doc.querySelector('[data-top-sentinel]');
    if (!header) return;
    if (!sentinel || !('IntersectionObserver' in window)) {
      header.classList.add('is-solid');
      return;
    }
    new IntersectionObserver(function (entries) {
      header.classList.toggle('is-solid', !entries[entries.length - 1].isIntersecting);
    }).observe(sentinel);
  })();

  /* ------------------------------------------------------------------
     3. Phone menu: a panel that opens from the bar
     ------------------------------------------------------------------ */
  (function menu() {
    var toggle = doc.querySelector('[data-menu-toggle]');
    var nav = doc.getElementById('site-nav');
    if (!header || !toggle || !nav) return;
    var toggleLabel = toggle.querySelector('[data-menu-label]');
    var desktop = window.matchMedia('(min-width: 75em)');

    function isOpen() { return header.classList.contains('is-open'); }
    function setOpen(open, returnFocus) {
      header.classList.toggle('is-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      if (toggleLabel) toggleLabel.textContent = open ? 'Close' : 'Menu';
      if (open) {
        var first = nav.querySelector('a');
        if (first) first.focus({ preventScroll: true });
      } else if (returnFocus) {
        toggle.focus({ preventScroll: true });
      }
    }

    on(toggle, 'click', function () { setOpen(!isOpen(), true); });
    on(nav, 'click', function (e) {
      if (e.target.closest && e.target.closest('a')) setOpen(false, false);
    });
    on(doc, 'keydown', function (e) {
      if (e.key === 'Escape' && isOpen()) setOpen(false, true);
    });
    on(doc, 'click', function (e) {
      if (isOpen() && !header.contains(e.target)) setOpen(false, false);
    });
    on(header, 'click', function (e) {
      // a tap on the dimmed page behind the panel
      if (isOpen() && e.target === header) setOpen(false, false);
    });
    on(header, 'focusout', function (e) {
      if (isOpen() && e.relatedTarget && !header.contains(e.relatedTarget)) setOpen(false, false);
    });
    onMediaChange(desktop, function () { if (desktop.matches && isOpen()) setOpen(false, false); });
  })();

  /* ------------------------------------------------------------------
     In-page links glide to their section and move keyboard focus there.
     (Without the script, or with reduced motion, they are plain jumps.)
     ------------------------------------------------------------------ */
  on(doc, 'click', function (e) {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
    var link = e.target.closest ? e.target.closest('a[href^="#"]') : null;
    var id = link ? link.getAttribute('href').slice(1) : '';
    var target = id ? doc.getElementById(id) : null;
    if (!target) return;
    e.preventDefault();
    target.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'start' });
    if (window.history && history.pushState) history.pushState(null, '', '#' + id);
    if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  });

  /* ------------------------------------------------------------------
     4. Sections fade and rise once as they scroll into view.
        Nothing is hidden until the visitor starts to scroll, and only what is
        still below the screen at that moment, so the page is complete at rest.
     ------------------------------------------------------------------ */
  (function revealOnEntry() {
    var items = [].slice.call(doc.querySelectorAll('.reveal'));
    if (!items.length || !('IntersectionObserver' in window) || reduceMotion.matches) return;
    var lastY = window.pageYOffset;

    function arm() {
      var vh = window.innerHeight || root.clientHeight;
      var io = new IntersectionObserver(function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add('is-in');
            io.unobserve(entry.target);
          }
        });
      }, { rootMargin: '0px 0px -6% 0px', threshold: 0.01 });
      items.forEach(function (el) {
        if (el.getBoundingClientRect().top > vh) {
          el.classList.add('is-waiting');
          io.observe(el);
        }
      });
    }

    function onScroll() {
      var y = window.pageYOffset;
      var jumped = Math.abs(y - lastY) > (window.innerHeight || 800) * 0.85;
      lastY = y;
      if (jumped) return; // a jump (restored position, End key, a script): leave everything as it is
      window.removeEventListener('scroll', onScroll);
      arm();
    }
    on(window, 'scroll', onScroll, { passive: true });
  })();

  /* ------------------------------------------------------------------
     5. Gallery: photos open in a viewer (they are plain links without it)
     ------------------------------------------------------------------ */
  (function gallery() {
    var dialog = doc.getElementById('lightbox');
    var links = [].slice.call(doc.querySelectorAll('[data-gallery] a'));
    if (!dialog || typeof dialog.showModal !== 'function' || !links.length) return;

    var stage = dialog.querySelector('[data-lb-stage]');
    var picture = doc.createElement('picture');
    var avif = doc.createElement('source');
    var img = doc.createElement('img');
    avif.type = 'image/avif';
    avif.sizes = '100vw';
    img.className = 'lightbox__img';
    img.sizes = '100vw';
    img.alt = '';
    img.width = 1600;
    img.height = 1067;
    picture.appendChild(avif);
    picture.appendChild(img);
    stage.insertBefore(picture, stage.firstChild);
    var caption = dialog.querySelector('[data-lb-caption]');
    var count = dialog.querySelector('[data-lb-count]');
    var index = 0;
    var opener = null;
    var startX = null;
    var loadTimer = 0;

    function srcset(stem, ext) {
      return [800, 1600, 2400].map(function (w) { return stem + '-' + w + '.' + ext + ' ' + w + 'w'; }).join(', ');
    }
    function show(i) {
      index = (i + links.length) % links.length;
      var link = links[index];
      var thumb = link.querySelector('img');
      var stem = link.getAttribute('data-stem');
      img.classList.add('is-loading');
      avif.srcset = srcset(stem, 'avif');
      img.srcset = srcset(stem, 'jpg');
      img.src = link.href;
      img.alt = thumb ? thumb.alt : '';
      img.width = thumb ? thumb.getAttribute('width') : 1600;
      img.height = thumb ? thumb.getAttribute('height') : 1067;
      caption.textContent = link.getAttribute('data-caption') || '';
      count.textContent = (index + 1) + ' / ' + links.length;
      clearTimeout(loadTimer);
      loadTimer = setTimeout(shown, 4000); // never leave the photo hidden if no load event arrives
    }
    function shown() {
      clearTimeout(loadTimer);
      img.classList.remove('is-loading');
    }
    on(img, 'load', shown);
    on(img, 'error', shown);

    links.forEach(function (link, i) {
      on(link, 'click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
        e.preventDefault();
        opener = link;
        show(i);
        root.classList.add('is-locked');
        dialog.showModal();
      });
    });

    on(dialog.querySelector('[data-lb-close]'), 'click', function () { dialog.close(); });
    on(dialog.querySelector('[data-lb-prev]'), 'click', function () { show(index - 1); });
    on(dialog.querySelector('[data-lb-next]'), 'click', function () { show(index + 1); });
    on(dialog, 'keydown', function (e) {
      if (e.key === 'ArrowLeft') show(index - 1);
      if (e.key === 'ArrowRight') show(index + 1);
    });
    on(dialog, 'click', function (e) {
      // a click on the dark area around the photo closes the viewer
      if (e.target === dialog || e.target === stage) dialog.close();
    });
    on(dialog, 'touchstart', function (e) { startX = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
    on(dialog, 'touchend', function (e) {
      if (startX === null) return;
      var dx = e.changedTouches[0].clientX - startX;
      startX = null;
      if (Math.abs(dx) > 48) show(index + (dx < 0 ? 1 : -1));
    }, { passive: true });
    on(dialog, 'close', function () {
      root.classList.remove('is-locked');
      if (opener) opener.focus({ preventScroll: true });
    });
  })();
})();
