/* Voxarc Feed: bundled native app UI. Reading needs no account. */
(function () {
  'use strict';
  var CFG = {
    remoteFeed: 'https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json', // live updates; bundled + cached content is used when unavailable
    accountUrl: 'https://voxarc-feed.glide.page',      // optional Voxarc Lab account (workspace sign-in, profile, deletion)
    privacyUrl: 'https://voxarclab.io/privacy',
    siteUrl: 'https://voxarclab.io',
    supportEmail: 'hello@voxarc.io',
    version: '1.0 (2)'
  };
  var TOPICS = [
    { id: 'all', label: 'All' },
    { id: 'arctic', label: 'Arctic' },
    { id: 'ai', label: 'AI policy' },
    { id: 'minerals', label: 'Critical minerals' },
    { id: 'geo', label: 'Geoeconomics' }
  ];
  var TOPIC_LABEL = { arctic: 'Arctic', ai: 'AI policy', minerals: 'Critical minerals', geo: 'Geoeconomics' };
  var NOTIF_ID = 1001;

  var Cap = window.Capacitor;
  var isNative = !!(Cap && Cap.isNativePlatform && Cap.isNativePlatform());
  var P = (Cap && Cap.Plugins) || {};
  function plugin(n) { return isNative && P[n] ? P[n] : null; }

  var S = {
    items: [], tab: 'feed', topic: 'all', query: '', searchOpen: false,
    saved: [], read: {}, current: null, online: true,
    prefs: { fs: 17, notif: false, hour: 8, minute: 0 }, feedSource: 'bundled', updated: null
  };

  /* ---------- storage (Preferences on device, localStorage on web) ---------- */
  var store = {
    get: function (k) {
      var pr = plugin('Preferences');
      if (pr) return pr.get({ key: k }).then(function (r) { return r && r.value ? JSON.parse(r.value) : null; }).catch(function () { return null; });
      try { var v = localStorage.getItem(k); return Promise.resolve(v ? JSON.parse(v) : null); } catch (e) { return Promise.resolve(null); }
    },
    set: function (k, v) {
      var s = JSON.stringify(v); var pr = plugin('Preferences');
      if (pr) return pr.set({ key: k, value: s }).catch(function () {});
      try { localStorage.setItem(k, s); } catch (e) {}
      return Promise.resolve();
    }
  };

  /* ---------- helpers ---------- */
  var $ = function (s, r) { return (r || document).querySelector(s); };
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  function markup(s) { return esc(s).replace(/\[\[(.+?)\]\]/g, '<em>$1</em>'); }
  var MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function d(iso) { return new Date(iso); }
  function fmtDate(iso) {
    var x = d(iso), now = new Date();
    var day = new Date(x.getFullYear(), x.getMonth(), x.getDate()), today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    var diff = Math.round((today - day) / 86400000);
    if (diff === 0) return 'Today';
    if (diff === 1) return 'Yesterday';
    return MON[x.getMonth()] + ' ' + x.getDate() + (x.getFullYear() !== now.getFullYear() ? ', ' + x.getFullYear() : '');
  }
  function longDate(dt) { return ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'][dt.getDay()] + ', ' + MON[dt.getMonth()] + ' ' + dt.getDate(); }
  function byId(id) { for (var i = 0; i < S.items.length; i++) if (S.items[i].id === id) return S.items[i]; return null; }
  function isSaved(id) { return S.saved.indexOf(id) >= 0; }
  function wide() { return window.matchMedia('(min-width: 900px)').matches; }
  function haptic() { var h = plugin('Haptics'); if (h) h.impact({ style: 'LIGHT' }).catch(function () {}); }
  var toastT;
  function toast(msg) { var t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(function () { t.classList.remove('show'); }, 2200); }
  function openUrl(url) {
    var b = plugin('Browser');
    if (b) return b.open({ url: url, presentationStyle: 'popover', toolbarColor: '#0A0A0A' }).catch(function () {});
    window.open(url, '_blank', 'noopener');
  }
  var ICON = {
    bm: '<svg viewBox="0 0 24 24"><path d="M7 4h10v16l-5-3.5L7 20z"/></svg>',
    share: '<svg viewBox="0 0 24 24"><path d="M12 3v12M7.5 7.5 12 3l4.5 4.5"/><path d="M5 12v7a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-7"/></svg>',
    back: '<svg viewBox="0 0 24 24"><path d="m15 5-7 7 7 7"/></svg>',
    search: '<svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>',
    bell: '<svg viewBox="0 0 24 24"><path d="M6 16V11a6 6 0 1 1 12 0v5l1.5 2h-15z"/><path d="M10 20.5a2.2 2.2 0 0 0 4 0"/></svg>',
    chev: '<svg class="chev" viewBox="0 0 24 24"><path d="m9 5 7 7-7 7"/></svg>',
    aa: '<svg viewBox="0 0 24 24"><path d="M3 19 8 6l5 13M4.8 15h6.4"/><path d="M14 19l3.5-8 3.5 8M15 16.5h5"/></svg>',
    user: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5"/></svg>',
    saved: '<svg viewBox="0 0 24 24"><path d="M7 4h10v16l-5-3.5L7 20z"/></svg>',
    off: '<svg viewBox="0 0 24 24"><path d="M2 8.5a15 15 0 0 1 20 0M5.5 12a10 10 0 0 1 13 0M9 15.5a5 5 0 0 1 6 0"/><circle cx="12" cy="19" r="1"/></svg>'
  };

  /* ---------- content ---------- */
  function validFeed(f) { return f && Array.isArray(f.items) && f.items.length && f.items.every(function (i) { return i && i.id && i.title && i.body; }); }
  function mergeFeeds(a, b) {
    var m = {}; (a || []).concat(b || []).forEach(function (i) { m[i.id] = i; });
    return Object.keys(m).map(function (k) { return m[k]; }).sort(function (x, y) { return d(y.published) - d(x.published); });
  }
  function loadBundled() {
    return fetch('data/feed.json').then(function (r) { return r.json(); }).catch(function () { return null; });
  }
  function refreshRemote(manual) {
    if (!S.online) { if (manual) toast('You are offline. Showing saved briefings.'); return Promise.resolve(false); }
    var ctl = window.AbortController ? new AbortController() : null;
    var t = setTimeout(function () { if (ctl) ctl.abort(); }, 8000);
    return fetch(CFG.remoteFeed + '?t=' + Date.now(), { cache: 'no-store', signal: ctl ? ctl.signal : undefined })
      .then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (t) { return JSON.parse(t); })
      .then(function (f) {
        clearTimeout(t); if (!validFeed(f)) throw 0;
        var before = S.items.length; S.items = mergeFeeds(S.items, f.items); S.updated = new Date().toISOString();
        store.set('vx.feedCache', { items: S.items, updated: S.updated });
        render(); var n = S.items.length - before;
        if (manual) toast(n > 0 ? n + ' new briefing' + (n > 1 ? 's' : '') : 'You\u2019re up to date');
        return true;
      })
      .catch(function () { clearTimeout(t); if (manual) toast('Showing the latest saved briefings'); return false; });
  }

  /* ---------- rendering ---------- */
  function filtered(list) {
    var q = S.query.trim().toLowerCase();
    return list.filter(function (i) {
      if (S.topic !== 'all' && (i.topics || []).indexOf(S.topic) < 0) return false;
      if (!q) return true;
      var hay = [i.title, i.kicker, i.summary, i.body, (i.sources || []).map(function (s) { return s.publisher + ' ' + s.title; }).join(' ')].join(' ').toLowerCase();
      return q.split(/\s+/).every(function (w) { return hay.indexOf(w) >= 0; });
    });
  }
  function cardHTML(i, hero) {
    var sel = S.current === i.id && wide() ? ' sel' : '';
    var meta = '<div class="meta">' + (S.read[i.id] ? '' : '<span class="dot" title="Unread"></span>') + '<span>' + esc(fmtDate(i.published)) + ' · ' + i.readMinutes + ' min read</span><span class="sp"></span>' +
      '<span class="bm' + (isSaved(i.id) ? ' on' : '') + '" data-bm="' + esc(i.id) + '" role="button" aria-label="' + (isSaved(i.id) ? 'Remove from saved' : 'Save') + '">' + ICON.bm + '</span></div>';
    if (hero) return '<button class="card hero' + sel + '" data-open="' + esc(i.id) + '">' + coverHTML(i) +
      '<div class="kicker">' + esc(i.kicker) + '</div><h3>' + esc(i.title) + '</h3><p>' + esc(i.summary) + '</p>' + meta + '</button>';
    return '<button class="card' + sel + '" data-open="' + esc(i.id) + '"><div class="row"><div class="txt"><div class="kicker">' + esc(i.kicker) + '</div><h3>' + esc(i.title) + '</h3><p>' + esc(i.summary) + '</p></div>' +
      (i.stat && i.stat.value ? '<div class="thumb stat-thumb"><b>' + esc(i.stat.value) + '</b></div>' : '') + '</div>' + meta + '</button>';
  }
  function coverHTML(i) {
    var t = i.primary || (i.topics || [])[0] || 'ai';
    return '<div class="cover cover-' + t + '"><div class="cover-k">' + esc(TOPIC_LABEL[t] || 'Policy signal') + '</div>' +
      (i.stat && i.stat.value ? '<div class="cover-v">' + esc(i.stat.value) + '</div><div class="cover-l">' + esc(i.stat.label) + '</div>' : '<div class="cover-v">' + esc(i.title) + '</div>') + '</div>';
  }
  function renderFeed() {
    var list = filtered(S.items);
    var h = '<div class="ptr" id="ptr"><span class="spin"></span><span class="ptr-l">Pull to refresh</span></div>';
    if (S.searchOpen || S.query) h += '<div class="searchwrap"><label class="search">' + ICON.search + '<input id="q" type="search" placeholder="Search briefings, places, sources" value="' + esc(S.query) + '" autocomplete="off" enterkeyhint="search">' + (S.query ? '<span class="clear" data-clear>Clear</span>' : '') + '</label></div>';
    h += '<div class="chips" role="tablist">' + TOPICS.map(function (t) { return '<button class="chip' + (S.topic === t.id ? ' active' : '') + '" data-topic="' + t.id + '">' + t.label + '</button>'; }).join('') + '</div>';
    var title = S.query ? 'Results' : (S.topic === 'all' ? 'Latest signals' : TOPIC_LABEL[S.topic]);
    h += '<div class="section-h"><h2>' + esc(title) + '</h2><span>' + list.length + ' briefing' + (list.length === 1 ? '' : 's') + '</span></div>';
    if (!list.length) h += '<div class="empty">' + ICON.search + '<h3>No briefings found</h3><p>Try another word or topic.</p></div>';
    list.forEach(function (i, n) { h += cardHTML(i, n === 0 && !S.query); });
    return h;
  }
  function renderSaved() {
    var list = S.items.filter(function (i) { return isSaved(i.id); });
    list.sort(function (a, b) { return S.saved.indexOf(b.id) - S.saved.indexOf(a.id); });
    var h = '<div class="section-h"><h2>Saved</h2><span>' + list.length + ' on this device</span></div>';
    if (!list.length) return h + '<div class="empty">' + ICON.saved + '<h3>Nothing saved yet</h3><p>Tap the bookmark on any briefing to keep it here. Saved briefings are stored on this device and work offline.</p></div>';
    return h + list.map(function (i) { return cardHTML(i, false); }).join('');
  }
  function renderBrief() {
    var now = new Date(); var latest = S.items[0];
    var week = S.items.filter(function (i) { return now - d(i.published) < 7 * 86400000; }).length;
    var unread = S.items.filter(function (i) { return !S.read[i.id]; }).length;
    var h = '<div class="brief-top"><div class="brief-date">' + esc(longDate(now)) + '</div><h2>Your daily brief</h2><p>The latest Voxarc Lab signal in each topic, with the number that matters.</p></div>';
    h += '<div class="stats"><div class="stat"><b>' + week + '</b><span>new this week</span></div><div class="stat"><b>' + unread + '</b><span>unread</span></div><div class="stat"><b>' + S.saved.length + '</b><span>saved</span></div></div>';
    if (!S.prefs.notif) h += '<div class="remind">' + ICON.bell + '<div class="t"><b>Get the brief every morning</b>A local reminder at ' + fmtTime(S.prefs.hour, S.prefs.minute) + '. No account needed.</div><div class="switch" data-notif role="switch" aria-checked="false"></div></div>';
    ['ai', 'arctic', 'minerals', 'geo'].forEach(function (t) {
      var i = S.items.filter(function (x) { return x.primary === t; })[0] || S.items.filter(function (x) { return (x.topics || []).indexOf(t) >= 0; })[0];
      if (!i) return;
      h += '<button class="tile" data-open="' + esc(i.id) + '"><div class="kicker">' + esc(TOPIC_LABEL[t]) + ' · ' + esc(fmtDate(i.published)) + '</div>' +
        (i.stat && i.stat.value ? '<div style="height:8px"></div><div class="bignum">' + esc(i.stat.value) + '</div><div class="numlabel">' + esc(i.stat.label) + '</div>' : '') +
        '<h4>' + esc(i.title) + '</h4></button>';
    });
    if (latest) h += '<div class="foot">Briefings are cached on this device for offline reading.</div>';
    return h;
  }
  function fmtTime(h, m) { var ap = h >= 12 ? 'PM' : 'AM'; var hh = h % 12 || 12; return hh + ':' + (m < 10 ? '0' : '') + m + ' ' + ap; }
  function renderSettings() {
    var times = []; for (var hh = 5; hh <= 21; hh++) times.push(hh);
    var h = '<div class="settings-inner"><div class="section-h"><h2>Settings</h2></div>';
    h += '<div class="group-h">Reading</div><div class="group">' +
      '<div class="cell"><div class="l">Text size</div><div class="seg">' + [15, 17, 19, 21].map(function (f, n) { return '<button data-fs="' + f + '" class="' + (S.prefs.fs === f ? 'on' : '') + '">' + ['S', 'M', 'L', 'XL'][n] + '</button>'; }).join('') + '</div></div>' +
      '<div class="cell"><div class="l">Offline library<small>' + S.items.length + ' briefings stored on this device' + (S.updated ? ', checked ' + (fmtDate(S.updated) === 'Today' ? 'today' : fmtDate(S.updated) === 'Yesterday' ? 'yesterday' : fmtDate(S.updated)) : '') + '</small></div><div class="r">' + (S.online ? 'Ready' : 'Offline') + '</div></div>' +
      '<button class="cell" data-refresh><div class="l">Check for new briefings</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-clearread><div class="l">Mark all as unread</div>' + ICON.chev + '</button></div>';
    h += '<div class="group-h">Daily brief</div><div class="group">' +
      '<div class="cell"><div class="l">Morning reminder<small>A local notification on this device</small></div><div class="switch' + (S.prefs.notif ? ' on' : '') + '" data-notif role="switch" aria-checked="' + S.prefs.notif + '"></div></div>' +
      '<div class="cell"><div class="l">Time</div><select id="notifTime">' + times.map(function (t) { return '<option value="' + t + '"' + (S.prefs.hour === t ? ' selected' : '') + '>' + fmtTime(t, 0) + '</option>'; }).join('') + '</select></div></div>';
    h += '<div class="group-h">Voxarc Lab account (optional)</div><div class="group">' +
      '<div class="acct"><div class="avatar">' + ICON.user + '</div><div><b>Reading is free</b><p>You don\'t need an account to read, search, save or get the daily brief. Sign in only to use your Voxarc Lab member workspace.</p></div></div>' +
      '<button class="cell" data-account="signin"><div class="l">Sign in or manage account</div>' + ICON.chev + '</button>' +
      '<button class="cell danger" data-account="delete"><div class="l">Delete account</div>' + ICON.chev + '</button></div>';
    h += '<div class="group-h">About</div><div class="group">' +
      '<button class="cell" data-url="' + CFG.siteUrl + '"><div class="l">About Voxarc Lab</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-url="' + CFG.privacyUrl + '"><div class="l">Privacy policy</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-mail="Voxarc Feed support"><div class="l">Contact support</div><div class="r">' + esc(CFG.supportEmail) + '</div></button>' +
      '<div class="cell"><div class="l">Version</div><div class="r">' + esc(CFG.version) + '</div></div></div>';
    h += '<div class="foot">Voxarc Feed by Voxarc Lab Inc. Analysis summarises public sources, which are linked in every briefing. Not legal or investment advice.</div></div>';
    return h;
  }
  function render() {
    document.body.classList.toggle('full', S.tab === 'settings');
    var m = $('#main'), y = m.scrollTop;
    m.innerHTML = S.tab === 'feed' ? renderFeed() : S.tab === 'saved' ? renderSaved() : S.tab === 'brief' ? renderBrief() : renderSettings();
    m.scrollTop = y;
    var tabs = document.querySelectorAll('#tabbar button'); for (var i = 0; i < tabs.length; i++) tabs[i].classList.toggle('active', tabs[i].dataset.tab === S.tab);
    $('#btnSearch').classList.toggle('on', S.searchOpen);
    $('#offlineBar').hidden = S.online;
    if (wide() && S.tab !== 'settings' && !S.current && S.items[0]) openArticle(S.items[0].id, true);
  }

  function bodyHTML(text) {
    var paras = text.split(/\n\s*\n/);
    return paras.map(function (p, n) {
      p = p.trim(); if (!p) return '';
      var lines = p.split('\n');
      return lines.map(function (l) {
        l = l.trim(); if (!l) return '';
        var m = l.match(/^(\d+)[.)]\s+(.*)$/);
        if (m) return '<p class="n"><b class="num">' + m[1] + '</b>' + linkify(m[2]) + '</p>';
        if (/^[^.!?]{2,60}:$/.test(l)) return '<p class="h">' + esc(l.replace(/:$/, '')) + '</p>';
        var lm = l.match(/^(Why it matters|Caveat|Bottom line|What to watch):\s*(.*)$/i);
        if (lm) return '<p><b style="color:var(--orange)">' + esc(lm[1]) + ':</b> ' + linkify(lm[2]) + '</p>';
        return '<p' + (n === 0 ? ' class="lead"' : '') + '>' + linkify(l) + '</p>';
      }).join('');
    }).join('');
  }
  function linkify(s) { return esc(s); }

  function articleHTML(i) {
    var h = '<div class="rbar"><button class="back" data-back>' + ICON.back + '<span>Back</span></button><span class="sp"></span>' +
      '<button class="icon-btn" data-textsize aria-label="Text size">' + ICON.aa + '</button>' +
      '<button class="icon-btn' + (isSaved(i.id) ? ' on' : '') + '" data-bm="' + esc(i.id) + '" aria-label="Save">' + ICON.bm + '</button>' +
      '<button class="icon-btn" data-share="' + esc(i.id) + '" aria-label="Share">' + ICON.share + '</button></div><div class="rprog" id="rprog"></div>';
    h += '<div class="rscroll" id="rscroll"><article>' +
      '<div class="kicker">' + esc(i.kicker) + '</div><h1>' + markup(i.titleMarkup || i.title) + '</h1>' +
      '<div class="ameta"><span>Voxarc Lab</span><span>·</span><span>' + esc(fmtDate(i.published)) + '</span><span>·</span><span>' + i.readMinutes + ' min read</span></div>' +
      '<div class="tagrow">' + (i.topics || []).map(function (t) { return '<span class="tag">' + esc(TOPIC_LABEL[t] || t) + '</span>'; }).join('') + '</div>';
    if (i.stat && i.stat.value) h += '<div class="statbox"><b>' + esc(i.stat.value) + '</b><span>' + esc(i.stat.label) + '</span></div>';
    if (i.keyPoints && i.keyPoints.length) h += '<div class="kp"><h5>At a glance</h5><ul>' + i.keyPoints.map(function (k) { return '<li>' + esc(k) + '</li>'; }).join('') + '</ul></div>';
    h += '<div class="body">' + bodyHTML(i.body) + '</div>';
    if (i.sources && i.sources.length) h += '<div class="sources"><h5>Sources</h5>' + i.sources.map(function (s) {
      return (s.url ? '<button class="src" data-url="' + esc(s.url) + '">' : '<div class="src">') + '<span class="pub">' + esc(s.publisher) + '</span> · ' + esc(s.title) + '<small>' + esc(s.date || '') + '</small>' + (s.url ? '</button>' : '</div>'); }).join('') + '</div>';
    h += '<div class="share-cta"><button class="btn primary" data-share="' + esc(i.id) + '">Share briefing</button><button class="btn ghost" data-bm="' + esc(i.id) + '">' + (isSaved(i.id) ? 'Saved' : 'Save for later') + '</button></div>';
    h += '<p class="disclaimer">Voxarc Lab analysis of public sources. Check the linked originals before acting. Not legal or investment advice.</p></article></div>';
    return h;
  }
  function openArticle(id, silent) {
    var i = byId(id); if (!i) return;
    S.current = id; var r = $('#reader');
    r.innerHTML = articleHTML(i); r.classList.add('open'); r.setAttribute('aria-hidden', 'false');
    var sc = $('#rscroll'); sc.scrollTop = 0;
    sc.addEventListener('scroll', function () { var p = sc.scrollTop / Math.max(1, sc.scrollHeight - sc.clientHeight); $('#rprog').style.width = Math.min(100, p * 100) + '%'; }, { passive: true });
    if (!silent) { S.read[id] = Date.now(); store.set('vx.read', S.read); }
    if (wide()) { var cards = document.querySelectorAll('.card'); for (var k = 0; k < cards.length; k++) cards[k].classList.toggle('sel', cards[k].dataset.open === id); }
    if (!silent && !wide()) history.pushState({ a: id }, '');
  }
  function closeArticle() {
    var r = $('#reader'); r.classList.remove('open'); r.setAttribute('aria-hidden', 'true'); S.current = null;
    if (!wide()) setTimeout(function () { if (!S.current) r.innerHTML = ''; }, 300);
    render();
  }

  /* ---------- actions ---------- */
  function toggleSave(id) {
    var k = S.saved.indexOf(id);
    if (k >= 0) S.saved.splice(k, 1); else S.saved.push(id);
    store.set('vx.saved', S.saved); haptic(); toast(k >= 0 ? 'Removed from Saved' : 'Saved for offline reading');
    render(); if (S.current) { var sc = $('#rscroll'), y = sc ? sc.scrollTop : 0; openArticle(S.current, true); if ($('#rscroll')) $('#rscroll').scrollTop = y; }
  }
  function shareItem(id) {
    var i = byId(id); if (!i) return;
    var text = i.title + '\n\n' + (i.keyPoints && i.keyPoints.length ? i.keyPoints.map(function (k) { return '• ' + k; }).join('\n') + '\n\n' : i.summary + '\n\n') + 'Voxarc Lab policy signal, ' + fmtDate(i.published) + '. Read more in Voxarc Feed.';
    var sh = plugin('Share');
    if (sh) return sh.share({ title: i.title, text: text, url: CFG.siteUrl, dialogTitle: 'Share briefing' }).catch(function () {});
    if (navigator.share) return navigator.share({ title: i.title, text: text, url: CFG.siteUrl }).catch(function () {});
    if (navigator.clipboard) navigator.clipboard.writeText(text + '\n' + CFG.siteUrl).then(function () { toast('Copied to clipboard'); });
  }
  function setNotif(on) {
    var ln = plugin('LocalNotifications');
    if (!on) {
      S.prefs.notif = false; store.set('vx.prefs', S.prefs);
      if (ln) ln.cancel({ notifications: [{ id: NOTIF_ID }] }).catch(function () {});
      render(); toast('Daily brief reminder off'); return;
    }
    if (!ln) { S.prefs.notif = true; store.set('vx.prefs', S.prefs); render(); toast('Daily brief at ' + fmtTime(S.prefs.hour, S.prefs.minute)); return; }
    ln.requestPermissions().then(function (p) {
      if (p.display !== 'granted') { toast('Allow notifications in iOS Settings to get the brief'); return; }
      S.prefs.notif = true; store.set('vx.prefs', S.prefs); scheduleNotif().then(function () { toast('Daily brief at ' + fmtTime(S.prefs.hour, S.prefs.minute)); }); render();
    }).catch(function () { toast('Notifications are unavailable'); });
  }
  function scheduleNotif() {
    var ln = plugin('LocalNotifications'); if (!ln || !S.prefs.notif) return Promise.resolve();
    var next = S.items.filter(function (i) { return !S.read[i.id]; })[0] || S.items[0];
    return ln.cancel({ notifications: [{ id: NOTIF_ID }] }).catch(function () {}).then(function () {
      return ln.schedule({ notifications: [{ id: NOTIF_ID, title: 'Your Voxarc daily brief', body: next ? 'Catch up: ' + next.title : 'Open Voxarc Feed for the latest policy signals.',
        schedule: { on: { hour: S.prefs.hour, minute: S.prefs.minute }, allowWhileIdle: true }, extra: { tab: 'brief' } }] });
    }).catch(function () {});
  }
  function sheet(html) { var s = $('#sheet'); $('.sheet-card', s).innerHTML = html; s.hidden = false; }
  function closeSheet() { $('#sheet').hidden = true; }
  function accountAction(kind) {
    if (kind === 'signin') {
      sheet('<h3>Voxarc Lab account</h3><p>Your account is only needed for the Voxarc Lab member workspace (dashboard and signal tracking). All briefings in this app stay free without signing in.</p><p>Sign-in uses your email address and a one-time code.</p>' +
        '<button class="btn primary" data-go="' + CFG.accountUrl + '">Continue to sign in</button><button class="btn ghost" data-closesheet>Not now</button>');
    } else {
      sheet('<h3>Delete your account</h3><p>This permanently deletes your Voxarc Lab account and its data. Saved briefings on this device are not affected.</p><ol><li>Tap <b>Continue</b> and sign in with your email.</li><li>Tap your profile picture, then <b>View Profile</b>.</li><li>Tap <b>Delete account</b> and confirm.</li></ol><p>Or ask us by email and we will delete it within 7 days.</p>' +
        '<button class="btn primary" style="background:#ff5a4f" data-go="' + CFG.accountUrl + '">Continue to delete account</button><button class="btn ghost" data-mail="Delete my Voxarc Lab account">Request deletion by email</button><button class="btn ghost" data-closesheet>Cancel</button>');
    }
  }
  function mail(subject) { var url = 'mailto:' + CFG.supportEmail + '?subject=' + encodeURIComponent(subject); window.location.href = url; }

  /* ---------- events ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-bm],[data-open],[data-topic],[data-tab],[data-share],[data-back],[data-url],[data-notif],[data-fs],[data-account],[data-go],[data-closesheet],[data-mail],[data-refresh],[data-clearread],[data-clear],[data-textsize],#btnSearch,#sheet');
    if (!t) return;
    if (t.id === 'sheet') { if (e.target === t) closeSheet(); return; }
    if (t.dataset.bm) { e.stopPropagation(); toggleSave(t.dataset.bm); return; }
    if (t.dataset.open) { openArticle(t.dataset.open); return; }
    if (t.dataset.topic) { S.topic = t.dataset.topic; haptic(); render(); $('#main').scrollTop = 0; return; }
    if (t.dataset.tab) { if (S.tab === t.dataset.tab) { $('#main').scrollTop = 0; } S.tab = t.dataset.tab; if (!wide() && S.current) closeArticle(); render(); return; }
    if (t.dataset.share) { shareItem(t.dataset.share); return; }
    if (t.hasAttribute('data-back')) { if (history.state && history.state.a) history.back(); else closeArticle(); return; }
    if (t.dataset.url) { openUrl(t.dataset.url); return; }
    if (t.hasAttribute('data-notif')) { setNotif(!S.prefs.notif); return; }
    if (t.dataset.fs) { S.prefs.fs = +t.dataset.fs; applyFs(); store.set('vx.prefs', S.prefs); render(); return; }
    if (t.dataset.account) { accountAction(t.dataset.account); return; }
    if (t.dataset.go) { closeSheet(); openUrl(t.dataset.go); return; }
    if (t.hasAttribute('data-closesheet')) { closeSheet(); return; }
    if (t.dataset.mail) { closeSheet(); mail(t.dataset.mail); return; }
    if (t.hasAttribute('data-refresh')) { refreshRemote(true); return; }
    if (t.hasAttribute('data-clearread')) { S.read = {}; store.set('vx.read', S.read); render(); toast('All briefings marked unread'); return; }
    if (t.hasAttribute('data-clear')) { S.query = ''; render(); return; }
    if (t.hasAttribute('data-textsize')) { var o = [15, 17, 19, 21]; S.prefs.fs = o[(o.indexOf(S.prefs.fs) + 1) % o.length]; applyFs(); store.set('vx.prefs', S.prefs); return; }
    if (t.id === 'btnSearch') { S.tab = 'feed'; S.searchOpen = !S.searchOpen; if (!S.searchOpen) S.query = ''; if (!wide() && S.current) closeArticle(); render(); if (S.searchOpen) { var q = $('#q'); if (q) q.focus(); } return; }
  });
  var qT;
  document.addEventListener('input', function (e) {
    if (e.target.id === 'q') { var v = e.target.value; clearTimeout(qT); qT = setTimeout(function () { S.query = v; var pos = v.length; render(); var q = $('#q'); if (q) { q.focus(); q.setSelectionRange(pos, pos); } }, 220); }
  });
  document.addEventListener('change', function (e) {
    if (e.target.id === 'notifTime') { S.prefs.hour = +e.target.value; S.prefs.minute = 0; store.set('vx.prefs', S.prefs); scheduleNotif(); if (S.prefs.notif) toast('Daily brief at ' + fmtTime(S.prefs.hour, 0)); }
  });
  window.addEventListener('popstate', function () { if (S.current && !wide()) closeArticle(); });
  window.addEventListener('resize', function () { render(); });
  function applyFs() { document.documentElement.style.setProperty('--fs', S.prefs.fs + 'px'); }

  // pull to refresh on the feed
  (function () {
    var m = $('#main'), y0 = null, dy = 0, busy = false;
    function ptr() { return $('#ptr'); }
    m.addEventListener('touchstart', function (e) { y0 = (!busy && m.scrollTop <= 0 && S.tab === 'feed') ? e.touches[0].clientY : null; dy = 0; }, { passive: true });
    m.addEventListener('touchmove', function (e) {
      if (y0 == null) return; dy = e.touches[0].clientY - y0; var p = ptr(); if (!p) return;
      if (dy <= 0) { p.style.height = '0px'; return; }
      p.style.transition = 'none'; p.style.height = Math.min(64, dy / 2) + 'px';
      var was = p.classList.contains('armed'); var armed = dy > 110;
      p.classList.toggle('armed', armed); p.querySelector('.ptr-l').textContent = armed ? 'Release to refresh' : 'Pull to refresh';
      if (armed && !was) haptic();
    }, { passive: true });
    m.addEventListener('touchend', function () {
      var p = ptr(); if (y0 == null || !p) { y0 = null; return; }
      p.style.transition = '';
      if (dy > 110) {
        busy = true; p.style.height = '48px'; p.classList.add('loading'); p.querySelector('.ptr-l').textContent = 'Checking for new briefings…';
        refreshRemote(true).then(function () { busy = false; var q = ptr(); if (q) { q.classList.remove('loading', 'armed'); q.style.height = '0px'; } });
      } else { p.style.height = '0px'; p.classList.remove('armed'); }
      y0 = null; dy = 0;
    });
  })();

  /* ---------- boot ---------- */
  function initNative() {
    var sb = plugin('StatusBar'); if (sb) { sb.setStyle({ style: 'DARK' }).catch(function () {}); sb.setBackgroundColor && sb.setBackgroundColor({ color: '#0A0A0A' }).catch(function () {}); }
    var net = plugin('Network');
    if (net) {
      net.getStatus().then(function (s) { S.online = s.connected; render(); }).catch(function () {});
      net.addListener('networkStatusChange', function (s) { var was = S.online; S.online = s.connected; render(); if (s.connected && !was) refreshRemote(false); });
    } else {
      S.online = navigator.onLine !== false;
      window.addEventListener('online', function () { S.online = true; render(); refreshRemote(false); });
      window.addEventListener('offline', function () { S.online = false; render(); });
    }
    var ln = plugin('LocalNotifications');
    if (ln) ln.addListener('localNotificationActionPerformed', function () { S.tab = 'brief'; if (S.current && !wide()) closeArticle(); render(); });
    var app = plugin('App');
    if (app) {
      app.addListener('backButton', function () { if (!$('#sheet').hidden) closeSheet(); else if (S.current && !wide()) closeArticle(); else if (S.tab !== 'feed') { S.tab = 'feed'; render(); } else app.exitApp(); });
      app.addListener('resume', function () { refreshRemote(false); scheduleNotif(); });
    }
  }
  Promise.all([loadBundled(), store.get('vx.feedCache'), store.get('vx.saved'), store.get('vx.read'), store.get('vx.prefs')]).then(function (r) {
    var bundled = r[0], cache = r[1];
    S.items = mergeFeeds(validFeed(bundled) ? bundled.items : [], cache && Array.isArray(cache.items) ? cache.items : []);
    S.saved = Array.isArray(r[2]) ? r[2] : []; S.read = r[3] || {}; if (cache && cache.updated) S.updated = cache.updated;
    if (r[4]) for (var k in r[4]) S.prefs[k] = r[4][k];
    applyFs(); initNative(); render();
    var ss = plugin('SplashScreen'); if (ss) setTimeout(function () { ss.hide().catch(function () {}); }, 150);
    refreshRemote(false); scheduleNotif();
  });
})();
