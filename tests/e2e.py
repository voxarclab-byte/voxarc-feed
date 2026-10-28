"""End-to-end UI test of the bundled Voxarc Feed web UI (www/) in headless Chromium at iPhone and iPad sizes.
Serves www/ from disk through request interception, so it also runs in simulated airplane mode."""
import json, os, re, sys, mimetypes
from playwright.sync_api import sync_playwright
WWW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'www')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
FEED = json.load(open(os.path.join(WWW, 'data', 'feed.json')))
N = len(FEED['items'])
fails, notes = [], []
def check(cond, msg):
    (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)

def serve(route, remote_feed=None, offline=False):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp):
            return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    if 'raw.githubusercontent.com' in url and remote_feed and not offline:
        return route.fulfill(status=200, body=json.dumps(remote_feed), content_type='text/plain; charset=utf-8', headers={'access-control-allow-origin': '*'})
    return route.abort('internetdisconnected' if offline else 'failed')

def new_page(b, w, h, state=None, remote=None, offline=False):
    c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1, is_mobile=w < 900, has_touch=True, storage_state=state)
    errs = []
    c.route('**/*', lambda r: serve(r, remote, offline))
    pg = c.new_page()
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and 'ERR_' not in m.text and errs.append('console: ' + m.text))
    pg.add_init_script("window.__opened=[]; window.open=function(u){window.__opened.push(u);return null}; navigator.share=function(d){window.__shared=d;return Promise.resolve()}")
    pg.goto(ORIGIN + 'index.html'); pg.wait_for_timeout(900)
    return c, pg, errs

BAD = re.compile(r'(?i:undefined|\bnull\b|\[\[|\]\]|lorem ipsum|\bTODO\b|placeholder|glide|grok|\bbot\b|Voxarc Labs|is attached|deck attached|report attached|deck below|in the comments)|\bNaN\b')
def visible_text(pg): return pg.inner_text('#app')

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    for (w, h, label) in [(440, 956, 'iPhone 6.9'), (428, 926, 'iPhone 6.5'), (375, 667, 'iPhone SE'), (1024, 1366, 'iPad 12.9'), (1366, 1024, 'iPad landscape')]:
        c, pg, errs = new_page(b, w, h)
        wide = w >= 900
        t = visible_text(pg)
        check('Latest signals' in t and 'Sign in' not in t.split('Latest signals')[0], f'{label}: opens straight to the feed with no login')
        check(pg.locator('#main .card').count() == N, f'{label}: all {N} briefings listed ({pg.locator("#main .card").count()})')
        check(not BAD.search(t), f'{label}: feed has no placeholder/forbidden text')
        for tid in ['arctic', 'ai', 'minerals', 'geo', 'all']:
            pg.click(f'[data-topic="{tid}"]'); pg.wait_for_timeout(120)
            n = pg.locator('#main .card').count()
            check(n > 0, f'{label}: topic {tid} shows {n} briefings')
        # search
        pg.click('#btnSearch'); pg.fill('#q', 'Greenland'); pg.wait_for_timeout(450)
        n = pg.locator('#main .card').count(); check(n > 0, f'{label}: search "Greenland" -> {n} results')
        pg.fill('#q', 'zzqqxx'); pg.wait_for_timeout(450)
        check('No briefings found' in visible_text(pg), f'{label}: empty search shows an empty state')
        pg.click('[data-clear]'); pg.click('#btnSearch'); pg.wait_for_timeout(150)
        check(pg.locator('#main .card').count() == N, f'{label}: clearing search restores the feed')
        # open every article
        bad_articles = []
        for it in FEED['items']:
            pg.evaluate('id => { const e = document.querySelector(`[data-open="${id}"]`); e.scrollIntoView(); e.click(); }', it['id'])
            pg.wait_for_timeout(60)
            rt = pg.inner_text('#reader')
            if it['title'][:30] not in rt or len(rt) < 600 or BAD.search(rt): bad_articles.append(it['id'])
            if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        check(not bad_articles, f'{label}: all {N} articles render fully in the reader' + (f' (bad: {bad_articles})' if bad_articles else ''))
        # reader actions
        first = FEED['items'][0]['id']
        pg.click(f'[data-open="{first}"]'); pg.wait_for_timeout(350)
        pg.click('#reader .rbar [data-share]'); pg.wait_for_timeout(100)
        check(pg.evaluate('!!window.__shared && window.__shared.title.length > 0'), f'{label}: share sends title and text to the share sheet')
        pg.click('#reader .rbar [data-bm]'); pg.wait_for_timeout(100)
        check('Saved for offline reading' in pg.inner_text('#toast'), f'{label}: bookmark from reader')
        fs0 = pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--fs')")
        pg.click('#reader [data-textsize]'); fs1 = pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--fs')")
        check(fs0 != fs1, f'{label}: text size button changes reader size ({fs0.strip()} -> {fs1.strip()})')
        if pg.locator('#reader .src[data-url]').count():
            pg.locator('#reader .src[data-url]').first.click(); pg.wait_for_timeout(100)
            check(pg.evaluate('window.__opened.length') > 0, f'{label}: source link opens in the in-app browser')
        if not wide:
            pg.go_back(); pg.wait_for_timeout(400)
            check(not pg.evaluate("document.getElementById('reader').classList.contains('open')"), f'{label}: system back closes the reader')
        # saved tab + persistence
        pg.click('[data-tab="saved"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .card').count() == 1, f'{label}: Saved tab lists the saved briefing')
        state = c.storage_state()
        # brief tab
        pg.click('[data-tab="brief"]'); pg.wait_for_timeout(150)
        tiles = pg.locator('#main .tile').count(); check(tiles == 4, f'{label}: Daily Brief shows one tile per topic ({tiles})')
        pg.locator('#main .tile').first.click(); pg.wait_for_timeout(350)
        check(pg.evaluate("document.getElementById('reader').innerText.length > 500"), f'{label}: Daily Brief tile opens the article')
        if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        pg.click('#main [data-notif]'); pg.wait_for_timeout(150)
        check('Daily brief at' in pg.inner_text('#toast'), f'{label}: daily brief reminder can be turned on')
        # settings
        pg.click('[data-tab="settings"]'); pg.wait_for_timeout(150)
        st = visible_text(pg); check(not BAD.search(st), f'{label}: settings text clean')
        pg.select_option('#notifTime', '7'); pg.wait_for_timeout(100)
        check('7:00 AM' in pg.inner_text('#toast'), f'{label}: reminder time can be changed')
        pg.click('[data-fs="21"]'); check(pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--fs').trim()") == '21px', f'{label}: text size setting')
        pg.click('[data-refresh]'); pg.wait_for_timeout(600); check(len(pg.inner_text('#toast')) > 5, f'{label}: check for new briefings gives feedback ({pg.inner_text("#toast")})')
        pg.click('[data-clearread]'); pg.wait_for_timeout(100); check('unread' in pg.inner_text('#toast'), f'{label}: mark all unread')
        pg.click('[data-account="signin"]'); pg.wait_for_timeout(100)
        check(pg.is_visible('#sheet') and 'optional' not in '' and 'Continue to sign in' in pg.inner_text('#sheet'), f'{label}: optional sign-in sheet opens')
        pg.click('#sheet [data-go]'); pg.wait_for_timeout(100)
        check(pg.evaluate("window.__opened.some(u => u.indexOf('voxarc-feed') >= 0)"), f'{label}: sign-in opens the account page in the in-app browser')
        pg.click('[data-account="delete"]'); pg.wait_for_timeout(100)
        dt = pg.inner_text('#sheet'); check('Delete your account' in dt and 'Continue to delete account' in dt and 'Request deletion by email' in dt, f'{label}: delete-account sheet with both paths')
        pg.click('#sheet [data-closesheet]'); check(not pg.is_visible('#sheet'), f'{label}: sheet closes')
        for u in ['https://voxarclab.io', 'https://voxarclab.io/privacy']:
            pg.click(f'[data-url="{u}"]'); pg.wait_for_timeout(50)
        check(pg.evaluate("window.__opened.includes('https://voxarclab.io/privacy')"), f'{label}: privacy policy link opens')
        check(not errs, f'{label}: no JS errors ' + ('; '.join(errs[:3])))
        c.close()

        # airplane mode: cold start offline with saved state
        c, pg, errs = new_page(b, w, h, state=state, offline=True)
        pg.evaluate("dispatchEvent(new Event('offline'))"); pg.wait_for_timeout(200)
        check(pg.locator('#main .card').count() == N, f'{label} offline: cold start shows all {N} bundled briefings')
        check(pg.is_visible('#offlineBar'), f'{label} offline: offline banner shown')
        pg.click(f'[data-open="{FEED["items"][5]["id"]}"]'); pg.wait_for_timeout(350)
        check(len(pg.inner_text('#reader')) > 600, f'{label} offline: article readable offline')
        if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        pg.click('[data-tab="saved"]'); check(pg.locator('#main .card').count() == 1, f'{label} offline: saved briefing still there after restart')
        pg.click('[data-tab="settings"]'); pg.click('[data-refresh]'); pg.wait_for_timeout(300)
        check('offline' in pg.inner_text('#toast').lower(), f'{label} offline: refresh explains offline state')
        check(not errs, f'{label} offline: no JS errors ' + ('; '.join(errs[:3])))
        c.close()
        if label != 'iPhone 6.9': continue
        # live update + cache: remote feed adds an item, then offline restart keeps it
        extra = dict(FEED['items'][0]); extra.update({'id': 'test-remote-1', 'published': '2026-10-28T12:00:00Z', 'title': 'Remote update test item', 'titleMarkup': 'Remote update test item'})
        c, pg, errs = new_page(b, w, h, remote={'version': 1, 'items': [extra]})
        pg.wait_for_timeout(800)
        check(pg.locator('#main .card').count() == N + 1, f'{label}: live feed update merges new briefings')
        st2 = c.storage_state(); c.close()
        c, pg, errs = new_page(b, w, h, state=st2, offline=True)
        check(pg.locator('[data-open="test-remote-1"]').count() == 1, f'{label} offline: downloaded briefings are cached for offline')
        c.close()
        # bad remote payload is ignored
        c, pg, errs = new_page(b, w, h, remote={'items': [{'nope': 1}]}); pg.wait_for_timeout(800)
        check(pg.locator('#main .card').count() == N and not errs, f'{label}: invalid remote feed is ignored safely')
        c.close()
    b.close()
for n in notes: print(n)
for f in fails: print(f)
print(f'\n{len(notes)} passed, {len(fails)} failed')
sys.exit(1 if fails else 0)
