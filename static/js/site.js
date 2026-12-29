(function () {
  var KEY = 'cookie_consent';
  function store(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function load(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  var banner = document.getElementById('cookie-banner');
  if (banner) {
    var hide = function () { banner.hidden = true; };
    if (!load(KEY)) setTimeout(function () { banner.hidden = false; }, 800);
    var acc = document.getElementById('cookie-accept'), dec = document.getElementById('cookie-decline');
    if (acc) acc.addEventListener('click', function () { store(KEY, 'accepted'); hide(); });
    if (dec) dec.addEventListener('click', function () {
      store(KEY, 'declined'); hide();
      try {
        (window.adsbygoogle = window.adsbygoogle || []).requestNonPersonalizedAds = 1;
        var s = document.querySelector('script[src*="gtag/js?id="]');
        if (s) window['ga-disable-' + s.src.split('id=')[1].split('&')[0]] = true;
      } catch (e) {}
    });
    document.addEventListener('click', function (e) {
      var a = e.target.closest && e.target.closest('[data-cookie-settings]');
      if (!a) return;
      e.preventDefault();
      try { localStorage.removeItem(KEY); } catch (x) {}
      banner.hidden = false;
    });
  }

  function collapseAds() {
    document.querySelectorAll('.ad-container').forEach(function (c) {
      var ins = c.querySelector('ins.adsbygoogle');
      if (!ins) return;
      var st = ins.getAttribute('data-ad-status');
      c.classList.toggle('ad-empty', st === 'unfilled' || st === null);
    });
  }
  setTimeout(collapseAds, 2500);
  document.querySelectorAll('ins.adsbygoogle').forEach(function (ins) {
    new MutationObserver(collapseAds).observe(ins, { attributes: true, attributeFilter: ['data-ad-status'] });
  });

  var path = location.pathname;
  var read = [];
  try { read = JSON.parse(load('dw-read') || '[]'); } catch (e) {}
  document.querySelectorAll('[data-path]').forEach(function (el) {
    if (read.indexOf(el.getAttribute('data-path')) > -1) el.classList.add('is-read');
  });

  var prose = document.querySelector('.dw-doc .dw-prose');
  if (prose) {
    if (read.indexOf(path) < 0) { read.push(path); store('dw-read', JSON.stringify(read.slice(-300))); }

    var heads = [].slice.call(prose.querySelectorAll('h2[id], h3[id]'));
    var toast;
    var say = function (msg) {
      if (!toast) { toast = document.createElement('div'); toast.className = 'dw-toast'; toast.setAttribute('role', 'status'); document.body.appendChild(toast); }
      toast.textContent = msg; toast.classList.add('is-on');
      clearTimeout(say.t); say.t = setTimeout(function () { toast.classList.remove('is-on'); }, 1600);
    };
    heads.forEach(function (h) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'dw-anchor'; b.textContent = '#';
      b.setAttribute('aria-label', 'Copy link to this section');
      b.addEventListener('click', function () {
        var url = location.origin + path + '#' + h.id;
        history.replaceState(null, '', '#' + h.id);
        if (navigator.clipboard) navigator.clipboard.writeText(url).then(function () { say('Link copied'); }, function () { say('Link added to address bar'); });
        else say('Link added to address bar');
      });
      h.appendChild(b);
    });

    var h2s = heads.filter(function (h) { return h.tagName === 'H2'; });
    var key = 'dw-stop:' + path, flag = document.querySelector('.dw-resume');
    try {
      var saved = JSON.parse(load(key) || 'null');
      var sh = saved && document.getElementById(saved.id);
      if (sh && flag && h2s.indexOf(sh) > 0 && !location.hash) {
        flag.hidden = false;
        flag.querySelector('b').textContent = sh.textContent.replace(/#$/, '');
        flag.href = '#' + sh.id;
      }
    } catch (e) {}

    var toc = document.getElementById('article-toc');
    var links = toc ? [].slice.call(toc.querySelectorAll('a')) : [];
    var tick = false;
    var onScroll = function () {
      tick = false;
      var cur = null;
      for (var i = 0; i < heads.length; i++) { if (heads[i].getBoundingClientRect().top < 140) cur = heads[i]; else break; }
      links.forEach(function (a) { a.classList.toggle('is-here', !!cur && a.getAttribute('href') === '#' + cur.id); });
      var c2 = null;
      for (var j = 0; j < h2s.length; j++) { if (h2s[j].getBoundingClientRect().top < 140) c2 = h2s[j]; else break; }
      if (c2) store(key, JSON.stringify({ id: c2.id }));
    };
    addEventListener('scroll', function () { if (!tick) { tick = true; requestAnimationFrame(onScroll); } }, { passive: true });

    if (typeof HTMLDialogElement === 'function') {
      var dlg;
      prose.addEventListener('click', function (e) {
        var img = e.target.closest('img');
        if (!img || img.closest('a, button') || img.naturalWidth < 400) return;
        if (!dlg) {
          dlg = document.createElement('dialog'); dlg.className = 'dw-lightbox'; dlg.innerHTML = '<img alt="">';
          dlg.addEventListener('click', function () { dlg.close(); });
          document.body.appendChild(dlg);
        }
        var big = dlg.querySelector('img'); big.src = img.currentSrc || img.src; big.alt = img.alt || '';
        dlg.showModal();
      });
    }
  }

  var fig = document.querySelector('.dw-index-fig');
  if (fig) {
    document.querySelectorAll('.dw-schedule tr[data-code]').forEach(function (tr) {
      var p = fig.querySelector('.hs-part[data-code="' + tr.getAttribute('data-code') + '"]');
      if (!p) return;
      tr.addEventListener('mouseenter', function () { p.classList.add('is-hot'); });
      tr.addEventListener('mouseleave', function () { p.classList.remove('is-hot'); });
    });
  }
})();
