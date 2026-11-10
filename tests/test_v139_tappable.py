#!/usr/bin/env python3
"""1.3.9: every control Ram reported (Settings Visibility, refresh, Methodology, Manage topics subtopics, onboarding Public) responds to a real tap at 390px."""
import os, sys, mimetypes
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.environ.get('WWW', os.path.join(ROOT, 'www'))
BASE = os.environ.get('BASE')  # e.g. live URL; if set, load from network instead of local www
OUT = os.environ.get('OUT', '/workspace/voxarc/app_v139_aab'); TAG = os.environ.get('TAG', 'after')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
G = 'https://voxarclab-byte.github.io/voxarc-feed-web'
DEMO_CFG = "window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false,deleteUrl:'%s/delete-account.html',guidelinesUrl:'%s/community-guidelines.html'};" % (G, G)
fails, notes = [], []
def check(c, m): (notes if c else fails).append(('PASS ' if c else 'FAIL ') + m); print(('PASS ' if c else 'FAIL ') + m, flush=True)
def serve(route):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if path == 'js/social-config.js': return route.fulfill(status=200, body=DEMO_CFG, content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp): return route.fulfill(status=200, body=open(fp,'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    if 'feed.json' in url: return route.fulfill(status=200, body=open(os.path.join(WWW,'data/feed.json'),'rb').read(), content_type='application/json')
    return route.abort('failed')
def shot(pg, name): pg.screenshot(path=os.path.join(OUT, f'{TAG}_{name}_390.png'))
def sheet_open(pg): return pg.evaluate("!document.querySelector('#sheet').hidden")
def sheet_text(pg): return pg.inner_text('#sheet .sheet-card')
def to_settings(pg):
    pg.evaluate("window.__vx.S.tab='settings'; window.__vx.S.setView=null; window.__vx.render()"); pg.wait_for_timeout(300)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c = b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True, device_scale_factor=2)
    if not BASE: c.route('**/*', serve)
    start = (BASE or ORIGIN) + 'index.html'
    pg = c.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1})); localStorage.setItem('vx.tipSignals','1');")
    pg.goto(start); pg.wait_for_timeout(2000)
    # seed one private note + one feedback mark so sheets show real counts
    pg.evaluate("""() => { const S=window.__vx.S, id=S.items[0].id; S.privateNotes={}; S.privateNotes[id]={body:'Test note',updatedAt:new Date().toISOString()}; S.signalFeedback={}; S.signalFeedback[S.items[1].id]={v:'helpful',at:Date.now(),private:true}; }""")
    to_settings(pg)
    pg.locator('[data-vis="stealth"]').scroll_into_view_if_needed(); pg.wait_for_timeout(200); shot(pg, 'settings_visibility')
    for kind, must in [('stealth', 'Keep Stealth on'), ('comment', 'Open Private Notes'), ('cite', 'Open Private Desk'), ('tracked', 'Coming later'), ('feedback', '1 Helpful')]:
        pg.locator(f'[data-vis="{kind}"]').tap(); pg.wait_for_timeout(350)
        ok = sheet_open(pg) and must in sheet_text(pg)
        check(ok, f'Visibility row "{kind}" tap opens sheet containing "{must}"')
        shot(pg, f'sheet_{kind}')
        pg.locator('#sheet [data-closesheet]').first.tap(); pg.wait_for_timeout(250)
        check(not sheet_open(pg), f'sheet "{kind}" closes')
    # Open Private Notes from comment sheet
    pg.locator('[data-vis="comment"]').tap(); pg.wait_for_timeout(300); pg.locator('#sheet [data-visnotes]').tap(); pg.wait_for_timeout(400)
    check(pg.evaluate("window.__vx.S.tab")=='saved' and 'Private Notes' in pg.inner_text('#main') and 'Test note' in pg.inner_text('#main'), 'Open Private Notes lands on Watchlist > Private Notes with the note')
    shot(pg, 'private_notes')
    # Clear feedback marks really clears
    to_settings(pg); pg.locator('[data-vis="feedback"]').tap(); pg.wait_for_timeout(300); pg.locator('#sheet [data-visclear="feedback"]').tap(); pg.wait_for_timeout(300)
    check(pg.evaluate("Object.keys(window.__vx.S.signalFeedback).length")==0, 'Clear my marks empties Helpful/Not Relevant store')
    # Check for new briefings
    to_settings(pg); r = pg.locator('[data-refresh]'); r.scroll_into_view_if_needed(); r.tap(); pg.wait_for_timeout(120)
    busy = pg.evaluate("!!window.__vx.S.refreshing"); txt_busy = pg.inner_text('[data-refresh]')
    check(busy or 'Checking' in txt_busy, 'Check for new briefings shows a checking state on tap')
    pg.wait_for_timeout(1500)
    t2 = pg.inner_text('[data-refresh]')
    check(('Checked at' in t2) or ('Could not reach' in t2), f'Check for new briefings reports result ({t2.splitlines()[-1] if t2 else ""})')
    pg.locator('[data-refresh]').scroll_into_view_if_needed(); shot(pg, 'refresh_result')
    # Methodology
    m = pg.locator('[data-trust="methodology"]'); m.scroll_into_view_if_needed(); m.tap(); pg.wait_for_timeout(400)
    body = pg.inner_text('#main')
    check(pg.evaluate("window.__vx.S.setView")=='methodology' and 'Sources first' in body and pg.evaluate("document.querySelector('#main').scrollTop")==0, 'Methodology opens a full page at top')
    shot(pg, 'methodology')
    pg.locator('[data-backset]').tap(); pg.wait_for_timeout(300)
    check(pg.evaluate("window.__vx.S.setView") in (None, ''), 'Methodology back returns to Settings')
    # Manage topics subtopics
    pg.evaluate("window.__vx.S.tab='settings'; window.__vx.S.setView='topics'; window.__vx.render()"); pg.wait_for_timeout(300)
    n = pg.locator('[data-subgo]').count(); check(n >= 40, f'Manage topics has {n} tappable subtopic rows')
    pg.locator('[data-subgo="ai-governance-regulation"]').scroll_into_view_if_needed(); shot(pg, 'manage_topics')
    for sid, gid in [('arctic-security-defense','arctic-security'), ('arctic-security-access','arctic-security'), ('ai-governance-regulation','ai-governance'), ('ai-governance-data-rights','ai-governance')]:
        pg.evaluate("window.__vx.S.tab='settings'; window.__vx.S.setView='topics'; window.__vx.render()"); pg.wait_for_timeout(250)
        row = pg.locator(f'[data-subgo="{sid}"]'); row.scroll_into_view_if_needed(); row.tap(); pg.wait_for_timeout(450)
        st = pg.evaluate("[window.__vx.S.tab, window.__vx.S.topic, window.__vx.S.subtopic]")
        main = pg.inner_text('#main'); cards = pg.locator('#main [data-open]').count()
        nonempty = cards > 0 or 'coming soon' in main.lower()
        check(st == ['feed', gid, sid] and nonempty, f'subtopic {sid} opens filtered desk ({cards} cards, state {st})')
        shot(pg, f'subtopic_{sid}')
    # Coming soon group's subtopic
    pg.evaluate("window.__vx.S.tab='settings'; window.__vx.S.setView='topics'; window.__vx.render()"); pg.wait_for_timeout(250)
    row = pg.locator('[data-subgo="energy-power-nuclear"]'); row.scroll_into_view_if_needed(); row.tap(); pg.wait_for_timeout(400)
    check('coming soon' in pg.inner_text('#main').lower(), 'Coming-soon subtopic shows Coverage coming soon (not empty)')
    shot(pg, 'subtopic_coming')
    # banner + cards rules preserved
    pg.evaluate("window.__vx.S.tab='feed'; window.__vx.S.topic='all'; window.__vx.S.subtopic=''; window.__vx.render()"); pg.wait_for_timeout(300)
    check(pg.locator('#feedBanner').count()==1 and pg.locator('#feedBanner').is_visible(), 'One orange Voxarc Feed banner visible')
    # Onboarding Public
    pg2 = pg; to_settings(pg2)
    ep = pg2.locator('[data-editprofile]'); ep.scroll_into_view_if_needed(); ep.tap(); pg2.wait_for_timeout(500)
    for _ in range(6):
        if pg2.locator('#onboard [data-v="PUBLIC"]').count(): break
        nxt = pg2.locator('#onboard [data-obnext]')
        if nxt.count(): nxt.first.tap(); pg2.wait_for_timeout(500)
        else: break
    pub = pg2.locator('#onboard [data-v="PUBLIC"]')
    check(pub.count()==1 and pub.is_enabled(), 'Onboarding Public option is present and enabled (tappable)')
    if pub.count():
        pub.tap(); pg2.wait_for_timeout(300)
        note = pg2.inner_text('#obVisNote') if pg2.locator('#obVisNote').is_visible() else ''
        check('later update' in note, 'Tapping Public shows inline note')
        check(pg2.evaluate("document.querySelector('#onboard [data-v=\"STEALTH\"]').getAttribute('aria-pressed')")=='true', 'Stealth stays selected')
        pg2.screenshot(path=os.path.join(OUT, f'{TAG}_onboard_public_390.png'))
    check(not errs, f'no page errors {errs[:2]}')
    b.close()
print('RESULT %d failed / %d' % (len(fails), len(fails)+len(notes)))
sys.exit(1 if fails else 0)
