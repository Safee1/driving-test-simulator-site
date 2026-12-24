/* ==========================================================================
   Driving Test Simulator: home.js
   Homepage only. The page is complete without it; this adds the marking-sheet
   demo, the read-aloud button, the map ring, the night pointer light, the
   wiper's double sweep and the bay park. Stores nothing, sends nothing.
   ========================================================================== */

(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var mq = function (q) { return window.matchMedia(q).matches; };
  var still = mq('(prefers-reduced-motion: reduce)');

  /* --- Marking sheet demo -------------------------------------------------
     Result rule matches the app (dl25_form_state.dart, isPass): no serious,
     no dangerous, and 15 driving faults or fewer. */

  function initSheet() {
    var body = document.querySelector('#marks tbody');
    if (!body) return;

    var items = ['Eyesight test', 'Angle start', 'Normal stop', 'Hill start', 'Designated stop',
      'Reverse park (road)', 'Forward park', 'Controlled stop'];
    var kinds = { d: 'driving fault', s: 'serious fault', x: 'dangerous fault' };
    var LIMIT = 15;
    /* pencil: four slanted tally strokes; and a rough ring for serious/dangerous */
    var strokes = ['M11 36C12 28 14 19 17 11', 'M19 37C20 28 22 20 25 12', 'M27 36C28 27 30 19 33 10', 'M35 38C36 28 38 20 41 12'];
    var ring = 'M33 9C20 3 6 13 8 26 10 40 30 44 38 33 45 22 36 9 22 8';
    var state = {};
    var history = [];
    var timer;

    function paths(k) {
      return '<svg viewBox="0 0 48 48" aria-hidden="true">' + (k === 'd' ? strokes : [ring]).map(function (d) {
        return '<path pathLength="1" d="' + d + '"/>';
      }).join('') + '</svg>';
    }

    items.forEach(function (name, i) {
      var tr = document.createElement('tr');
      tr.innerHTML = '<th scope="row">' + name + '</th>' + ['d', 's', 'x'].map(function (k) {
        return '<td><button type="button" class="tick ' + k + '" data-key="' + i + k + '">' +
          '<span class="num" aria-hidden="true"></span>' +
          (k === 'd' ? '' : '<span aria-hidden="true">' + (k === 's' ? 'S' : 'D') + '</span>') + paths(k) + '</button></td>';
      }).join('');
      body.appendChild(tr);
    });

    function paint(btn) {
      var key = btn.dataset.key;
      var k = key.slice(-1);
      var n = state[key] || 0;
      var name = items[parseInt(key, 10)];
      var ps = btn.querySelectorAll('path');
      for (var i = 0; i < ps.length; i++) ps[i].classList.toggle('on', n > i && n < 5);
      if (k === 'd') {
        btn.querySelector('.num').textContent = n > 4 ? n : '';
        btn.setAttribute('aria-label', name + ', driving fault, ' + n + (n === 1 ? ' mark' : ' marks') + ', add one');
      } else {
        btn.setAttribute('aria-pressed', n ? 'true' : 'false');
        btn.setAttribute('aria-label', name + ', ' + kinds[k]);
      }
    }

    function total(k) {
      return Object.keys(state).reduce(function (sum, key) { return key.slice(-1) === k ? sum + state[key] : sum; }, 0);
    }

    function tally() {
      var d = total('d'), s = total('s'), x = total('x');
      $('t-d').textContent = d;
      $('t-s').textContent = s;
      $('t-x').textContent = x;
      $('marks-undo').disabled = !history.length;
      $('marks-clear').disabled = !(d + s + x);
      clearTimeout(timer);
      timer = setTimeout(function () {
        $('marks-result').textContent = !(d + s + x) ? 'No marks yet.'
          : (d <= LIMIT && !s && !x) ? 'Demo result: Passed' : 'Demo result: Did not pass';
      }, 400);
    }

    var buttons = body.querySelectorAll('.tick');
    Array.prototype.forEach.call(buttons, paint);
    /* only now is the clipboard worth showing in place of the screenshot */
    document.documentElement.classList.add('has-sheet');

    body.addEventListener('click', function (ev) {
      var btn = ev.target.closest('.tick');
      if (!btn) return;
      var key = btn.dataset.key;
      history.push(Object.assign({}, state));
      state[key] = key.slice(-1) === 'd' ? (state[key] || 0) + 1 : (state[key] ? 0 : 1);
      paint(btn);
      tally();
    });

    function restore(next, focusBack) {
      state = next;
      Array.prototype.forEach.call(buttons, paint);
      tally();
      if (document.activeElement === document.body || document.activeElement.disabled) focusBack.focus();
    }
    $('marks-undo').addEventListener('click', function () { if (history.length) restore(history.pop(), buttons[0]); });
    $('marks-clear').addEventListener('click', function () { history = []; restore({}, buttons[0]); });
  }

  /* --- Read the four prompts aloud, on the device's own British voice ------ */

  function initReadAloud() {
    var host = $('read-aloud');
    var synth = window.speechSynthesis;
    if (!host || !synth || !window.SpeechSynthesisUtterance) return;
    var cues = document.querySelectorAll('.cue');
    var button;
    var on = false;

    function voice() {
      return synth.getVoices().filter(function (v) { return v.localService === true && /^en[-_]GB/i.test(v.lang); })[0];
    }
    function mark(i) {
      Array.prototype.forEach.call(cues, function (c, j) { c.classList.toggle('is-spoken', i === j); });
    }
    function stop() {
      on = false;
      synth.cancel();
      mark(-1);
      if (button) button.textContent = 'Read these aloud';
    }
    function say(i) {
      if (!on) return;
      if (i >= cues.length) { stop(); return; }
      var u = new SpeechSynthesisUtterance(cues[i].querySelector('q').textContent);
      u.voice = voice();
      u.lang = 'en-GB';
      u.onstart = function () { if (on) mark(i); };
      u.onend = function () { if (on) setTimeout(function () { say(i + 1); }, 500); };
      u.onerror = stop;
      synth.speak(u);
    }
    function build() {
      if (button || !voice()) return;
      button = document.createElement('button');
      button.type = 'button';
      button.className = 'btn';
      button.textContent = 'Read these aloud';
      button.addEventListener('click', function () {
        if (on) { stop(); return; }
        on = true;
        button.textContent = 'Stop';
        say(0);
      });
      var p = document.createElement('p');
      p.textContent = 'Uses your device’s voice, not the app’s.';
      host.appendChild(button);
      host.appendChild(p);
    }
    build();
    if (synth.addEventListener) synth.addEventListener('voiceschanged', build);
    window.addEventListener('pagehide', stop);
  }

  /* --- Cat's eyes: ring the stud for the centre being pointed at ----------- */

  function initMap() {
    var ring = document.querySelector('.eye-ring');
    if (!ring) return;
    var spots = {};
    function show(p) {
      ring.classList.toggle('on', !!p);
      if (p) { ring.setAttribute('cx', p.x); ring.setAttribute('cy', p.y); }
    }
    document.addEventListener('centrehover', function (ev) { show(ev.detail); });
    document.addEventListener('centresready', function (ev) {
      ev.detail.forEach(function (c) { spots['/test-centres/' + c[0] + '.html'] = { x: c[3], y: c[4] }; });
    });
    var links = document.querySelectorAll('.centres a');
    Array.prototype.forEach.call(links, function (a) {
      ['mouseenter', 'focus'].forEach(function (e) { a.addEventListener(e, function () { show(spots[a.getAttribute('href')]); }); });
      ['mouseleave', 'blur'].forEach(function (e) { a.addEventListener(e, function () { show(null); }); });
    });
  }

  /* --- Night: the headlight follows a mouse across the reflective sign ----- */

  function initHeadlight() {
    var sign = document.querySelector('.mapsign');
    if (!sign || still || !mq('(prefers-color-scheme: dark)') || !mq('(pointer: fine)')) return;
    var queued = false, x = 0, y = 0;
    sign.addEventListener('pointermove', function (ev) {
      x = ev.clientX; y = ev.clientY;
      if (queued) return;
      queued = true;
      requestAnimationFrame(function () {
        queued = false;
        var r = sign.getBoundingClientRect();
        sign.style.setProperty('--hx', (x - r.left - r.width / 2).toFixed(0) + 'px');
        sign.style.setProperty('--hy', (y - r.top - r.height / 2).toFixed(0) + 'px');
      });
    });
  }

  /* --- Hero junction: if it starts off screen, the car waits to be seen ---- */

  function initJunction() {
    var map = document.querySelector('.junction-map');
    if (!map || still || !('IntersectionObserver' in window)) return;
    var first = true;
    var io = new IntersectionObserver(function (entries) {
      var seen = entries[entries.length - 1].isIntersecting;
      if (first && !seen) map.classList.add('waiting');
      if (seen) { io.disconnect(); map.classList.remove('waiting'); }
      first = false;
    }, { threshold: .6 });
    io.observe(map);
  }

  /* --- Windscreen: from the first screen to the last, the wiper makes both sweeps */

  function initWiper() {
    var box = document.querySelector('.cockpit');
    if (!box) return;
    var ids = ['view-practice', 'view-mock', 'view-coach'];
    var last = ids.indexOf((box.querySelector('input:checked') || {}).id);
    box.addEventListener('change', function (ev) {
      var now = ids.indexOf(ev.target.id);
      box.classList.toggle('both-ways', Math.abs(now - last) === 2);
      last = now;
    });
  }

  /* --- Bay park ------------------------------------------------------------ */

  function initPark() {
    var car = document.querySelector('.bay-car');
    if (!car || still || !('IntersectionObserver' in window)) return;
    var io = new IntersectionObserver(function (entries) {
      if (!entries[0].isIntersecting) return;
      io.disconnect();
      car.classList.remove('waiting');
      car.classList.add('parking');
    }, { threshold: .55 });
    car.classList.add('waiting');
    io.observe(document.querySelector('.bays'));
  }

  initSheet();
  initReadAloud();
  initMap();
  initHeadlight();
  initJunction();
  initWiper();
  initPark();
})();
