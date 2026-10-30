/* Voxarc Feed: bundled native app UI. Everything runs on the device; no sign-up of any kind. */
(function () {
  'use strict';
  var CFG = {
    remoteFeed: 'https://raw.githubusercontent.com/voxarclab-byte/voxarc-daily-media/main/app/feed.json', // live updates; bundled + cached content is used when unavailable
    privacyUrl: 'https://voxarclab.io/privacy',
    contactUrl: 'https://voxarclab.io/contact',
    siteUrl: 'https://voxarclab.io',
    feedbackEmail: 'hello@voxarc.io',
    version: '1.0.0' // replaced on device by the native version (build) from App.getInfo()
  };
  var TOPICS = [
    { id: 'all', label: 'All' },
    { id: 'arctic', label: 'Arctic' },
    { id: 'ai', label: 'AI policy' },
    { id: 'minerals', label: 'Critical minerals' },
    { id: 'geo', label: 'Geoeconomics' }
  ];
  var TOPIC_LABEL = { arctic: 'Arctic', ai: 'AI policy', minerals: 'Critical minerals', geo: 'Geoeconomics' };
  var CATEGORIES = ['ai', 'arctic', 'minerals', 'geo']; // the only values allowed in a cover-* class name
  var NOTIF_ID = 1001;
  // On-device reactions only: stored with Preferences/localStorage, never sent anywhere.
  var REACTIONS = [
    { id: 'like', emoji: '\uD83D\uDC4D', label: 'Like' },
    { id: 'dislike', emoji: '\uD83D\uDC4E', label: 'Dislike' },
    { id: 'amused', emoji: '\uD83D\uDE02', label: 'Amused' }
  ];

  var Cap = window.Capacitor;
  var isNative = !!(Cap && Cap.isNativePlatform && Cap.isNativePlatform());
  var P = (Cap && Cap.Plugins) || {};
  function plugin(n) { return isNative && P[n] ? P[n] : null; }

  var S = {
    items: [], tab: 'feed', topic: 'all', query: '', searchOpen: false,
    saved: [], read: {}, reactions: {}, savedView: 'saved', current: null, online: true,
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
  function readMins(i) { return Math.max(1, parseInt(i.readMinutes, 10) || 1); }
  function category(i) {
    if (CATEGORIES.indexOf(i.primary) >= 0) return i.primary;
    var t = (i.topics || []).filter(function (x) { return CATEGORIES.indexOf(x) >= 0; })[0];
    return t || 'ai';
  }
  function isSaved(id) { return S.saved.indexOf(id) >= 0; }
  function reactionOf(id) { var r = S.reactions[id]; return r && r.r ? r.r : null; }
  function wide() { return window.matchMedia('(min-width: 900px)').matches; }
  function haptic() { var h = plugin('Haptics'); if (h) h.impact({ style: 'LIGHT' }).catch(function () {}); }
  var toastT;
  function toast(msg) { var t = $('#toast'); t.textContent = msg; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(function () { t.classList.remove('show'); }, 2200); }
  function safeUrl(url) { return typeof url === 'string' && /^https:\/\/[^\s]+$/i.test(url.trim()) ? url.trim() : null; }
  function openUrl(url) {
    url = safeUrl(url); if (!url) return; // only https:// links are opened; anything else is ignored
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
        if (n > 0) spotlightIndex();
        if (manual) toast(n > 0 ? n + ' new briefing' + (n > 1 ? 's' : '') : 'You\u2019re up to date');
        var po = S.pendingOpen; S.pendingOpen = null;
        if (po && byId(po)) handleRoute({ route: 'open', id: po });
        return true;
      })
      .catch(function () { clearTimeout(t); S.pendingOpen = null; if (manual) toast('Showing the latest saved briefings'); return false; });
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
    var meta = '<div class="meta">' + (S.read[i.id] ? '' : '<span class="dot" title="Unread"></span>') + '<span>' + esc(fmtDate(i.published)) + ' · ' + readMins(i) + ' min read</span><span class="sp"></span>' +
      '<span class="acts">' + reactHTML(i.id, false) +
      '<span class="act" data-share="' + esc(i.id) + '" role="button" aria-label="Share briefing">' + ICON.share + '</span>' +
      '<span class="bm' + (isSaved(i.id) ? ' on' : '') + '" data-bm="' + esc(i.id) + '" role="button" aria-label="' + (isSaved(i.id) ? 'Remove from saved' : 'Save') + '">' + ICON.bm + '</span></span></div>';
    if (hero) return '<button class="card hero' + sel + '" data-open="' + esc(i.id) + '">' + coverHTML(i) +
      '<div class="kicker">' + esc(i.kicker) + '</div><h3>' + esc(i.title) + '</h3><p>' + esc(i.summary) + '</p>' + meta + '</button>';
    return '<button class="card' + sel + '" data-open="' + esc(i.id) + '"><div class="row"><div class="txt"><div class="kicker">' + esc(i.kicker) + '</div><h3>' + esc(i.title) + '</h3><p>' + esc(i.summary) + '</p></div>' +
      (i.stat && i.stat.value ? '<div class="thumb stat-thumb"><b>' + esc(i.stat.value) + '</b></div>' : '') + '</div>' + meta + '</button>';
  }
  function reactHTML(id, labels) {
    var cur = reactionOf(id);
    return REACTIONS.map(function (r) {
      var on = cur === r.id;
      var a = ' data-react="' + r.id + '" data-rid="' + esc(id) + '" role="button" tabindex="0" aria-pressed="' + on + '" aria-label="' + r.label + (on ? ', selected' : '') + '"';
      return labels ? '<button class="rx' + (on ? ' on' : '') + '"' + a + '><span class="em" aria-hidden="true">' + r.emoji + '</span>' + r.label + '</button>'
        : '<span class="react' + (on ? ' on' : '') + '"' + a + '><span class="em" aria-hidden="true">' + r.emoji + '</span></span>';
    }).join('');
  }
  function coverHTML(i) {
    var t = category(i);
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
    var liked = S.savedView === 'liked', list;
    if (liked) {
      list = S.items.filter(function (i) { return reactionOf(i.id) === 'like'; });
      list.sort(function (a, b) { return (S.reactions[b.id].t || 0) - (S.reactions[a.id].t || 0); });
    } else {
      list = S.items.filter(function (i) { return isSaved(i.id); });
      list.sort(function (a, b) { return S.saved.indexOf(b.id) - S.saved.indexOf(a.id); });
    }
    var nLiked = S.items.filter(function (i) { return reactionOf(i.id) === 'like'; }).length;
    var h = '<div class="section-h"><h2>' + (liked ? 'Liked' : 'Saved') + '</h2><span>' + list.length + ' on this device</span></div>';
    h += '<div class="segbar" role="tablist"><button role="tab" data-savedview="saved" aria-selected="' + !liked + '" class="' + (liked ? '' : 'on') + '">Saved \u00B7 ' + S.saved.length + '</button>' +
      '<button role="tab" data-savedview="liked" aria-selected="' + liked + '" class="' + (liked ? 'on' : '') + '">\uD83D\uDC4D Liked \u00B7 ' + nLiked + '</button></div>';
    if (!list.length) return h + (liked
      ? '<div class="empty"><div class="em-big">\uD83D\uDC4D</div><h3>No liked briefings yet</h3><p>Tap Like on any briefing to find it here. Reactions are stored only on this device.</p></div>'
      : '<div class="empty">' + ICON.saved + '<h3>Nothing saved yet</h3><p>Tap the bookmark on any briefing to keep it here. Saved briefings are stored on this device and work offline.</p></div>');
    return h + list.map(function (i) { return cardHTML(i, false); }).join('');
  }
  function renderBrief() {
    var now = new Date(); var latest = S.items[0];
    var week = S.items.filter(function (i) { return now - d(i.published) < 7 * 86400000; }).length;
    var unread = S.items.filter(function (i) { return !S.read[i.id]; }).length;
    var h = '<div class="brief-top"><div class="brief-date">' + esc(longDate(now)) + '</div><h2>Your daily brief</h2><p>The latest Voxarc Lab signal in each topic, with the number that matters.</p></div>';
    h += '<div class="stats"><div class="stat"><b>' + week + '</b><span>new this week</span></div><div class="stat"><b>' + unread + '</b><span>unread</span></div><div class="stat"><b>' + S.saved.length + '</b><span>saved</span></div></div>';
    if (!S.prefs.notif) h += '<div class="remind">' + ICON.bell + '<div class="t"><b>Get the brief every morning</b>A local reminder at ' + fmtTime(S.prefs.hour, S.prefs.minute) + ' on this device.</div><div class="switch" data-notif role="switch" aria-checked="false"></div></div>';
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
      '<button class="cell" data-refresh><div class="l">Check for new briefings</div>' + ICON.chev + '</button></div>';
    h += '<div class="group-h">Daily brief</div><div class="group">' +
      '<div class="cell"><div class="l">Morning reminder<small>A local notification on this device</small></div><div class="switch' + (S.prefs.notif ? ' on' : '') + '" data-notif role="switch" aria-checked="' + S.prefs.notif + '"></div></div>' +
      '<div class="cell"><div class="l">Time</div><select id="notifTime">' + times.map(function (t) { return '<option value="' + t + '"' + (S.prefs.hour === t ? ' selected' : '') + '>' + fmtTime(t, 0) + '</option>'; }).join('') + '</select></div></div>';
    h += '<div class="group-h">Your data</div><div class="group">' +
      '<button class="cell" data-clearsaved><div class="l">Clear saved briefings<small>' + S.saved.length + ' saved on this device</small></div>' + ICON.chev + '</button>' +
      '<button class="cell" data-clearread><div class="l">Clear reading history<small>Marks every briefing as unread</small></div>' + ICON.chev + '</button></div>';
    h += '<div class="group-h">About</div><div class="group">' +
      '<div class="about"><img src="img/mark.png" alt=""><div><b>Voxarc Feed</b><p>Policy intelligence from Voxarc Lab. Free to read, with your saved briefings and settings kept on this device.</p></div></div>' +
      '<button class="cell" data-url="' + CFG.siteUrl + '"><div class="l">About Voxarc Lab</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-url="' + CFG.privacyUrl + '"><div class="l">Privacy Policy</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-url="' + CFG.contactUrl + '"><div class="l">Contact and Support</div>' + ICON.chev + '</button>' +
      '<button class="cell" data-mail="Voxarc Feed feedback"><div class="l">Send feedback</div><div class="r">' + esc(CFG.feedbackEmail) + '</div></button>' +
      '<div class="cell"><div class="l">Version</div><div class="r" id="appVersion">' + esc(CFG.version) + '</div></div></div>';
    h += '<div class="foot">Voxarc Feed by Voxarc Lab. Analysis summarizes public sources, which are linked in every briefing. Not legal or investment advice.</div></div>';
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
      '<div class="ameta"><span>Voxarc Lab</span><span>·</span><span>' + esc(fmtDate(i.published)) + '</span><span>·</span><span>' + readMins(i) + ' min read</span></div>' +
      '<div class="tagrow">' + (i.topics || []).map(function (t) { return '<span class="tag">' + esc(TOPIC_LABEL[t] || t) + '</span>'; }).join('') + '</div>' +
      '<div class="ractions" role="group" aria-label="React or share">' + reactHTML(i.id, true) + '<span class="sp"></span><button class="rx" data-share="' + esc(i.id) + '" aria-label="Share briefing">' + ICON.share + 'Share</button></div>';
    if (i.stat && i.stat.value) h += '<div class="statbox"><b>' + esc(i.stat.value) + '</b><span>' + esc(i.stat.label) + '</span></div>';
    if (i.keyPoints && i.keyPoints.length) h += '<div class="kp"><h5>At a glance</h5><ul>' + i.keyPoints.map(function (k) { return '<li>' + esc(k) + '</li>'; }).join('') + '</ul></div>';
    h += '<div class="body">' + bodyHTML(i.body) + '</div>';
    if (i.sources && i.sources.length) h += '<div class="sources"><h5>Sources</h5>' + i.sources.map(function (s) {
      var u = safeUrl(s.url);
      return (u ? '<button class="src" data-url="' + esc(u) + '">' : '<div class="src">') + '<span class="pub">' + esc(s.publisher) + '</span> · ' + esc(s.title) + '<small>' + esc(s.date || '') + '</small>' + (u ? '</button>' : '</div>'); }).join('') + '</div>';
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
    render(); refreshReader();
  }
  function refreshReader() { if (S.current) { var sc = $('#rscroll'), y = sc ? sc.scrollTop : 0; openArticle(S.current, true); if ($('#rscroll')) $('#rscroll').scrollTop = y; } }
  function toggleReact(id, r) {
    if (!byId(id)) return;
    var off = reactionOf(id) === r;
    if (off) delete S.reactions[id]; else S.reactions[id] = { r: r, t: Date.now() };
    store.set('vx.reactions', S.reactions); haptic();
    var m = $('#main'), y = m.scrollTop; render(); m.scrollTop = y; refreshReader();
  }
  function shareItem(id) {
    var i = byId(id); if (!i) return;
    var lead = (i.stat && i.stat.value ? i.stat.value + ': ' + i.stat.label : (i.summary || '')).replace(/\s+/g, ' ');
    if (lead.length > 180) lead = lead.slice(0, 177).replace(/\s+\S*$/, '') + '...';
    var text = i.title + '\n\n' + lead + '\n\nVoxarc Lab policy signal, read more in Voxarc Feed.';
    haptic();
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
      if (p.display !== 'granted') { toast(Cap && typeof Cap.getPlatform === 'function' && Cap.getPlatform() === 'android' ? 'Allow notifications in Settings to get the brief' : 'Allow notifications in iOS Settings to get the brief'); return; }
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
  function confirmClearSaved() {
    if (!S.saved.length) { toast('No saved briefings to clear'); return; }
    sheet('<h3>Clear saved briefings?</h3><p>This removes all ' + S.saved.length + ' saved briefing' + (S.saved.length === 1 ? '' : 's') + ' from this device. The briefings stay in the feed.</p>' +
      '<button class="btn primary" data-clearsavedok>Clear saved briefings</button><button class="btn ghost" data-closesheet>Cancel</button>');
  }
  function mail(subject) { var url = 'mailto:' + CFG.feedbackEmail + '?subject=' + encodeURIComponent(subject); window.location.href = url; }

  /* ---------- events ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-react],[data-savedview],[data-bm],[data-open],[data-topic],[data-tab],[data-share],[data-back],[data-url],[data-notif],[data-fs],[data-clearsaved],[data-clearsavedok],[data-closesheet],[data-mail],[data-refresh],[data-clearread],[data-clear],[data-textsize],#btnSearch,#sheet');
    if (!t) return;
    if (t.id === 'sheet') { if (e.target === t) closeSheet(); return; }
    if (t.dataset.react) { e.stopPropagation(); toggleReact(t.dataset.rid, t.dataset.react); return; }
    if (t.dataset.savedview) { S.savedView = t.dataset.savedview; haptic(); render(); $('#main').scrollTop = 0; return; }
    if (t.dataset.bm) { e.stopPropagation(); toggleSave(t.dataset.bm); return; }
    if (t.dataset.open) { openArticle(t.dataset.open); return; }
    if (t.dataset.topic) { S.topic = t.dataset.topic; haptic(); render(); $('#main').scrollTop = 0; return; }
    if (t.dataset.tab) { if (S.tab === t.dataset.tab) { $('#main').scrollTop = 0; } S.tab = t.dataset.tab; if (!wide() && S.current) closeArticle(); render(); return; }
    if (t.dataset.share) { e.stopPropagation(); shareItem(t.dataset.share); return; }
    if (t.hasAttribute('data-back')) { if (history.state && history.state.a) history.back(); else closeArticle(); return; }
    if (t.dataset.url) { openUrl(t.dataset.url); return; }
    if (t.hasAttribute('data-notif')) { setNotif(!S.prefs.notif); return; }
    if (t.dataset.fs) { S.prefs.fs = +t.dataset.fs; applyFs(); store.set('vx.prefs', S.prefs); render(); return; }
    if (t.hasAttribute('data-clearsaved')) { confirmClearSaved(); return; }
    if (t.hasAttribute('data-clearsavedok')) { closeSheet(); S.saved = []; store.set('vx.saved', S.saved); haptic(); render(); toast('Saved briefings cleared'); return; }
    if (t.hasAttribute('data-closesheet')) { closeSheet(); return; }
    if (t.dataset.mail) { closeSheet(); mail(t.dataset.mail); return; }
    if (t.hasAttribute('data-refresh')) { refreshRemote(true); return; }
    if (t.hasAttribute('data-clearread')) { S.read = {}; store.set('vx.read', S.read); render(); toast('Reading history cleared. All briefings are unread'); return; }
    if (t.hasAttribute('data-clear')) { S.query = ''; render(); return; }
    if (t.hasAttribute('data-textsize')) { var o = [15, 17, 19, 21]; S.prefs.fs = o[(o.indexOf(S.prefs.fs) + 1) % o.length]; applyFs(); store.set('vx.prefs', S.prefs); return; }
    if (t.id === 'btnSearch') { S.tab = 'feed'; S.searchOpen = !S.searchOpen; if (!S.searchOpen) S.query = ''; if (!wide() && S.current) closeArticle(); render(); if (S.searchOpen) { var q = $('#q'); if (q) q.focus(); } return; }
  });
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && e.target.getAttribute && e.target.getAttribute('role') === 'button' && e.target.tagName === 'SPAN') { e.preventDefault(); e.target.click(); }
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

  /* ---------- iOS extras: Spotlight search and home-screen quick actions ---------- */
  // VoxarcNative is a small plugin compiled into the iOS app. On the web and Android it is absent and these are no-ops.
  function spotlightIndex() {
    var nx = plugin('VoxarcNative'); if (!nx || typeof nx.indexBriefings !== 'function') return;
    var items = S.items.slice(0, 200).map(function (i) {
      return { id: String(i.id), title: String(i.title || ''), summary: String(i.summary || ''), topic: TOPIC_LABEL[category(i)] || '' };
    });
    try { var pr = nx.indexBriefings({ items: items }); if (pr && pr.catch) pr.catch(function () {}); } catch (e) {}
  }
  var ROUTES = { latest: 1, saved: 1, search: 1, brief: 1, open: 1 };
  function handleRoute(r) {
    if (!r || typeof r.route !== 'string' || !ROUTES[r.route]) return;
    if (!$('#sheet').hidden) closeSheet();
    S.pendingOpen = null;
    if (r.route === 'open') {
      if (!r.id) return;
      // A home-screen widget can show a briefing this device has not downloaded yet: open it once the refresh brings it in.
      if (!byId(String(r.id))) { S.pendingOpen = String(r.id); return; }
      if (S.tab === 'settings') { S.tab = 'feed'; render(); }
      openArticle(String(r.id)); return;
    }
    if (S.current && !wide()) closeArticle();
    if (r.route === 'latest') {
      S.tab = 'feed'; S.topic = 'all'; S.query = ''; S.searchOpen = false; render(); $('#main').scrollTop = 0;
      if (S.items[0]) openArticle(S.items[0].id);
    } else if (r.route === 'saved') {
      S.tab = 'saved'; S.savedView = 'saved'; render(); $('#main').scrollTop = 0;
    } else if (r.route === 'brief') {
      S.tab = 'brief'; render(); $('#main').scrollTop = 0;
    } else if (r.route === 'search') {
      S.tab = 'feed'; S.searchOpen = true; render(); $('#main').scrollTop = 0; var q = $('#q'); if (q) q.focus();
    }
  }
  window.addEventListener('voxarc:route', function (e) { handleRoute(e && e.detail); });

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
    var nx = plugin('VoxarcNative');
    if (nx && typeof nx.addListener === 'function') { try { nx.addListener('route', handleRoute); } catch (e) {} }
    var app = plugin('App');
    if (app) {
      app.getInfo().then(function (i) { if (i && i.version) { CFG.version = i.version + (i.build ? ' (' + i.build + ')' : ''); var v = $('#appVersion'); if (v) v.textContent = CFG.version; } }).catch(function () {});
      app.addListener('backButton', function () { if (!$('#sheet').hidden) closeSheet(); else if (S.current && !wide()) closeArticle(); else if (S.tab !== 'feed') { S.tab = 'feed'; render(); } else app.exitApp(); });
      app.addListener('resume', function () { refreshRemote(false); scheduleNotif(); });
    }
  }
  Promise.all([loadBundled(), store.get('vx.feedCache'), store.get('vx.saved'), store.get('vx.read'), store.get('vx.prefs'), store.get('vx.reactions')]).then(function (r) {
    var bundled = r[0], cache = r[1];
    S.items = mergeFeeds(validFeed(bundled) ? bundled.items : [], cache && Array.isArray(cache.items) ? cache.items : []);
    S.saved = Array.isArray(r[2]) ? r[2] : []; S.read = r[3] || {}; if (cache && cache.updated) S.updated = cache.updated;
    if (r[4]) for (var k in r[4]) S.prefs[k] = r[4][k];
    S.reactions = r[5] && typeof r[5] === 'object' ? r[5] : {};
    applyFs(); initNative(); render();
    var ss = plugin('SplashScreen'); if (ss) setTimeout(function () { ss.hide().catch(function () {}); }, 150);
    spotlightIndex();
    var nx = plugin('VoxarcNative'); // a quick action or Spotlight result that launched the app
    if (nx && typeof nx.takePendingRoute === 'function') { try { nx.takePendingRoute().then(handleRoute).catch(function () {}); } catch (e) {} }
    refreshRemote(false); scheduleNotif();
  });
})();
