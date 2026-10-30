"""End-to-end UI test of the bundled Voxarc Feed web UI (www/) in headless Chromium at iPhone and iPad sizes.
Serves www/ from disk through request interception, so it also runs in simulated airplane mode."""
import json, os, re, sys, mimetypes, datetime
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
    c = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1, is_mobile=w < 900, has_touch=True, storage_state=state, **(ctx or {}))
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
        # Week 2 shows official "Comments close" deadlines as text; what must not exist is a social comment control.
        check(pg.evaluate("[...document.querySelectorAll('button, [role=button], a')].filter(e => /comment/i.test(e.getAttribute('aria-label') || '') || /^\\s*(add (a )?|write (a )?)?comments?\\s*$/i.test(e.textContent)).length") == 0, f'{label}: no comment button')
        # open every article
        bad_articles = []
        for it in FEED['items']:
            pg.evaluate('id => { const e = document.querySelector(`[data-open="${id}"]`); e.scrollIntoView(); e.click(); }', it['id'])
            pg.wait_for_timeout(60)
            rt = pg.inner_text('#reader')
            if it['title'][:30] not in rt or len(rt) < 600 or BAD.search(rt) or pg.locator('#reader .sowhat.full .sw-row').count() != 3: bad_articles.append(it['id'])
            if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        check(not bad_articles, f'{label}: all {N} articles render fully in the reader with a 3-line So what' + (f' (bad: {bad_articles})' if bad_articles else ''))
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

        # ---------- First run: Week 1 intro, Week 4 light topic picker (all four followed by default) ----------
        FOCUS = {'arctic': 'Sovereignty, shipping and subsea infrastructure', 'ai': 'Compute, export controls and AI regulation',
                 'minerals': 'Supply, prices, stockpiles and processing', 'geo': 'Sanctions, trade controls, energy and chokepoints'}
        c, pg, errs = new_page(b, w, h, onboarded=False); pg.wait_for_timeout(300)
        ot = pg.inner_text('#onboard')
        check(pg.is_visible('#onboard') and 'Policy signals for the North.' in ot, f'{label}: first launch shows the onboarding intro with the value promise')
        check(pg.is_visible('#onboard [data-obskip]') and not re.search(r'(?i)sign.?in|log.?in|account|password', ot), f'{label}: onboarding has Skip and no sign-in of any kind')
        check(not BAD.search(ot), f'{label}: onboarding text clean')
        pg.click('#onboard [data-obnext]'); pg.wait_for_timeout(450)
        ot = pg.inner_text('#onboard')
        check(pg.locator('#onboard [data-ob="topics"]').count() == 4 and 'Follow your topics' in ot, f'{label}: topic picker offers 4 topics')
        check(pg.locator('#onboard [data-ob="topics"][aria-pressed="true"]').count() == 4, f'{label}: all four topics are followed by default')
        check(pg.inner_text('#onboard [data-obdone]').strip() == 'Follow all topics', f'{label}: picker CTA reads "Follow all topics" by default')
        otc = pg.evaluate("document.getElementById('onboard').textContent")  # short screens hide option descriptions to fit (Week 1 rule)
        check(all(f in (ot if h > 700 else otc) for f in FOCUS.values()), f'{label}: picker shows each desk focus line')
        check(pg.is_visible('#onboard [data-obskip]') and not re.search(r'(?i)sign.?in|log.?in|account|password|e-?mail', ot) and not BAD.search(ot) and '\u2014' not in ot, f'{label}: picker is skippable, has no sign-in and clean copy with no em-dash')
        check(pg.locator('#onboard [data-ob="regions"], #onboard [data-ob="roles"]').count() == 0, f'{label}: first run is light: no regions or role step')
        pg.click('#onboard [data-v="ai"]'); pg.click('#onboard [data-v="geo"]')
        check(pg.get_attribute('#onboard [data-v="arctic"]', 'aria-pressed') == 'true' and pg.get_attribute('#onboard [data-v="ai"]', 'aria-pressed') == 'false', f'{label}: topic choices toggle and expose aria-pressed')
        check(pg.inner_text('#onboard [data-obdone]').strip() == 'Follow 2 topics', f'{label}: picker CTA counts the followed topics')
        pg.click('#onboard [data-obback]'); pg.wait_for_timeout(450); pg.click('#onboard [data-obnext]'); pg.wait_for_timeout(450)
        check(pg.get_attribute('#onboard [data-v="ai"]', 'aria-pressed') == 'false' and pg.get_attribute('#onboard [data-v="minerals"]', 'aria-pressed') == 'true', f'{label}: Back keeps earlier choices')
        pg.click('#onboard [data-obdone]'); pg.wait_for_timeout(1700)
        fol = pg.evaluate("(JSON.parse(localStorage.getItem('vx.follow') || 'null') || {}).topics")
        check(fol == ['arctic', 'minerals'], f'{label}: followed topics are stored on the device ({fol})')
        check(not pg.is_visible('#onboard') and 'Your 3 signals' in visible_text(pg), f'{label}: onboarding lands on "Your 3 signals" within 2 s')
        sigs = pg.locator('#main .sig').count(); check(sigs == 3, f'{label}: exactly 3 personalized signals ({sigs})')
        sig_ids = pg.evaluate("[...document.querySelectorAll('#main .sig-btn')].map(e => e.dataset.open)")
        tp = {i['id']: set(i.get('topics') or []) for i in FEED['items']}
        check(all(tp[x] & {'arctic', 'minerals'} for x in sig_ids), f'{label}: signals come only from followed topics')
        exp_fy = [i['id'] for i in FEED['items'] if set(i.get('topics') or []) & {'arctic', 'minerals'}]
        shown_fy = pg.evaluate("[...document.querySelectorAll('#main .card')].map(e => e.dataset.open)")
        check(sorted(shown_fy) == sorted(exp_fy), f'{label}: For you lists only followed topics ({len(shown_fy)} of {N})')
        check(pg.inner_text('.chips [aria-selected="true"]').strip() == 'For you', f'{label}: For you chip is selected after first run')
        check('Following Arctic and Critical minerals' in visible_text(pg), f'{label}: For you says which topics it follows')
        dl_ids = pg.evaluate("[...document.querySelectorAll('#main .dlsec .dl-row')].map(e => e.dataset.open)")
        check(all(tp[x] & {'arctic', 'minerals'} for x in dl_ids), f'{label}: For you deadlines come only from followed topics')
        read = pg.evaluate("JSON.parse(localStorage.getItem('vx.read') || '{}')")
        old = [i['id'] for i in FEED['items'] if i['published'] < '2026-10-23']
        check(all(i in read for i in old) and pg.locator('#main .card .dot').count() < 15, f'{label}: briefings older than 7 days start as read ({pg.locator("#main .card .dot").count()} unread dots)')
        pg.click('[data-topic="geo"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .card').count() == sum(1 for i in FEED['items'] if 'geo' in (i.get('topics') or [])), f'{label}: an unfollowed desk is still one tap away')
        pg.click('[data-topic="all"]'); pg.wait_for_timeout(150)
        pg.click('#btnSearch'); pg.fill('#q', 'Hormuz'); pg.wait_for_timeout(450)
        check(pg.locator('#main .card').count() >= 1, f'{label}: search still finds briefings in unfollowed topics')
        pg.click('#btnSearch'); pg.wait_for_timeout(150)
        check(not errs, f'{label}: onboarding has no JS errors ' + '; '.join(errs[:3]))
        st_ob = c.storage_state(); c.close()
        c, pg, errs = new_page(b, w, h, state=st_ob, onboarded=False)
        check(not pg.is_visible('#onboard') and pg.locator('#main .sig').count() == 3 and pg.locator('#main .card').count() == len(exp_fy), f'{label}: onboarding shows once; relaunch opens For you with the saved topics')
        pg.click('[data-tab="brief"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .tile').count() == 2, f'{label}: Daily Brief shows a tile per followed topic')
        pg.click('[data-tab="settings"]'); pg.wait_for_timeout(150)
        stt = visible_text(pg)
        check('Topics you follow' in stt and 'Arctic and Critical minerals' in stt and '2 of 4' in stt, f'{label}: Settings shows the followed topics')
        pg.click('[data-settopics]'); pg.wait_for_timeout(250)
        stt = visible_text(pg)
        check(pg.locator('#main [data-follow][role="switch"]').count() == 4 and pg.get_attribute('[data-follow="arctic"]', 'aria-checked') == 'true' and pg.get_attribute('[data-follow="ai"]', 'aria-checked') == 'false', f'{label}: Settings topics screen has a switch per topic with the saved state')
        check(all(f in stt for f in FOCUS.values()) and not BAD.search(stt) and '\u2014' not in stt and not re.search(r'(?i)account|sign.?in', stt), f'{label}: Settings topics screen copy is clean')
        check(pg.evaluate("[...document.querySelectorAll('[data-follow]')].every(e => e.getAttribute('aria-labelledby') && document.getElementById(e.getAttribute('aria-labelledby')))"), f'{label}: topic switches have accessible names')
        pg.click('[data-follow="ai"]'); pg.wait_for_timeout(120)
        fol = pg.evaluate("JSON.parse(localStorage.getItem('vx.follow')).topics")
        check(fol == ['arctic', 'ai', 'minerals'] and 'Following AI policy' in pg.inner_text('#toast'), f'{label}: following a topic in Settings is saved at once ({fol})')
        for t in ['arctic', 'ai']: pg.click(f'[data-follow="{t}"]'); pg.wait_for_timeout(80)
        pg.click('[data-follow="minerals"]'); pg.wait_for_timeout(120)
        check(pg.evaluate("JSON.parse(localStorage.getItem('vx.follow')).topics") == ['minerals'] and 'at least one' in pg.inner_text('#toast'), f'{label}: the last followed topic cannot be turned off')
        pg.click('[data-tab="feed"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .card').count() == sum(1 for i in FEED['items'] if 'minerals' in (i.get('topics') or [])), f'{label}: For you follows the Settings change')
        pg.click('#main [data-managetopics]'); pg.wait_for_timeout(250)
        check(pg.get_attribute('[data-tab="settings"]', 'class') == 'active' and pg.locator('[data-follow]').count() == 4, f'{label}: Edit topics on For you opens the Settings topics screen')
        pg.click('[data-followall]'); pg.wait_for_timeout(120)
        check(pg.evaluate("JSON.parse(localStorage.getItem('vx.follow')).topics.length") == 4 and pg.locator('[data-followall]').count() == 0, f'{label}: Follow all topics restores all four')
        pg.click('[data-setback]'); pg.wait_for_timeout(150)
        check('Regions and role' in visible_text(pg) and pg.locator('[data-follow]').count() == 0, f'{label}: Back returns to Settings')
        pg.click('[data-editprofile]'); pg.wait_for_timeout(450)
        check(pg.is_visible('#onboard') and pg.locator('#onboard [data-ob="regions"]').count() == 5, f'{label}: Regions and role editor offers 5 regions')
        pg.click('#onboard [data-v="canada"]'); pg.click('#onboard [data-obnext]'); pg.wait_for_timeout(450)
        check(pg.locator('#onboard [data-ob="roles"]').count() == 6, f'{label}: then 6 roles')
        pg.click('#onboard [data-v="investor"]'); pg.click('#onboard [data-v="gov"]')
        check(pg.locator('#onboard [data-ob="roles"][aria-pressed="true"]').count() == 1, f'{label}: role is single-select')
        pg.click('#onboard [data-obdone]'); pg.wait_for_timeout(300)
        prof = pg.evaluate("JSON.parse(localStorage.getItem('vx.profile') || 'null')")
        check(prof and prof['regions'] == ['canada'] and prof['roles'] == ['gov'] and not pg.is_visible('#onboard'), f'{label}: regions and role are stored on the device')
        check('Canadian North, Government' in visible_text(pg), f'{label}: Settings shows the chosen regions and role')
        pg.click('[data-editprofile]'); pg.wait_for_timeout(450); pg.click('#onboard [data-v="eu"]'); pg.click('#onboard [data-obskip]'); pg.wait_for_timeout(300)
        check(pg.evaluate("JSON.parse(localStorage.getItem('vx.profile')).regions") == ['canada'], f'{label}: Cancel while editing keeps the saved regions')
        check(not errs, f'{label}: edit topics and interests has no JS errors ' + '; '.join(errs[:3]))
        c.close()
        c, pg, errs = new_page(b, w, h, onboarded=False); pg.wait_for_timeout(200)
        pg.click('#onboard [data-obskip]'); pg.wait_for_timeout(300)
        check(not pg.is_visible('#onboard') and pg.evaluate("!!localStorage.getItem('vx.onboarded')") and pg.locator('#main .card').count() == N, f'{label}: Skip goes straight to the feed and is remembered')
        check(pg.evaluate("JSON.parse(localStorage.getItem('vx.follow')).topics.length") == 4, f'{label}: Skip follows all four topics')
        check(pg.locator('#main .sig').count() == 3, f'{label}: skipped users still get 3 signals')
        c.close()
        c, pg, errs = new_page(b, w, h, onboarded=False); pg.wait_for_timeout(200)
        pg.click('#onboard [data-obnext]'); pg.wait_for_timeout(450)
        for t in ['arctic', 'ai', 'minerals', 'geo']: pg.click(f'#onboard [data-v="{t}"]')
        check(pg.inner_text('#onboard [data-obdone]').strip() == 'Follow all topics', f'{label}: with nothing picked the CTA says it will follow all topics')
        pg.click('#onboard [data-obdone]'); pg.wait_for_timeout(1700)
        check(pg.evaluate("JSON.parse(localStorage.getItem('vx.follow')).topics.length") == 4 and pg.locator('#main .card').count() == N, f'{label}: turning every topic off follows all four')
        c.close()
        c, pg, errs = new_page(b, w, h, init="localStorage.setItem('vx.profile', JSON.stringify({topics: ['ai'], regions: [], roles: []}));")
        check(pg.locator('#main .card').count() == sum(1 for i in FEED['items'] if 'ai' in (i.get('topics') or [])), f'{label}: Week 1 interest topics carry over as followed topics')
        c.close()
        c, pg, errs = new_page(b, w, h, onboarded=False, ctx={'reduced_motion': 'reduce'})
        check(pg.locator('#onboard svg.polar').count() == 1 and pg.locator('#onboard svg.polar.draw').count() == 0, f'{label}: reduced motion shows a static intro')
        c.close()
        # ---------- Week 1: accessibility of cards and controls ----------
        c, pg, errs = new_page(b, w, h)
        check(pg.evaluate("document.querySelectorAll('#main button button, #main [role=button] button, #main button [role=button]').length") == 0, f'{label}: no nested interactive controls in the feed')
        check(pg.locator('#main .card .open[data-open]').count() == N, f'{label}: every card has one headline button that opens it')
        check(pg.get_attribute('[data-tab="feed"]', 'aria-current') == 'page' and pg.locator('.chips [role="tab"][aria-selected="true"]').count() == 1, f'{label}: tab bar and topic chips expose the current selection')
        pg.click('[data-tab="brief"]'); pg.wait_for_timeout(100)
        sw = pg.locator('#main [role="switch"]').first
        check(sw.evaluate("e => e.tagName") == 'BUTTON' and (sw.get_attribute('aria-label') or '') != '', f'{label}: switches are focusable buttons with a name')
        pg.click('[data-tab="feed"]'); pg.wait_for_timeout(100)
        if not wide:
            pg.locator('#main .card .open').nth(3).focus(); pg.keyboard.press('Enter'); pg.wait_for_timeout(400)
            check(pg.evaluate("document.activeElement && document.activeElement.id") == 'rtitle' and pg.get_attribute('#main', 'aria-hidden') == 'true', f'{label}: opening a briefing moves focus into the reader')
            pg.click('#reader [data-back]'); pg.wait_for_timeout(400)
            check(pg.evaluate("document.activeElement && document.activeElement.classList.contains('open')") and pg.get_attribute('#main', 'aria-hidden') is None, f'{label}: closing the reader returns focus to the card')
        check(not errs, f'{label}: accessibility run has no JS errors ' + '; '.join(errs[:3]))
        c.close()
        # ---------- Week 1: loading and error states ----------
        html = open(os.path.join(WWW, 'index.html')).read()
        check('skel-wrap' in html and 'class="spin"' not in html, f'{label}: launch placeholder is a skeleton, not a spinner')
        c, pg, errs = new_page(b, w, h, no_bundle=True, offline=True); pg.wait_for_timeout(500)
        et = visible_text(pg)
        check('Could not load briefings' in et and pg.locator('#main [data-retry]').count() == 1 and 'No briefings found' not in et, f'{label}: load failure shows "Could not load briefings" with Retry')
        c.close()
        # ---------- Week 1: market odds badge (flag OFF by default, mock data only) ----------
        mk = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'markets.mock.json')))
        mk_js = "window.__VX_MARKETS = (function (m) { var o = {}; for (var k in m) { if (k[0] === '_') continue; var x = Object.assign({}, m[k]); x.updated = new Date(Date.now() - x.updatedMinutesAgo * 60000).toISOString(); o[k] = x; } return o; })(" + json.dumps(mk) + ");"
        gas = '6adbb54da4c20d730fe656b9'
        c, pg, errs = new_page(b, w, h, init=mk_js)
        check(pg.locator('.mkt').count() == 0, f'{label}: market odds badge is hidden when the flag is off (default)')
        pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', gas); pg.wait_for_timeout(350)
        check(pg.locator('#reader .mkt').count() == 0, f'{label}: no market badge in the reader when the flag is off')
        c.close()
        c, pg, errs = new_page(b, w, h, init="window.__VX_FLAGS = {marketOdds: true};" + mk_js, ctx={'timezone_id': 'America/Toronto'})
        card = f'#main .card[data-open="{gas}"]'
        check(pg.locator(card + ' .mkt').count() == 1 and '62% yes' in pg.inner_text(card + ' .mkt') and 'Polymarket' in pg.inner_text(card + ' .mkt'), f'{label}: flag on: geopolitical briefing shows probability and source')
        check(pg.locator('#main .card .mkt').count() == 2, f'{label}: badge hidden for stale (>24 h), sensitive and non-geopolitical markets ({pg.locator("#main .card .mkt").count()} shown)')
        check(pg.locator('#main .card .mkt button, #main .card .mkt [data-url]').count() == 0, f'{label}: card badge is display-only (no nested link)')
        pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', gas); pg.wait_for_timeout(350)
        rt = pg.inner_text('#reader .mkt')
        check('Market odds, not advice' in rt and 'as of' in rt, f'{label}: reader badge has the not-advice label and last-updated time')
        check(pg.locator('#reader .mkt-link').count() == 0, f'{label}: no link-out while marketLinkOut is off')
        mk_text = ' '.join(pg.evaluate("[...document.querySelectorAll('.mkt')].map(e => e.innerText)"))
        check(mk_text and not re.search(r'(?i)\bbet|wager|place (a )?trade|buy (yes|no)|deposit|sign up', mk_text), f'{label}: badges have no betting or trading wording')
        check(not errs, f'{label}: market badge run has no JS errors ' + '; '.join(errs[:3]))
        c.close()
        for tz, want in [('Europe/London', 1), ('America/Toronto', 0)]:
            c, pg, errs = new_page(b, w, h, init="window.__VX_FLAGS = {marketOdds: true, marketLinkOut: true};" + mk_js, ctx={'timezone_id': tz})
            pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', gas); pg.wait_for_timeout(350)
            n_link = pg.locator('#reader .mkt-link').count()
            check(n_link == want, f'{label}: market link-out {"shown" if want else "suppressed"} for time zone {tz}')
            if want:
                pg.evaluate('window.__opened = []'); pg.click('#reader .mkt-link'); pg.wait_for_timeout(80)
                check(pg.evaluate('window.__opened') == ['https://polymarket.com/'], f'{label}: link-out opens the public market page in the in-app browser')
            c.close()

        # ---------- Week 2: So what, deadlines, primary sources and data cards ----------
        today = datetime.date.today().isoformat()
        DLT = {'comment', 'consultation', 'funding', 'deadline'}
        nxt = lambda i: sorted(d['date'] for d in i.get('deadlines') or [] if d['type'] in DLT and d['date'] >= today)
        exp_dl = [i for i in FEED['items'] if nxt(i)]
        exp_ps = [i for i in FEED['items'] if i.get('primarySource')]
        exp_dc = [i for i in FEED['items'] if i.get('dataCard')]
        c, pg, errs = new_page(b, w, h)
        check(pg.locator('#main .card .sowhat').count() == N and pg.locator('#main .card .sowhat .sw-row').count() == 3 * N, f'{label}: every card shows a 3-line So what block')
        sw_text = pg.inner_text('#main .card .sowhat >> nth=0')
        check(all(k in sw_text for k in ['What changed', 'Who it affects', 'What to watch']), f'{label}: So what labels read What changed, Who it affects, What to watch')
        check(len(exp_ps) >= 1 and pg.locator('#main .card .ps-chip').count() == len(exp_ps), f'{label}: primary-source briefings carry a "Primary source" chip ({len(exp_ps)})')
        ps_txt = ' '.join(pg.evaluate("[...document.querySelectorAll('#main .card .ps-chip')].map(e => e.textContent)"))
        check('Federal Register' in ps_txt, f'{label}: Federal Register items are in the feed')
        check(pg.locator('#main .card .dl-chip').count() == len(exp_dl), f'{label}: Deadline chip on every briefing with an open deadline ({len(exp_dl)})')
        check(pg.locator('#main .card .dl-chip b').first.inner_text().strip().lower() == 'deadline' if exp_dl else True, f'{label}: chip reads "Deadline"')
        rows = pg.locator('#main .dlsec .dl-row')
        check(pg.locator('#main .dlsec h2').inner_text() == 'Upcoming deadlines' and 1 <= rows.count() <= 4, f'{label}: Upcoming deadlines section lists up to 4 items ({rows.count()})')
        dates = [min(nxt(i)) for i in exp_dl]; dates.sort()
        shown = pg.evaluate("[...document.querySelectorAll('#main .dlsec .dl-row')].map(e => e.dataset.open)")
        shown_dates = [min(nxt([i for i in FEED['items'] if i['id'] == x][0])) for x in shown]
        check(shown_dates == dates[:len(shown)], f'{label}: upcoming deadlines are the soonest, in date order ({shown_dates})')
        rows.first.click(); pg.wait_for_timeout(400)
        check(pg.evaluate("document.getElementById('reader').classList.contains('open')") and pg.locator('#reader .kdates .kd').count() >= 1, f'{label}: a deadline row opens its briefing with Key dates')
        if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        check(pg.locator('#main .card .dcard').count() == len(exp_dc) and len(exp_dc) > 0, f'{label}: data cards on relevant briefings ({len(exp_dc)})')
        dc_txt = pg.evaluate("[...document.querySelectorAll('#main .card .dcard .dc-src')].map(e => e.textContent)")
        check(all(t.startswith('Source: ') and ' as of ' in t for t in dc_txt), f'{label}: every data card cites its source and date')
        check(pg.locator('#main .card .dcard svg.dc-chart').count() == len(exp_dc), f'{label}: every data card has a chart')
        check(pg.evaluate("document.querySelectorAll('#main .card .dcard button, #main .card .dcard [data-url]').length") == 0, f'{label}: card data cards are display-only (no nested link)')
        dci = exp_dc[0]['id']
        pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', dci); pg.wait_for_timeout(400)
        check(pg.locator('#reader .dcard.full').count() == 1 and exp_dc[0]['dataCard']['license'] in pg.inner_text('#reader .dcard'), f'{label}: reader data card shows the licence')
        pg.evaluate('window.__opened = []'); pg.click('#reader .dc-link'); pg.wait_for_timeout(80)
        check(pg.evaluate('window.__opened') == [exp_dc[0]['dataCard']['url']], f'{label}: data card links to its source')
        if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        # ---------- Week 3: new primary sources, USGS cards, funding deadlines, backfilled links ----------
        for nm in ['EUR-Lex', 'NRCan', 'Grants.gov']:
            check(nm in ps_txt, f'{label}: {nm} items are in the feed')
        check(any('USGS Mineral Commodity Summaries 2026' in t for t in dc_txt), f'{label}: a USGS annual minerals card is shown with its source')
        exp_fund = sorted(min(nxt(i)) for i in FEED['items'] if any(d['type'] == 'funding' for d in i.get('deadlines') or []) and nxt(i))
        dl_txt = pg.evaluate("[...document.querySelectorAll('#main .dlsec .dl-row')].map(e => e.textContent).join(' | ')")
        check((not exp_fund or exp_fund[0] > dates[min(3, len(dates) - 1)]) or 'Applications due' in dl_txt, f'{label}: Grants.gov funding deadlines reach Upcoming deadlines')
        pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', '6ac8edbd6722b5b4db1fbb20'); pg.wait_for_timeout(400)
        check('US Energy Information Administration' in pg.inner_text('#reader'), f'{label}: back-catalogue briefing shows its backfilled source')
        if not wide: pg.click('#reader [data-back]'); pg.wait_for_timeout(330)
        check(pg.locator('#main .card[data-open="6ac8edbd6722b5b4db1fbb46"]').count() == 0, f'{label}: unsourced back-catalogue briefing is withdrawn')
        pg.click('[data-tab="brief"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .dlsec').count() == 1 and pg.locator('#main .tile').count() == 4, f'{label}: Daily Brief shows upcoming deadlines below the tiles')
        pg.click('[data-tab="feed"]'); pg.click('[data-topic="ai"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .dlsec').count() == 0, f'{label}: deadlines section only on the All view')
        check(pg.evaluate("document.querySelectorAll('#main button button').length") == 0, f'{label}: Week 2 blocks add no nested controls')
        check(pg.locator('.mkt').count() == 0, f'{label}: market odds badge still off')
        check(not errs, f'{label}: Week 2 run has no JS errors ' + '; '.join(errs[:3]))
        c.close()
        # ---------- Week 4: topic desks, freshness, desk data cards and the topic row ----------
        LBL = {'arctic': 'Arctic', 'ai': 'AI policy', 'minerals': 'Critical minerals', 'geo': 'Geoeconomics'}
        HERO = {'arctic': ['nsidc-ice'], 'minerals': ['wb-copper', 'wb-nickel', 'wb-aluminum'], 'ai': ['bis-rules'], 'geo': ['bis-rules']}
        CARDS = {x['id']: x for x in FEED.get('dataCards', [])}
        def fresh_exp(tid):
            now = datetime.datetime.now(datetime.timezone.utc)
            ts = [datetime.datetime.fromisoformat(i['published'].replace('Z', '+00:00')) for i in FEED['items'] if tid == 'all' or tid in (i.get('topics') or [])]
            ts = [t for t in ts if t <= now + datetime.timedelta(minutes=5)]
            n = sum(1 for t in ts if (now - t).total_seconds() < 7 * 86400)
            return (f'{n} new this week' if n else 'Nothing new this week')
        c, pg, errs = new_page(b, w, h, ctx={'timezone_id': 'America/Toronto'})
        chips = pg.evaluate("[...document.querySelectorAll('.chips .chip')].map(e => e.innerText.trim())")
        check(chips == ['For you', 'Arctic', 'AI policy', 'Critical minerals', 'Geoeconomics'], f'{label}: topic row reads For you, Arctic, AI policy, Critical minerals, Geoeconomics ({chips})')
        check(pg.locator('.chips .chip svg.chip-ic').count() == 5 and pg.evaluate("[...document.querySelectorAll('.chips .chip svg')].every(s => !s.getAttribute('style') && !s.getAttribute('fill') && !s.querySelector('[fill],[stroke],[style]'))"), f'{label}: every chip has a line icon that inherits the palette')
        check(pg.evaluate("getComputedStyle(document.querySelector('.chips .chip.active svg')).stroke") == pg.evaluate("getComputedStyle(document.querySelector('.chips .chip.active')).color"), f'{label}: chip icon uses the chip text color')
        if not wide:
            ov = pg.evaluate("(() => { const c = document.querySelector('.chips'); const last = c.lastElementChild.getBoundingClientRect(); return {sw: c.scrollWidth, cw: c.clientWidth, right: last.right, vw: innerWidth, more: c.parentNode.classList.contains('more-r'), mask: getComputedStyle(c).webkitMaskImage || getComputedStyle(c).maskImage}; })()")
            check(ov['sw'] > ov['cw'] and ov['right'] > ov['vw'] and ov['more'] and 'gradient' in (ov['mask'] or ''), f'{label}: chip row visibly overflows the screen edge with a fade ({ov["sw"]} > {ov["cw"]})')
            pg.evaluate("(() => { const c = document.querySelector('.chips'); c.scrollLeft = c.scrollWidth; c.dispatchEvent(new Event('scroll')); })()"); pg.wait_for_timeout(80)
            check(pg.evaluate("(() => { const w = document.querySelector('.chips-wrap'); return !w.classList.contains('more-r') && w.classList.contains('more-l'); })()"), f'{label}: fade moves to the left edge when the row is scrolled to the end')
            pg.evaluate("(() => { const c = document.querySelector('.chips'); c.scrollLeft = 0; c.dispatchEvent(new Event('scroll')); })()")
        fy = pg.inner_text('#main .section-h')
        check(fresh_exp('all') in fy and re.search(r'updated (just now|\d+[mhd] ago|[A-Z][a-z]{2} \d+)', fy) and not re.search(r'\d+ briefings?\b', fy), f'{label}: For you header shows freshness instead of a count ({fy.strip()})')
        check(pg.locator('#main .card.hero').count() == 1 and pg.locator('#main .deskhero').count() == 0, f'{label}: For you keeps its lead story and has no desk card')
        sig_ids = pg.evaluate("[...document.querySelectorAll('#main .sig-btn')].map(e => e.dataset.open)")
        hero_id = pg.get_attribute('#main .card.hero', 'data-open')
        check(hero_id not in sig_ids or pg.locator('#main .card.hero .cover-v').count() == 0, f'{label}: For you lead card does not repeat a number already in Your 3 signals')
        for tid in ['arctic', 'ai', 'minerals', 'geo']:
            pg.click(f'[data-topic="{tid}"]'); pg.wait_for_timeout(200)
            dh = pg.inner_text('#main .desk-h')
            check(pg.inner_text('#main .desk-h h2').strip() == LBL[tid] and FOCUS[tid] in pg.inner_text('#main .desk-focus'), f'{label}: {tid} desk shows its title and focus line')
            fr = pg.inner_text('#main .desk-h .fresh')
            check(fr.startswith(fresh_exp(tid)) and re.search(r'updated (just now|\d+[mhd] ago|[A-Z][a-z]{2} \d+)$', fr.strip()), f'{label}: {tid} desk freshness is computed from item dates ({fr.strip()})')
            check(not re.search(r'\d+ briefings\b', dh), f'{label}: {tid} desk header has no "N briefings" count')
            exp_n = sum(1 for i in FEED['items'] if tid in (i.get('topics') or []))
            check(pg.locator('#main .card').count() == exp_n and pg.locator('#main .card.hero').count() == 0, f'{label}: {tid} desk lists its {exp_n} briefings and no longer repeats a story number as a hero')
            hero = pg.locator('#main .deskhero')
            want = [CARDS[x] for x in HERO[tid] if x in CARDS]
            check(hero.count() == (1 if want else 0), f'{label}: {tid} desk leads with its live data card')
            if want:
                ht = hero.inner_text()
                check(all(x['value'] in ht for x in want), f'{label}: {tid} desk card shows the official values ({", ".join(x["value"] for x in want)})')
                src = pg.inner_text('#main .deskhero .dh-src')
                check(all(('Source: ' + x['source']) in src and ('as of ' + x['asOfLabel']) in src for x in want), f'{label}: {tid} desk card cites its source and as-of date')
                check(pg.locator('#main .deskhero svg.dc-chart').count() == len(want), f'{label}: {tid} desk card charts its series')
                pg.evaluate('window.__opened = []'); pg.click('#main .deskhero .dc-link'); pg.wait_for_timeout(80)
                check(pg.evaluate('window.__opened') == [want[0]['url']], f'{label}: {tid} desk card opens its official data source')
            vis = pg.evaluate("(() => { const c = document.querySelector('.chips'), a = c.querySelector('.chip.active'); const r = a.getBoundingClientRect(), cr = c.getBoundingClientRect(); return r.left >= cr.left - 1 && r.right <= cr.right + 1; })()")
            check(vis, f'{label}: the active {tid} chip is scrolled into view')
            check(pg.inner_text('.chips [aria-selected="true"]').strip() == LBL[tid], f'{label}: {tid} chip is selected')
            if wide: check(pg.evaluate("document.querySelector('#reader .ractions [data-rid]').dataset.rid") == pg.evaluate("document.querySelector('#main .card').dataset.open"), f'{label}: side reader shows the {tid} desk lead briefing')
            txt = visible_text(pg)
            check(not BAD.search(txt) and '\u2014' not in pg.inner_text('#main .desk-h') + (hero.inner_text() if want else ''), f'{label}: {tid} desk copy is clean, no em-dash')
        check(pg.evaluate("document.querySelectorAll('#main button button, #main .deskhero button button').length") == 0, f'{label}: desks add no nested controls')
        check(not errs, f'{label}: Week 4 desks have no JS errors ' + '; '.join(errs[:3]))
        c.close()
        if label != 'iPhone 6.9': continue
        # live update + cache: remote feed adds an item, then offline restart keeps it
        extra = dict(FEED['items'][0]); extra.update({'id': 'test-remote-1', 'published': '2026-10-28T12:00:00Z', 'title': 'Remote update test item', 'titleMarkup': 'Remote update test item'})
        c, pg, errs = new_page(b, w, h, remote={'version': 1, 'items': [extra]})
        pg.wait_for_timeout(800)
        check(pg.locator('#main .card').count() == N + 1, f'{label}: live feed update merges new briefings')
        st2 = c.storage_state(); c.close()
        c, pg, errs = new_page(b, w, h, state=st2, offline=True)
        check(pg.locator('#main .card[data-open="test-remote-1"]').count() == 1, f'{label} offline: downloaded briefings are cached for offline')
        c.close()
        # Week 4: desk data cards from a remote feed are validated; a desk without a real card has no hero
        ice = dict(FEED['dataCards'][0]); ice.update({'value': '9.99M km²', 'asOfLabel': 'Nov 1, 2026'})
        evil = {'id': 'evil', 'desks': ['ai'], 'title': '<img src=x onerror=alert(1)>', 'value': '<script>1</script>', 'source': 'Src', 'asOfLabel': 'Today', 'url': 'javascript:alert(1)', 'series': [1, 'x', 3]}
        nosrc = {'id': 'nosrc', 'desks': ['minerals'], 'title': 'No source', 'value': '1', 'asOfLabel': 'Today'}
        c, pg, errs = new_page(b, w, h, remote={'version': 1, 'items': [extra], 'dataCards': [ice, evil, nosrc]}); pg.wait_for_timeout(900)
        pg.click('[data-topic="arctic"]'); pg.wait_for_timeout(150)
        check('9.99M' in pg.inner_text('#main .deskhero') and 'Nov 1, 2026' in pg.inner_text('#main .deskhero .dh-src'), f'{label}: desk cards update from the live feed')
        pg.click('[data-topic="ai"]'); pg.wait_for_timeout(150)
        check(pg.evaluate("document.querySelectorAll('#main img[onerror], #main script').length") == 0 and pg.locator('#main .deskhero .dc-link').count() == 0, f'{label}: hostile desk card cannot inject markup or a non-https link')
        pg.click('[data-topic="minerals"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .deskhero').count() == 0 and pg.locator('#main .card').count() > 0, f'{label}: a desk with no valid card shows no hero (nothing invented)')
        pg.click('[data-topic="geo"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .deskhero').count() == 0, f'{label}: a desk with no card in the feed has no hero')
        check(not errs, f'{label}: remote desk cards have no JS errors ' + '; '.join(errs[:3]))
        st4 = c.storage_state(); c.close()
        c, pg, errs = new_page(b, w, h, state=st4, offline=True)
        pg.click('[data-topic="arctic"]'); pg.wait_for_timeout(150)
        check('9.99M' in pg.inner_text('#main .deskhero'), f'{label} offline: desk cards are cached for offline')
        c.close()
        old_feed = {'version': 1, 'items': FEED['items']}
        c, pg, errs = new_page(b, w, h, no_bundle=True, remote=old_feed); pg.wait_for_timeout(900)
        pg.click('[data-topic="arctic"]'); pg.wait_for_timeout(150)
        check(pg.locator('#main .deskhero').count() == 1 and 'NSIDC' in pg.inner_text('#main .deskhero'), f'{label}: a feed without dataCards falls back to the cards on its briefings')
        check(not errs, f'{label}: fallback desk cards have no JS errors ' + '; '.join(errs[:3]))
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

        # Week 2 hardening: hostile So what, deadlines and data card in a remote item
        hw = dict(FEED['items'][0]); hw.update({'id': 'test-hostile-w2', 'published': '2027-02-01T08:00:00Z', 'title': 'Week 2 hardening item', 'titleMarkup': 'Week 2 hardening item',
            'soWhat': {'changed': '<img src=x onerror=alert(1)>Changed', 'who': 'Who', 'watch': 'Watch'}, 'primarySource': {'name': '<b>Gazette</b>'},
            'deadlines': [{'type': 'comment', 'label': 'Comments close', 'date': 'next week'}, {'type': 'comment', 'label': 'Past', 'date': '2020-01-01'},
                          {'type': 'funding', 'label': '<i>Applications due</i>', 'date': '2099-01-02'}],
            'dataCard': {'title': 'Evil', 'value': '<script>1</script>', 'source': 'Src', 'asOfLabel': 'Today', 'series': [1, 'x', None, 3], 'url': 'javascript:alert(1)'}})
        hw2 = dict(hw); hw2.update({'id': 'test-hostile-w2b', 'published': '2027-01-31T08:00:00Z', 'title': 'Week 2 hardening item two', 'titleMarkup': 'Week 2 hardening item two', 'soWhat': 'nope', 'deadlines': 'nope', 'dataCard': ['nope'], 'primarySource': 7})
        c, pg, errs = new_page(b, w, h, remote={'version': 1, 'items': [hw, hw2]}); pg.wait_for_timeout(900)
        card = '#main .card[data-open="test-hostile-w2"]'
        check(pg.locator(card).count() == 1 and pg.evaluate("document.querySelectorAll('#main img[onerror], #main script, #main .card i, #main .ps-chip b').length") == 0, f'{label}: hostile Week 2 fields cannot inject markup')
        check(pg.locator(card + ' .dl-chip').count() == 1 and '2099' in pg.inner_text(card + ' .dl-chip'), f'{label}: invalid and past deadlines are ignored; the valid one shows')
        check(pg.locator(card + ' .dcard').count() == 1 and pg.locator(card + ' .dc-chart').count() == 1, f'{label}: non-numeric series values are dropped')
        c2 = '#main .card[data-open="test-hostile-w2b"]'
        check(pg.locator(c2).count() == 1 and pg.locator(c2 + ' .sowhat, ' + c2 + ' .dl-chip, ' + c2 + ' .dcard, ' + c2 + ' .ps-chip').count() == 0, f'{label}: malformed Week 2 fields are skipped')
        pg.evaluate('id => document.querySelector(`[data-open="${id}"]`).click()', 'test-hostile-w2'); pg.wait_for_timeout(350)
        check(pg.locator('#reader .dc-link').count() == 0 and pg.locator('#reader .kd').count() == 2, f'{label}: non-https data source is not a link; invalid dates are not listed')
        check(not errs, f'{label}: Week 2 hardening has no JS errors ' + '; '.join(errs[:3]))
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
