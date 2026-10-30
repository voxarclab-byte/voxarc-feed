"""Shared harness for the UI tests and screenshot scripts (www/ served from disk in headless Chromium)."""
import json, os, re, sys, mimetypes
from playwright.sync_api import sync_playwright
WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'www')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
FEED = json.load(open(os.path.join(WWW, 'data', 'feed.json')))
WIDGET_FALLBACK = os.path.join(os.path.dirname(WWW), 'ios', 'App', 'VoxarcFeedWidget', 'fallback_feed.json')
N = len(FEED['items'])
fails, notes = [], []
def check(cond, msg):
    (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)

# Stand-in for the native runtime: the app sees an iOS device with only the VoxarcNative plugin (Spotlight + quick actions).
FAKE_NATIVE = '''window.Capacitor = { isNativePlatform: function () { return true; }, Plugins: { VoxarcNative: {
  addListener: function (ev, cb) { (window.__nxListeners = window.__nxListeners || {})[ev] = cb; return Promise.resolve({ remove: function () {} }); },
  indexBriefings: function (o) { (window.__nxIndexed = window.__nxIndexed || []).push(o); return Promise.resolve({ indexed: o.items.length }); },
  takePendingRoute: function () { return Promise.resolve(window.__nxPending || {}); }
} } };'''

def serve(route, remote_feed=None, offline=False, fake_native=False, no_bundle=False):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if no_bundle and path == 'data/feed.json':
            return route.fulfill(status=404, body='')
        if fake_native and path.startswith('js/vendor/'):
            return route.fulfill(status=200, body=FAKE_NATIVE if path.endswith('capacitor.js') else '', content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp):
            return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    if 'raw.githubusercontent.com' in url and remote_feed and not offline:
        return route.fulfill(status=200, body=json.dumps(remote_feed), content_type='text/plain; charset=utf-8', headers={'access-control-allow-origin': '*'})
    return route.abort('internetdisconnected' if offline else 'failed')

# Existing suites test the feed itself, so they start as a returning user (first-run onboarding already done).
ONBOARDED = "if (!localStorage.getItem('vx.onboarded')) localStorage.setItem('vx.onboarded', JSON.stringify({t: 1, v: 1}));"
def new_page(b, w, h, state=None, remote=None, offline=False, fake_native=False, init='', onboarded=True, no_bundle=False, ctx=None):
    kw = dict(viewport={'width': w, 'height': h}, device_scale_factor=1, is_mobile=w < 900, has_touch=True, storage_state=state); kw.update(ctx or {})
    c = b.new_context(**kw)
    errs = []
    if onboarded: init = ONBOARDED + init
    c.route('**/*', lambda r: serve(r, remote, offline, fake_native, no_bundle))
    pg = c.new_page()
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and 'ERR_' not in m.text and errs.append('console: ' + m.text))
    pg.add_init_script("window.__opened=[]; window.open=function(u){window.__opened.push(u);return null}; navigator.share=function(d){window.__shared=d;return Promise.resolve()};" + init)
    pg.goto(ORIGIN + 'index.html'); pg.wait_for_timeout(900)
    return c, pg, errs

BAD = re.compile(r'(?i:undefined|\bnull\b|\[\[|\]\]|lorem ipsum|\bTODO\b|placeholder|glide|grok|\bbot\b|Voxarc Labs|is attached|deck attached|report attached|deck below|in the comments)|\bNaN\b')
def visible_text(pg): return pg.inner_text('#app')
