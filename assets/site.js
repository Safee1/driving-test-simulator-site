/* ==========================================================================
   Driving Test Simulator — site.js
   Every page: consent-gated analytics, FAQ + CTA instrumentation, centre search.

   Nothing Google-owned loads until the visitor presses Accept. The inline
   <head> snippet on every page has already set Consent Mode v2 to denied,
   so even a mis-ordered load cannot write a cookie first.
   ========================================================================== */

(function () {
  'use strict';

  /* ---------------------------------------------------------------------
     Measurement IDs — the owner supplies the real values.
     While these still contain X placeholders NOTHING is injected, even on
     Accept, and a single console warning explains why.
     --------------------------------------------------------------------- */
  var GA4_ID = 'G-XXXXXXXXXX';
  var ADS_ID = 'AW-XXXXXXXXXX';
  var ADS_LABEL = 'XXXXXXXX';

  var STORAGE_KEY = 'dts-consent';
  var CONSENT_VERSION = 1;

  var warned = false;
  var loaded = false;

  function isPlaceholder(id) {
    return !id || /X{4,}/.test(id);
  }

  function idsAreReal() {
    return !isPlaceholder(GA4_ID) && !isPlaceholder(ADS_ID) && !isPlaceholder(ADS_LABEL);
  }

  function warnOnce() {
    if (warned) return;
    warned = true;
    // eslint-disable-next-line no-console
    console.warn(
      '[Driving Test Simulator] Analytics consent was granted, but the GA4 / ' +
      'Google Ads IDs in assets/site.js are still placeholders ' +
      '(GA4_ID="' + GA4_ID + '", ADS_ID="' + ADS_ID + '", ADS_LABEL="' + ADS_LABEL + '"). ' +
      'No Google tag has been loaded and no cookies have been set. Replace the ' +
      'three constants at the top of assets/site.js to switch measurement on.'
    );
  }

  /* gtag() is defined by the inline <head> snippet. Guard anyway so this
     file is safe if that snippet is ever missing. */
  function gtag() {
    window.dataLayer = window.dataLayer || [];
    window.dataLayer.push(arguments);
  }

  /* ---------------------------------------------------------------------
     Stored choice
     --------------------------------------------------------------------- */

  function readConsent() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      if (!parsed || parsed.v !== CONSENT_VERSION) return null;
      if (typeof parsed.analytics !== 'boolean' || typeof parsed.ads !== 'boolean') return null;
      return parsed;
    } catch (e) {
      return null;
    }
  }

  function writeConsent(analytics, ads) {
    var record = {
      v: CONSENT_VERSION,
      analytics: !!analytics,
      ads: !!ads,
      ts: new Date().toISOString()
    };
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(record));
    } catch (e) { /* private mode — the choice simply won't persist */ }
    return record;
  }

  function clearConsent() {
    try { window.localStorage.removeItem(STORAGE_KEY); } catch (e) {}
  }

  function hasConsent() {
    var c = readConsent();
    return !!(c && c.analytics);
  }

  /* ---------------------------------------------------------------------
     Tag loading
     --------------------------------------------------------------------- */

  function loadGoogleTags() {
    if (loaded) return;

    if (!idsAreReal()) {
      warnOnce();
      return;               // placeholder guard — nothing injected
    }

    loaded = true;

    var s = document.createElement('script');
    s.async = true;
    s.src = 'https://www.googletagmanager.com/gtag/js?id=' + encodeURIComponent(GA4_ID);
    document.head.appendChild(s);

    gtag('js', new Date());
    gtag('config', GA4_ID, { anonymize_ip: true });
    gtag('config', ADS_ID);
  }

  function grant() {
    gtag('consent', 'update', {
      ad_storage: 'granted',
      ad_user_data: 'granted',
      ad_personalization: 'granted',
      analytics_storage: 'granted',
      functionality_storage: 'granted',
      security_storage: 'granted'
    });
    loadGoogleTags();
  }

  /* Fire an event only when the visitor has opted in AND real IDs exist. */
  function track(name, params) {
    if (!hasConsent() || !idsAreReal()) return;
    gtag('event', name, params || {});
  }

  /* ---------------------------------------------------------------------
     Banner
     --------------------------------------------------------------------- */

  var banner = null;

  /* The banner is position:fixed across the bottom of the viewport, so at the
     end of the page it covers the footer — including the "Cookie settings"
     button that reopens it, which made that button impossible to click while
     the banner was open. Publish the banner's height so .footer can reserve
     matching space and the page can scroll clear of it. */
  var BANNER_INSET = 18;   /* must match #consent { bottom: } in site.css */
  var BANNER_GAP = 20;     /* breathing room between banner and footer text */

  function syncBannerSpace() {
    if (!banner) return;
    var space = banner.hidden ? 0 : banner.offsetHeight + BANNER_INSET + BANNER_GAP;
    document.documentElement.style.setProperty('--consent-space', space + 'px');
  }

  function showBanner() {
    if (!banner) return;
    banner.hidden = false;
    syncBannerSpace();
  }

  function hideBanner() {
    if (!banner) return;
    banner.hidden = true;
    syncBannerSpace();
  }

  function onAccept() {
    writeConsent(true, true);
    hideBanner();
    grant();
    track('consent_choice', { choice: 'accept' });
  }

  function onReject() {
    writeConsent(false, false);
    hideBanner();
    // Consent Mode stays denied; nothing is loaded and nothing is sent.
  }

  function openSettings() {
    clearConsent();
    gtag('consent', 'update', {
      ad_storage: 'denied',
      ad_user_data: 'denied',
      ad_personalization: 'denied',
      analytics_storage: 'denied',
      functionality_storage: 'denied'
    });
    showBanner();
    var accept = document.getElementById('consent-accept');
    if (accept && typeof accept.focus === 'function') accept.focus();
  }

  function initConsent() {
    banner = document.getElementById('consent');

    var stored = readConsent();
    if (stored) {
      if (stored.analytics) grant();
      hideBanner();
    } else {
      showBanner();
    }

    var accept = document.getElementById('consent-accept');
    var reject = document.getElementById('consent-reject');
    if (accept) accept.addEventListener('click', onAccept);
    if (reject) reject.addEventListener('click', onReject);

    var settings = document.querySelectorAll('[data-consent-settings]');
    for (var i = 0; i < settings.length; i++) {
      settings[i].addEventListener('click', function (ev) {
        ev.preventDefault();
        openSettings();
      });
    }

    /* The banner's height changes when the buttons rewrap, so re-measure
       rather than assuming the first reading holds. */
    if (banner && window.ResizeObserver) {
      new window.ResizeObserver(syncBannerSpace).observe(banner);
    } else {
      window.addEventListener('resize', syncBannerSpace);
    }
  }

  /* ---------------------------------------------------------------------
     CTA + FAQ instrumentation
     --------------------------------------------------------------------- */

  function initTracking() {
    var ctas = document.querySelectorAll('a[data-cta]');
    for (var i = 0; i < ctas.length; i++) {
      ctas[i].addEventListener('click', function () {
        var where = this.dataset.cta || 'unknown';
        track('conversion', {
          send_to: ADS_ID + '/' + ADS_LABEL,
          transport_type: 'beacon'
        });
        track('play_store_click', { link_location: where });
      });
    }

    var instructorCtas = document.querySelectorAll('[data-instructor-cta]');
    for (var j = 0; j < instructorCtas.length; j++) {
      instructorCtas[j].addEventListener('click', function () {
        track('instructor_cta_click', {
          link_location: this.dataset.instructorCta || 'instructors'
        });
      });
    }

    var faqs = document.querySelectorAll('.faq details');
    for (var k = 0; k < faqs.length; k++) {
      faqs[k].addEventListener('toggle', function () {
        if (!this.open) return;
        var q = this.querySelector('summary');
        track('faq_open', {
          question: q ? q.textContent.replace(/\s+/g, ' ').trim().slice(0, 90) : 'unknown'
        });
      });
    }
  }

  /* ---------------------------------------------------------------------
     Test-centre search: fills any [data-centre-search] element.
     The list (assets/centres.json) is fetched on first focus, never before.
     Without JavaScript the box is simply absent; the page's links remain.
     Fires "centrehover" on document with {x, y} or null, for the homepage map.
     --------------------------------------------------------------------- */

  function initSearch() {
    var host = document.querySelector('[data-centre-search]');
    if (!host || !window.fetch) return;

    host.innerHTML =
      '<label for="centre-q">Search by town or centre</label>' +
      '<input id="centre-q" type="search" autocomplete="off" spellcheck="false" placeholder="Try Coventry or Leeds">' +
      '<div aria-live="polite"></div><ul></ul>';
    var input = host.querySelector('input');
    var note = host.querySelector('div');
    var list = host.querySelector('ul');
    var centres = null;
    var asked = false;

    function say(html) { note.innerHTML = html ? '<p class="search-note">' + html + '</p>' : ''; }

    function load() {
      if (asked) return;
      asked = true;
      fetch('/assets/centres.json').then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (rows) {
        centres = rows;
        document.dispatchEvent(new CustomEvent('centresready', { detail: rows }));
        run();
      }).catch(function () {
        asked = false;
        if (input.value.trim()) say('The search list did not load. <a href="/test-centres/">See all test centres</a>.');
      });
    }

    function plain(s) { return s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim(); }

    function run() {
      var q = plain(input.value);
      list.textContent = '';
      point(null);
      if (!q) { say(''); return; }
      if (!centres) { load(); return; }

      var hits = [];
      centres.forEach(function (c) {
        var name = plain(c[1]);
        var town = plain(c[2]);
        var score = name.indexOf(q) === 0 ? 0 : (' ' + name).indexOf(' ' + q) > -1 ? 1 : town.indexOf(q) === 0 ? 2 : name.indexOf(q) > -1 ? 3 : -1;
        if (score > -1) hits.push([score, c]);
      });
      hits.sort(function (a, b) { return a[0] - b[0] || (a[1][1] < b[1][1] ? -1 : 1); });

      if (!hits.length) {
        say('No centre by that name. Try a nearby town, or <a href="/test-centres/">see all test centres</a>.');
        return;
      }
      say('');
      hits.slice(0, 6).forEach(function (h, i) {
        var c = h[1];
        var li = document.createElement('li');
        var a = document.createElement('a');
        a.href = '/test-centres/' + c[0] + '.html';
        a.textContent = c[1];
        if (c[2]) {
          var s = document.createElement('span');
          s.textContent = c[2];
          a.appendChild(s);
        }
        ['focus', 'mouseenter'].forEach(function (ev) { a.addEventListener(ev, function () { point(c); }); });
        li.appendChild(a);
        list.appendChild(li);
        if (!i) point(c);
      });
    }

    function point(c) {
      document.dispatchEvent(new CustomEvent('centrehover', { detail: c ? { x: c[3], y: c[4] } : null }));
    }

    input.addEventListener('focus', load);
    input.addEventListener('input', run);
  }

  /* --------------------------------------------------------------------- */

  function init() {
    document.documentElement.classList.remove('no-js');
    initConsent();
    initTracking();
    initSearch();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
