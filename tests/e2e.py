"""End-to-end UI test of the bundled Voxarc Feed web UI (www/) in headless Chromium at iPhone and iPad sizes.
Serves www/ from disk through request interception, so it also runs in simulated airplane mode."""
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

def serve(route, remote_feed=None, offline=False, fake_native=False):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if fake_native and path.startswith('js/vendor/'):
            return route.fulfill(status=200, body=FAKE_NATIVE if path.endswith('capacitor.js') else '', content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp):
            return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    if 'raw.githubusercontent.com' in url and remote_feed and not offline:
        return route.fulfill(status=200, body=json.dumps(remote_feed), content_type='text/plain; charset=utf-8', headers={'access-control-allow-origin': '*'})
    return route.abort('internetdisconnected' if offline else 'failed')

def new_page(b, w, h, state=None, remote=None, offline=False, fake_native=False, init=''):
    c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1, is_mobile=w < 900, has_touch=True, storage_state=state)
    errs = []
    c.route('**/*', lambda r: serve(r, remote, offline, fake_native))
    pg = c.new_page()
    pg.on('pageerror', lambda e: errs.append('pageerror: ' + str(e)))
    pg.on('console', lambda m: m.type == 'error' and 'Failed to load resource' not in m.text and 'ERR_' not in m.text and errs.append('console: ' + m.text))
    pg.add_init_script("window.__opened=[]; window.open=function(u){window.__opened.push(u);return null}; navigator.share=function(d){window.__shared=d;return Promise.resolve()};" + init)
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
        # card action row: on-device reactions and share
        c0 = FEED['items'][0]['id']
        rx = lambda r: f'#main .card[data-open="{c0}"] [data-react="{r}"]'
        reac = lambda: pg.evaluate("JSON.parse(localStorage.getItem('vx.reactions') || '{}')")
        check(pg.locator('#main .card [data-react]').count() == 3 * N and pg.locator('#main .card [data-share]').count() == N, f'{label}: every card has Like, Dislike, Amused and Share')
        pg.click(rx('like')); pg.wait_for_timeout(80)
        check(reac().get(c0, {}).get('r') == 'like' and pg.get_attribute(rx('like'), 'aria-pressed') == 'true' and 'on' in pg.get_attribute(rx('like'), 'class'), f'{label}: Like on a card is stored on the device and shown as active')
        check(not pg.evaluate("document.getElementById('reader').classList.contains('open')") or wide, f'{label}: tapping a reaction does not open the article')
        pg.click(rx('dislike')); pg.wait_for_timeout(80)
        check(reac().get(c0, {}).get('r') == 'dislike' and pg.get_attribute(rx('like'), 'aria-pressed') == 'false', f'{label}: only one reaction at a time')
        pg.click(rx('amused')); pg.click(rx('amused')); pg.wait_for_timeout(80)
        check(c0 not in reac(), f'{label}: tapping the same reaction again clears it')
        check(pg.get_attribute(rx('like'), 'aria-label') == 'Like' and pg.get_attribute(rx('amused'), 'aria-label') == 'Amused', f'{label}: reactions have accessible labels')
        pg.evaluate('window.__shared = null')
        pg.click(f'#main .card[data-open="{c0}"] [data-share]'); pg.wait_for_timeout(100)
        check(pg.evaluate('!!window.__shared && window.__shared.title.length > 0 && window.__shared.url.startsWith("https://")'), f'{label}: Share on a card opens the share sheet with title, text and link')
        check(not pg.evaluate("document.getElementById('reader').classList.contains('open')") or wide, f'{label}: card Share does not open the article')
        check(pg.locator('text=/comment/i').count() == 0, f'{label}: no comment button')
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
        check(pg.locator('#reader .ractions [data-react]').count() == 3 and pg.locator('#reader .ractions [data-share]').count() == 1, f'{label}: reader has the reaction and share row')
        pg.click('#reader [data-react="like"]'); pg.wait_for_timeout(80)
        check(pg.get_attribute('#reader [data-react="like"]', 'aria-pressed') == 'true' and reac().get(first, {}).get('r') == 'like', f'{label}: Like from the reader')
        check(pg.get_attribute(f'#main .card[data-open="{first}"] [data-react="like"]', 'aria-pressed') == 'true', f'{label}: reader reaction is reflected on the feed card')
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
        pg.click('[data-savedview="liked"]'); pg.wait_for_timeout(100)
        check(pg.locator('#main .card').count() == 1 and 'Liked' in visible_text(pg), f'{label}: Liked filter in Saved lists the liked briefing')
        pg.click('[data-savedview="saved"]'); pg.wait_for_timeout(100)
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
        check('Voxarc Feed by Voxarc Lab. Analysis summarizes public sources' in st, f'{label}: settings footer reads "Voxarc Lab" and uses US spelling')
        check(not re.search(r'(?i)\bInc\b|summaris|Voxarc Labs', st), f'{label}: settings has no "Inc.", no "Labs" and no UK "summarises"')
        pg.select_option('#notifTime', '7'); pg.wait_for_timeout(100)
        check('7:00 AM' in pg.inner_text('#toast'), f'{label}: reminder time can be changed')
        pg.click('[data-fs="21"]'); check(pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--fs').trim()") == '21px', f'{label}: text size setting')
        pg.click('[data-refresh]'); pg.wait_for_timeout(600); check(len(pg.inner_text('#toast')) > 5, f'{label}: check for new briefings gives feedback ({pg.inner_text("#toast")})')
        check(not re.search(r'(?i)account|sign.?in|log.?in|workspace|glide', st), f'{label}: settings has no account or sign-in wording')
        for want in ['Daily brief', 'Text size', 'Clear saved briefings', 'Clear reading history', 'About Voxarc Lab', 'Privacy Policy', 'Contact and Support', 'Send feedback', 'Version']:
            check(want.lower() in st.lower(), f'{label}: settings shows "{want}"')
        pg.click('[data-clearread]'); pg.wait_for_timeout(100); check('unread' in pg.inner_text('#toast'), f'{label}: clear reading history')
        pg.click('[data-clearsaved]'); pg.wait_for_timeout(100)
        check(pg.is_visible('#sheet') and 'Clear saved briefings?' in pg.inner_text('#sheet'), f'{label}: clear saved asks for confirmation')
        pg.click('#sheet [data-closesheet]'); check(not pg.is_visible('#sheet'), f'{label}: sheet closes')
        state = c.storage_state()
        for u in ['https://voxarclab.io', 'https://voxarclab.io/privacy', 'https://voxarclab.io/contact']:
            pg.click(f'[data-url="{u}"]'); pg.wait_for_timeout(50)
        check(pg.evaluate("['https://voxarclab.io', 'https://voxarclab.io/privacy', 'https://voxarclab.io/contact'].every(u => window.__opened.includes(u))"), f'{label}: About, Privacy Policy and Contact links open')
        pg.evaluate("document.querySelector('[data-mail]').click()"); pg.wait_for_timeout(150)
        pg.click('[data-clearsaved]'); pg.click('#sheet [data-clearsavedok]'); pg.wait_for_timeout(100)
        check('cleared' in pg.inner_text('#toast') and pg.evaluate("JSON.parse(localStorage.getItem('vx.saved')).length") == 0, f'{label}: clear saved briefings works')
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
        pg.click('[data-savedview="liked"]'); check(pg.locator('#main .card').count() == 1, f'{label} offline: reactions persist after restart')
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
        # hardening: hostile values in a remote feed item are neutralized
        hostile = dict(FEED['items'][0]); hostile.update({'id': 'test-hostile-1', 'published': '2027-01-01T08:00:00Z', 'title': 'Hardening test item', 'titleMarkup': 'Hardening test item',
            'readMinutes': '7<b>bold</b>', 'primary': 'ai" onmouseover="alert(1)', 'topics': ['zzz', 'arctic'],
            'sources': [{'publisher': 'Pub A', 'title': 'Script link', 'url': 'javascript:alert(1)'}, {'publisher': 'Pub B', 'title': 'Plain http link', 'url': 'http://example.com/a'},
                        {'publisher': 'Pub C', 'title': 'Secure link', 'url': 'https://example.com/secure'}]})
        nomins = dict(hostile); nomins.update({'id': 'test-hostile-2', 'published': '2026-12-31T08:00:00Z', 'title': 'Hardening test item two', 'titleMarkup': 'Hardening test item two', 'readMinutes': 'soon', 'primary': None, 'topics': []})
        c, pg, errs = new_page(b, w, h, remote={'version': 1, 'items': [hostile, nomins]}); pg.wait_for_timeout(900)
        card = '#main .card[data-open="test-hostile-1"]'
        check(pg.locator(card).count() == 1, f'{label}: hostile test item is listed')
        check('7 min read' in pg.inner_text(card), f'{label}: readMinutes is parsed as a number (7)')
        check(pg.locator(card + ' .meta b').count() == 0 and '<b>' not in pg.inner_html(card + ' .meta'), f'{label}: readMinutes cannot inject markup')
        check('1 min read' in pg.inner_text('#main .card[data-open="test-hostile-2"]'), f'{label}: non-numeric readMinutes falls back to 1 min')
        cls = pg.get_attribute(card + ' .cover', 'class') or ''
        check(cls == 'cover cover-arctic', f'{label}: unknown primary is not used in a class name (got "{cls}")')
        check(pg.evaluate("document.querySelectorAll('[onmouseover]').length") == 0, f'{label}: no injected attributes in the feed')
        pg.click('[data-topic="ai"]'); pg.wait_for_timeout(120); pg.click('[data-topic="all"]'); pg.wait_for_timeout(120)
        check(pg.get_attribute('#main .card[data-open="test-hostile-2"]', 'class') is not None, f'{label}: item with no topics still renders')
        pg.evaluate('id => document.querySelector(`[data-open="${id}"]`).click()', 'test-hostile-1'); pg.wait_for_timeout(350)
        rt = pg.inner_text('#reader')
        check('7 min read' in rt and pg.locator('#reader .ameta b').count() == 0, f'{label}: reader shows parsed read time')
        check(pg.locator('#reader .src[data-url]').count() == 1 and pg.get_attribute('#reader .src[data-url]', 'data-url') == 'https://example.com/secure', f'{label}: only https sources are tappable links')
        check('Script link' in rt and 'Plain http link' in rt, f'{label}: non-https sources are still listed as text')
        pg.evaluate('window.__opened = []')
        pg.evaluate('''() => { for (const u of ['javascript:alert(1)', 'http://example.com/x', 'data:text/html,hi', 'file:///etc/passwd', ' https://ok.example.com/y ', 'HTTPS://upper.example.com']) {
            const e = document.createElement('button'); e.setAttribute('data-url', u); document.body.appendChild(e); e.click(); e.remove(); } }''')
        opened = pg.evaluate('window.__opened')
        check(opened == ['https://ok.example.com/y', 'HTTPS://upper.example.com'], f'{label}: openUrl opens only https:// links ({opened})')
        check(not errs, f'{label}: hardening run has no JS errors ' + ('; '.join(errs[:3])))
        c.close()
        # iOS quick actions and Spotlight: the web layer's side of the VoxarcNative contract
        ids = [i['id'] for i in sorted(FEED['items'], key=lambda i: i['published'], reverse=True)]
        c, pg, errs = new_page(b, w, h, fake_native=True)
        idx = pg.evaluate('window.__nxIndexed || []')
        check(len(idx) == 1 and len(idx[0]['items']) == N, f'{label}: launch indexes all {N} briefings for Spotlight')
        it0 = idx[0]['items'][0] if idx else {}
        check(set(it0.keys()) == {'id', 'title', 'summary', 'topic'} and all(isinstance(it0[k], str) and it0[k] for k in it0), f'{label}: Spotlight entries carry id, title, summary and topic')
        check(pg.evaluate("typeof (window.__nxListeners || {}).route") == 'function', f'{label}: route listener registered with the native layer')
        route = lambda r: (pg.evaluate('r => window.__nxListeners.route(r)', r), pg.wait_for_timeout(350))
        route({'route': 'saved'}); check(pg.get_attribute('[data-tab="saved"]', 'class') == 'active' and 'Saved' in pg.inner_text('#main .section-h'), f'{label}: Saved quick action opens Saved')
        route({'route': 'brief'}); check(pg.get_attribute('[data-tab="brief"]', 'class') == 'active' and pg.locator('#main .tile').count() == 4, f'{label}: Daily Brief quick action opens the brief')
        route({'route': 'search'}); check(pg.is_visible('#q') and pg.evaluate("document.activeElement && document.activeElement.id") == 'q', f'{label}: Search quick action opens search with the field focused')
        pg.click('#btnSearch'); pg.wait_for_timeout(150)
        route({'route': 'latest'}); check(pg.evaluate("document.getElementById('reader').classList.contains('open')") and [i for i in FEED['items'] if i['id'] == ids[0]][0]['title'][:30] in pg.inner_text('#reader'), f'{label}: Latest briefing quick action opens the newest briefing')
        pg.go_back(); pg.wait_for_timeout(400)
        target = ids[7]; title = [i for i in FEED['items'] if i['id'] == target][0]['title']
        route({'route': 'open', 'id': target}); check(title[:30] in pg.inner_text('#reader'), f'{label}: tapping a Spotlight result opens that briefing')
        pg.go_back(); pg.wait_for_timeout(400)
        route({'route': 'open', 'id': 'no-such-briefing'}); route({'route': 'evil'}); route(None); route({'route': 'open'})
        check(not pg.evaluate("document.getElementById('reader').classList.contains('open')") and not errs, f'{label}: unknown routes and ids are ignored safely')
        c.close()
        c, pg, errs = new_page(b, w, h, fake_native=True, init="window.__nxPending = {route: 'open', id: '" + ids[3] + "'};")
        t3 = [i for i in FEED['items'] if i['id'] == ids[3]][0]['title']
        check(t3[:30] in pg.inner_text('#reader') and not errs, f'{label}: cold launch from Spotlight opens the briefing')
        c.close()
        c, pg, errs = new_page(b, w, h, fake_native=True, init="window.__nxPending = {route: 'saved'};")
        check(pg.get_attribute('[data-tab="saved"]', 'class') == 'active' and not errs, f'{label}: cold launch from a quick action opens that screen')
        c.close()
        # Home-screen widget: voxarcfeed://open?id=... reaches the web layer as the same 'open' route
        wfb = json.load(open(WIDGET_FALLBACK))['items']
        check(len(wfb) >= 3 and all(x['id'] in ids for x in wfb), f'{label}: every widget fallback briefing exists in the bundled feed')
        c, pg, errs = new_page(b, w, h, fake_native=True, offline=True, init="window.__nxPending = {route: 'open', id: '" + wfb[0]['id'] + "'};")
        check(wfb[0]['title'][:30] in pg.inner_text('#reader') and not errs, f'{label}: cold launch from the widget opens its briefing offline')
        c.close()
        c, pg, errs = new_page(b, w, h, fake_native=True, remote={'version': 1, 'items': [extra]}, init="window.__nxPending = {route: 'open', id: 'test-remote-1'};"); pg.wait_for_timeout(800)
        check('Remote update test item' in pg.inner_text('#reader') and not errs, f'{label}: widget briefing newer than the bundled feed opens after the refresh')
        c.close()
        c, pg, errs = new_page(b, w, h, fake_native=True, remote={'version': 1, 'items': [extra]}, init="window.__nxPending = {route: 'open', id: 'gone-briefing'};"); pg.wait_for_timeout(800)
        check(not pg.evaluate("document.getElementById('reader').classList.contains('open')") and pg.locator('#main .card').count() == N + 1 and not errs, f'{label}: widget briefing missing from the feed is ignored safely')
        c.close()
        c, pg, errs = new_page(b, w, h, fake_native=True, remote={'version': 1, 'items': [extra]}); pg.wait_for_timeout(800)
        idx = pg.evaluate('window.__nxIndexed || []')
        check(len(idx) == 2 and len(idx[-1]['items']) == N + 1 and any(x['id'] == 'test-remote-1' for x in idx[-1]['items']), f'{label}: feed refresh with new briefings re-indexes Spotlight')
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
