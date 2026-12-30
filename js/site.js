/* Swannanoa Sanctuary at Hope Views: homepage behavior.
   Plain JavaScript, no dependencies. Everything on the page is readable without it. */
(function () {
  'use strict';

  var doc = document;
  var root = doc.documentElement;
  var reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

  // The page head falls back to the no-script layout if this file is slow or missing. It is here now.
  if (window.hvBoot) clearTimeout(window.hvBoot);
  root.classList.add('js');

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
    var poster = hero.querySelector('.hero__poster');
    if (!video || !btn || typeof video.play !== 'function') return;

    var base = video.getAttribute('data-base') || '';
    var files = { portrait: 'tour-portrait.mp4', tablet: 'tour-tablet.mp4', '720': 'tour-720.mp4' };
    // The 1080p film comes in two modern encodings, each half the size of an H.264 file.
    // The browser is asked which one it plays well. With no good answer the 720p file is used.
    var HD = [
      { file: 'tour-1080-av1.mp4', type: 'video/mp4; codecs="av01.0.08M.08"' },
      { file: 'tour-1080-hevc.mp4', type: 'video/mp4; codecs="hvc1.1.6.L120.90"' }
    ];
    // Safari, and every browser on an iPhone or iPad, only plays an .mp4 from a server that hands it out in byte
    // ranges. Many hosts send the whole file instead, and there the film would never start. Beside each .mp4 lies the
    // same film as a playlist of short pieces (HLS), which Apple devices play from any server. Others get the .mp4.
    var pieces = video.hasAttribute('data-pieces') && /^Apple/.test(navigator.vendor || '') &&
      !!video.canPlayType('application/vnd.apple.mpegurl');
    var FADE = 0.6; // each file fades in from night blue over its first 0.6 s
    // The same two questions the poster's <source media> rules ask, so the film and the photo always match
    var upright = window.matchMedia('(orientation: portrait)');
    var phone = window.matchMedia('(orientation: portrait) and (max-width: 600px)');
    var conn = navigator.connection || navigator.mozConnection || navigator.webkitConnection || {};
    var canWatch = 'IntersectionObserver' in window;

    var current = '';       // which file is loaded
    var currentShape = '';  // and for which shape of screen
    var tried = {};
    var started = false;    // a source has been set
    var live = false;       // the film is showing over the poster
    var userPaused = false; // paused with the button
    var auto = false;       // the film may start by itself
    var inView = !canWatch; // with an observer, wait for its first report
    var posterReady = !poster || poster.complete;
    var labeled = false;    // the control shows its words
    var revealAt = FADE;
    var seekTo = 0;         // where to pick the film up after a change of file
    var frameWatch = false;
    var ran = false;        // this file has shown a picture
    var hd = '';            // the 1080p file this browser plays well, if any
    var hdKnown = false;    // the browser has answered (the film waits for this, briefly)

    // Three shapes of film: upright phone, upright tablet, landscape
    function shape() {
      if (!upright.matches) return 'wide';
      return phone.matches ? 'portrait' : 'tablet';
    }
    function pick() {
      var s = shape();
      if (s !== 'wide') return s;
      var slow = conn.saveData === true || /(^|-)(2g|3g)$/.test(conn.effectiveType || '') ||
        (typeof conn.downlink === 'number' && conn.downlink > 0 && conn.downlink < 5);
      // 1080p where the screen has the pixels for it (a landscape iPad does), the connection is not slow
      // and the browser plays one of the two 1080p files
      return hd && window.innerWidth * (window.devicePixelRatio || 1) >= 1600 && !slow ? '1080' : '720';
    }

    function setState(state) {
      // Once a tap has been needed, the control keeps its words and its place: "Play the tour" / "Pause the tour"
      if (state === 'waiting') labeled = true;
      hero.classList.toggle('has-film-label', labeled);
      hero.setAttribute('data-film', state);
      label.textContent = state === 'playing' ? 'Pause the tour' : 'Play the tour';
      btn.hidden = state === 'off' || state === 'loading';
    }

    function reveal() {
      if (live) return;
      live = ran = true;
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
      currentShape = shape();
      tried[which] = true;
      live = ran = false;
      hero.classList.remove('is-live');
      seekTo = at > FADE ? at : 0;
      revealAt = Math.max(FADE, seekTo + 0.05);
      video.muted = true;
      video.defaultMuted = true;
      video.loop = true;
      video.playsInline = true;
      var file = which === '1080' ? hd : files[which];
      video.src = base + (pieces ? file.replace('.mp4', '.m3u8') : file);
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

    // The film starts by itself only when the opening is on screen and its photo has arrived.
    // A page opened further down (a link to a section, a restored scroll position) does not fetch it,
    // and on a slow connection the photo is not left waiting behind the film.
    function autoStart() {
      if (started || !auto || userPaused || !inView || !posterReady || !hdKnown || doc.hidden) return;
      begin();
    }

    // Which 1080p file, if any? Hardware decoding is preferred (kind to batteries), then software.
    (function askBrowser() {
      function answer(file) {
        if (hdKnown) return;
        hd = file || '';
        hdKnown = true;
        autoStart();
      }
      var caps = navigator.mediaCapabilities;
      if (!caps || typeof caps.decodingInfo !== 'function' || typeof Promise !== 'function') {
        // Older Safari cannot be asked in detail, but says plainly when it plays HEVC
        var says = '';
        try { says = video.canPlayType(HD[1].type); } catch (err) { says = ''; }
        answer(says === 'probably' ? HD[1].file : '');
        return;
      }
      var asked = HD.map(function (h) {
        try {
          return caps.decodingInfo({
            type: 'file',
            video: { contentType: h.type, width: 1920, height: 1080, bitrate: 1700000, framerate: 24 }
          }).then(function (info) { return info; }, function () { return null; });
        } catch (err) {
          return Promise.resolve(null);
        }
      });
      Promise.all(asked).then(function (info) {
        if (pieces) info[0] = null; // the AV1 film is not cut into pieces: Apple devices all play the HEVC one
        function good(i, efficient) {
          return !!info[i] && info[i].supported && info[i].smooth && (!efficient || info[i].powerEfficient);
        }
        answer(good(0, true) ? HD[0].file : good(1, true) ? HD[1].file :
          good(0, false) ? HD[0].file : good(1, false) ? HD[1].file : '');
      });
      setTimeout(function () { answer(''); }, 800); // no answer in time: carry on with 720p
    })();
    if (!posterReady) {
      var photoIn = function () {
        if (posterReady) return;
        posterReady = true;
        autoStart();
      };
      on(poster, 'load', photoIn);
      on(poster, 'error', photoIn);
      setTimeout(photoIn, 2500);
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
      // If the pieces cannot be played, try whole files. If a file cannot be played, fall back to the 720 file,
      // then to the poster alone
      if (!started) return;
      if (pieces) {
        pieces = false;
        load(current, 0);
        if (!userPaused) play();
      } else if (!tried['720']) {
        load('720', 0);
        if (!userPaused) play();
      } else {
        started = false;
        hero.classList.remove('is-live');
        setState('off');
      }
    });

    // Safety net. The film is dark at its start and its end, and a player that stops there instead of starting over
    // (some do with the pieces, although "loop" is set) would leave a dark opening. So the photo comes back within a
    // second or two, and if the film still does not move, it is loaded again.
    (function neverDark() {
      var before = -1, still = 0;
      setInterval(function () {
        var t = video.currentTime;
        var dark = t < FADE || video.duration - t < FADE;
        still = ran && dark && t === before && inView && !userPaused && !doc.hidden ? still + 1 : 0;
        before = t;
        if (still === 1) {
          live = false;
          revealAt = FADE;
          hero.classList.remove('is-live');
        } else if (still === 4) {
          still = 0;
          load(current, 0);
          play();
        }
      }, 1000);
    })();

    // Pause when the hero is scrolled out of view, resume when it returns
    if (canWatch) {
      new IntersectionObserver(function (entries) {
        var e = entries[entries.length - 1];
        inView = e.isIntersecting && e.intersectionRatio >= 0.15;
        if (started) sync();
        else autoStart();
      }, { threshold: [0, 0.15, 0.3] }).observe(hero);
    }
    on(doc, 'visibilitychange', function () {
      if (started) sync();
      else autoStart();
    });

    // Phone or tablet turned on its side (or a window reshaped): switch to the film cut for the new shape
    function reshape() {
      if (!started || shape() === currentShape) return;
      var at = video.currentTime || 0;
      tried = {};
      load(pick(), at);
      if (!userPaused && inView) play();
    }
    onMediaChange(upright, reshape);
    onMediaChange(phone, reshape);

    onMediaChange(reduceMotion, function () {
      if (!reduceMotion.matches) return;
      auto = false;
      if (started && !video.paused) {
        userPaused = true;
        video.pause();
        setState('paused');
      } else if (!started) {
        setState('waiting');
      }
    });

    // Start as soon as the page is parsed, unless the visitor asked for less motion or less data
    if (reduceMotion.matches || conn.saveData === true) {
      setState('waiting');
    } else {
      auto = true;
      autoStart(); // without an observer this starts now; with one, its first report does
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
      // If the panel closes while focus is on one of its links, focus goes back to the button
      var focusInside = !open && nav.contains(doc.activeElement);
      header.classList.toggle('is-open', open);
      // While the panel is open the page behind it does not scroll (the panel scrolls inside itself)
      root.classList.toggle('is-menu-open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
      if (toggleLabel) toggleLabel.textContent = open ? 'Close' : 'Menu';
      if (open) {
        var first = nav.querySelector('a');
        if (first) first.focus({ preventScroll: true });
      } else if (returnFocus || (focusInside && !desktop.matches)) {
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
      if (isOpen() && !header.contains(e.target)) setOpen(false, doc.activeElement === doc.body);
    });
    on(header, 'click', function (e) {
      // a tap on the dimmed page behind the panel: close, and hand focus back to the button
      if (isOpen() && e.target === header) setOpen(false, true);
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
    // The address changes before the page moves, so the browser files the old position with the old entry
    // and Back returns to it. (With reduced motion the jump is instant, and the other order loses the place.)
    if (window.history && history.pushState) history.pushState(null, '', '#' + id);
    target.scrollIntoView({ behavior: reduceMotion.matches ? 'auto' : 'smooth', block: 'start' });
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
     5. Photo viewer: every photo on the page opens in it.
        (Without the script each photo is a plain link to its large file.)
     ------------------------------------------------------------------ */
  (function viewer() {
    var dialog = doc.getElementById('lightbox');
    var links = [].slice.call(doc.querySelectorAll('a[data-stem]'));
    if (!dialog || typeof dialog.showModal !== 'function' || !links.length) return;

    var stage = dialog.querySelector('[data-lb-stage]');
    var caption = dialog.querySelector('[data-lb-caption]');
    var count = dialog.querySelector('[data-lb-count]');
    var status = dialog.querySelector('[data-lb-status]');
    var zoomBtn = dialog.querySelector('[data-lb-zoom]');
    var closeBtn = dialog.querySelector('[data-lb-close]');
    var albumBox = dialog.querySelector('[data-lb-album]');
    var albumTitle = dialog.querySelector('[data-lb-title]');
    var albumText = dialog.querySelector('[data-lb-text]');
    var albumThumbs = dialog.querySelector('[data-lb-thumbs]');
    var set = links;      // the photos the viewer steps through: one room's, or every photo outside the rooms
    var thumbs = [];
    var albumName = '';   // said once to a screen reader when a room opens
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
    var index = 0;
    var opener = null;
    var touch = null;     // where a one-finger touch began
    var ratio = 1.5;      // width over height of the photo on show
    var zoomed = false;
    var loadTimer = 0;

    function srcset(stem, ext) {
      return [800, 1600, 2400].map(function (w) { return stem + '-' + w + '.' + ext + ' ' + w + 'w'; }).join(', ');
    }
    function setSizes(value) {
      avif.sizes = value;
      img.sizes = value;
    }

    // On an upright screen a wide photo can only fill the width. It may then be enlarged to the full height
    // of the stage and moved sideways. This is worth offering when it makes the photo at least a quarter larger.
    function zoomRoom() {
      return stage.clientHeight * ratio > stage.clientWidth * 1.25;
    }
    function setZoom(want) {
      zoomed = !!want && zoomRoom();
      stage.classList.toggle('is-zoomed', zoomed);
      if (zoomBtn) zoomBtn.setAttribute('aria-pressed', zoomed ? 'true' : 'false');
      if (zoomed) {
        var full = Math.round(stage.clientHeight * ratio);
        setSizes(full + 'px'); // the larger file, if this screen has the pixels for it
        stage.scrollLeft = (full - stage.clientWidth) / 2;
      } else {
        setSizes('100vw');
        stage.scrollLeft = 0;
      }
    }
    function fit() {
      var room = zoomRoom();
      dialog.classList.toggle('can-zoom', room);
      if (zoomBtn) {
        if (!room && doc.activeElement === zoomBtn) closeBtn.focus();
        zoomBtn.hidden = !room;
      }
      if (zoomed) setZoom(room);
    }

    function show(i) {
      index = (i + set.length) % set.length;
      var link = set[index];
      var thumb = link.querySelector('img');
      var stem = link.getAttribute('data-stem');
      var w = thumb ? +thumb.getAttribute('width') || 1600 : 1600;
      var h = thumb ? +thumb.getAttribute('height') || 1067 : 1067;
      var text = link.getAttribute('data-caption') || '';
      setZoom(false);
      ratio = w / h;
      img.classList.add('is-loading');
      avif.srcset = srcset(stem, 'avif');
      img.srcset = srcset(stem, 'jpg');
      img.src = link.href;
      img.alt = thumb ? thumb.alt : '';
      img.width = w;
      img.height = h;
      caption.textContent = text;
      count.textContent = (index + 1) + ' / ' + set.length;
      thumbs.forEach(function (b, n) {
        if (n === index) b.setAttribute('aria-current', 'true');
        else b.removeAttribute('aria-current');
      });
      // What a screen reader hears when the viewer opens and each time the photo changes
      if (status) status.textContent = (albumName ? albumName + '. ' : '') + 'Photo ' + (index + 1) + ' of ' + set.length + (text ? '. ' + text : '') + '.';
      albumName = '';
      fit();
      clearTimeout(loadTimer);
      loadTimer = setTimeout(shown, 4000); // never leave the photo hidden if no load event arrives
    }
    function shown() {
      clearTimeout(loadTimer);
      img.classList.remove('is-loading');
    }
    on(img, 'load', shown);
    on(img, 'error', shown);

    // A photo inside a room card opens that room: its name, its text and all of its photos.
    // Any other photo opens with the rest of the photos that stand on their own.
    function pick(link) {
      var box = link.closest ? link.closest('[data-album]') : null;
      var text = box && box.querySelector('[data-album-text]');
      set = box ? [].slice.call(box.querySelectorAll('a[data-stem]'))
        : links.filter(function (l) { return !(l.closest && l.closest('[data-album]')); });
      if (set.indexOf(link) < 0) set = links;
      albumName = box ? box.getAttribute('data-album') || '' : '';
      dialog.classList.toggle('has-album', !!box);
      thumbs = [];
      if (albumBox && albumTitle && albumText && albumThumbs) {
        albumBox.hidden = !box;
        albumTitle.textContent = albumName;
        albumText.textContent = text ? text.textContent : '';
        albumThumbs.textContent = '';
        if (box) {
          set.forEach(function (l, n) {
            var b = doc.createElement('button');
            var im = doc.createElement('img');
            b.type = 'button';
            b.className = 'lightbox__thumb';
            b.setAttribute('aria-label', 'Photo ' + (n + 1) + ': ' + (l.getAttribute('data-caption') || ''));
            im.alt = '';
            im.loading = 'lazy';
            im.decoding = 'async';
            var pic = doc.createElement('picture');
            var src = doc.createElement('source');
            src.type = 'image/avif';
            src.srcset = l.getAttribute('data-stem') + '-800.avif';
            im.src = l.getAttribute('data-stem') + '-800.jpg';
            pic.appendChild(src);
            pic.appendChild(im);
            b.appendChild(pic);
            on(b, 'click', function () { show(n); });
            albumThumbs.appendChild(b);
            thumbs.push(b);
          });
        }
      }
      return set.indexOf(link);
    }

    links.forEach(function (link) {
      on(link, 'click', function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
        e.preventDefault();
        opener = link;
        show(pick(link));
        root.classList.add('is-locked');
        dialog.showModal();
        fit(); // the stage has its size only now
        closeBtn.focus();
      });
    });

    on(closeBtn, 'click', function () { dialog.close(); });
    on(dialog.querySelector('[data-lb-prev]'), 'click', function () { show(index - 1); });
    on(dialog.querySelector('[data-lb-next]'), 'click', function () { show(index + 1); });
    on(zoomBtn, 'click', function () { setZoom(!zoomed); });
    on(img, 'click', function () { if (zoomed || zoomRoom()) setZoom(!zoomed); });
    on(dialog, 'keydown', function (e) {
      if (e.key === 'ArrowLeft') show(index - 1);
      if (e.key === 'ArrowRight') show(index + 1);
    });
    on(dialog, 'click', function (e) {
      // a click on the dark area around the photo closes the viewer
      if (e.target === dialog || e.target === stage) dialog.close();
    });

    // A swipe changes the photo only when it is clearly sideways and made with one finger.
    // A mostly vertical drag, a pinch, or a drag across an enlarged photo does not.
    on(dialog, 'touchstart', function (e) {
      touch = e.touches.length === 1 ? { x: e.touches[0].clientX, y: e.touches[0].clientY } : null;
    }, { passive: true });
    on(dialog, 'touchmove', function (e) { if (e.touches.length > 1) touch = null; }, { passive: true });
    on(dialog, 'touchcancel', function () { touch = null; }, { passive: true });
    on(dialog, 'touchend', function (e) {
      if (!touch) return;
      var dx = e.changedTouches[0].clientX - touch.x;
      var dy = e.changedTouches[0].clientY - touch.y;
      touch = null;
      if (zoomed || (window.visualViewport && window.visualViewport.scale > 1.01)) return;
      if (Math.abs(dx) > 48 && Math.abs(dx) > 1.5 * Math.abs(dy)) show(index + (dx < 0 ? 1 : -1));
    }, { passive: true });

    on(window, 'resize', function () { if (dialog.open) fit(); });
    on(dialog, 'close', function () {
      root.classList.remove('is-locked');
      setZoom(false);
      if (opener) opener.focus({ preventScroll: true });
    });

    // A photo taller than the free part of the window (a large photo in a short laptop window) cannot be wholly
    // in view. When it gets keyboard focus it is lined up under the header, never behind it.
    on(doc, 'focusin', function (e) {
      var link = e.target;
      if (links.indexOf(link) < 0 || !window.requestAnimationFrame) return;
      requestAnimationFrame(function () {
        var byKeyboard = true;
        try { byKeyboard = link.matches(':focus-visible'); } catch (err) { /* an older browser: treat every focus alike */ }
        if (doc.activeElement !== link || !byKeyboard) return;
        var top = (header ? header.getBoundingClientRect().bottom : 0) + 12;
        var box = link.getBoundingClientRect();
        if (box.height > window.innerHeight - top - 16 && Math.abs(box.top - top) > 1) {
          window.scrollBy({ top: box.top - top, behavior: 'instant' });
        }
      });
    });
  })();

  /* ------------------------------------------------------------------
     6. Lists that fold on phones. In the HTML every amenity group is open, so the page reads in full
        without the script. On a phone the script closes them into rows that open on a tap.
     ------------------------------------------------------------------ */
  (function folds() {
    var groups = [].slice.call(doc.querySelectorAll('[data-fold-on-phones] details'));
    if (groups.length) {
      var phone = window.matchMedia('(max-width: 39.99em)');
      var apply = function () {
        groups.forEach(function (group) {
          var name = group.querySelector('summary');
          group.open = !phone.matches;
          // Wider than a phone the lists stay open and their names are not buttons
          if (phone.matches) name.removeAttribute('tabindex');
          else name.setAttribute('tabindex', '-1');
        });
      };
      groups.forEach(function (group) {
        on(group.querySelector('summary'), 'click', function (e) { if (!phone.matches) e.preventDefault(); });
      });
      apply();
      onMediaChange(phone, apply);
    }
    // On paper every list and every answer is open
    on(window, 'beforeprint', function () {
      [].forEach.call(doc.querySelectorAll('details'), function (d) { d.open = true; });
    });
  })();

  /* ------------------------------------------------------------------
     7. A row that scrolls sideways (the reviews on phones) can be reached and moved with the keyboard
     ------------------------------------------------------------------ */
  (function scrollRows() {
    var rows = [].slice.call(doc.querySelectorAll('[data-scroll-row]'));
    if (!rows.length) return;
    function check() {
      rows.forEach(function (row) {
        if (row.scrollWidth > row.clientWidth + 1) {
          row.setAttribute('tabindex', '0');
          row.setAttribute('role', 'group');
          row.setAttribute('aria-label', row.getAttribute('data-scroll-row'));
        } else {
          row.removeAttribute('tabindex');
          row.removeAttribute('role');
          row.removeAttribute('aria-label');
        }
      });
    }
    check();
    on(window, 'resize', check);
    on(window, 'load', check);
  })();

  /* ------------------------------------------------------------------
     8. The row of Top 10 lists: arrow buttons for a mouse. The row also scrolls by finger, trackpad and arrow keys
     ------------------------------------------------------------------ */
  (function rail() {
    var row = doc.querySelector('[data-rail-row]');
    var arrows = doc.querySelector('.tt-arrows');
    if (!row || !arrows) return;
    var buttons = [].slice.call(arrows.querySelectorAll('[data-rail]'));
    function ends() {
      var last = row.scrollWidth - row.clientWidth - 8;
      buttons.forEach(function (b) { b.disabled = b.getAttribute('data-rail') < 0 ? row.scrollLeft < 8 : row.scrollLeft > last; });
    }
    buttons.forEach(function (b) {
      on(b, 'click', function () {
        var still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        row.scrollBy({ left: b.getAttribute('data-rail') * row.clientWidth * .75, behavior: still ? 'auto' : 'smooth' });
      });
    });
    on(row, 'scroll', ends, { passive: true });
    on(window, 'resize', ends);
    arrows.hidden = false;
    ends();
  })();
})();
