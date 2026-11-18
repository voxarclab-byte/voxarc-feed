#!/usr/bin/env python3
"""1.3.7 UI: Ask input works, suggestion gutters, Coming soon followable, Share auth gate."""
import os, sys, json, mimetypes
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, 'www')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
G = 'https://voxarclab-byte.github.io/voxarc-feed-web'
DEMO_CFG = "window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false,deleteUrl:'%s/delete-account.html',guidelinesUrl:'%s/community-guidelines.html'};" % (G, G)
OUT = os.environ.get('V137_SHOT_DIR', '/workspace/voxarc/app_v137_aab')
fails, notes = [], []

def check(cond, msg):
    (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)

def serve(route):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if path == 'js/social-config.js':
            return route.fulfill(status=200, body=DEMO_CFG, content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp):
            return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    return route.abort('failed')

def main():
    os.makedirs(OUT, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        c = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        c.route('**/*', serve)
        pg = c.new_page()
        pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1})); localStorage.setItem('vx.tipSignals','1'); window.__shared=null; navigator.share=function(d){window.__shared=d;return Promise.resolve()};")
        pg.goto(ORIGIN + 'index.html'); pg.wait_for_timeout(1400)

        # ---- Ask tab ----
        pg.click('#tabbar [data-tab="ask"]'); pg.wait_for_timeout(400)
        ask = pg.locator('#askQ')
        check(ask.count() == 1, 'Ask input #askQ present')
        box = ask.bounding_box()
        check(box and box['width'] > 100, 'Ask input has width')
        # suggestion gutter before submit
        chip_x = pg.evaluate("() => { const c=document.querySelector('.ask-sugg .chip,.sugg .chip'); return c?Math.round(c.getBoundingClientRect().left): -1; }")
        check(chip_x >= 16, f'Ask suggestion chip gutter (left={chip_x})')
        ask.click(); ask.fill('lithium'); pg.wait_for_timeout(200)
        check(pg.evaluate("document.querySelector('#askQ').value") == 'lithium', 'Ask accepts typed text without being cleared')
        check(pg.locator('[data-asksend]').count() == 1, 'Ask send button present')
        pg.click('[data-asksend]'); pg.wait_for_timeout(600)
        check(pg.evaluate("window.__vx && window.__vx.S.query") == 'lithium', 'Ask send submits query')
        body = pg.inner_text('#main')
        check('Results' in body or 'Not in provided sources' in body or 'lithium' in body.lower(), 'Ask shows answer or results empty-state')
        pg.screenshot(path=os.path.join(OUT, 'ask_390.png'), full_page=False)
        # chip path: clear then use suggestion
        if pg.locator('[data-clear]').count():
            pg.click('[data-clear]'); pg.wait_for_timeout(400)
        else:
            pg.evaluate("window.__vx.S.query=''; window.__vx.render();"); pg.wait_for_timeout(300)
        pg.click('.ask-sugg .chip, .sugg .chip'); pg.wait_for_timeout(500)
        check(bool(pg.evaluate("!!(window.__vx && window.__vx.S.query)")), 'Chip submits Ask query')

        # ---- Share Signal auth gate ----
        pg.click('#tabbar [data-tab="feed"]'); pg.wait_for_timeout(500)
        # ensure signed out
        pg.evaluate("localStorage.removeItem('vx.demo')")
        pg.reload(); pg.wait_for_timeout(1200)
        pg.evaluate("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));")
        # open a signal / find share
        if pg.locator('[data-sharesignal]').count() == 0:
            # open first card then look in detail
            if pg.locator('[data-open]').count():
                pg.locator('[data-open]').first.click(); pg.wait_for_timeout(600)
        if pg.locator('[data-sharesignal]').count():
            pg.locator('[data-sharesignal]').first.click(); pg.wait_for_timeout(500)
            sheet = pg.inner_text('#sheet')
            check('Sign in' in sheet or 'Create account' in sheet or 'free account' in sheet, 'Share Signal opens auth sheet when signed out')
            check('Team Desk' not in sheet, 'Share sheet itself not shown while signed out')
            pg.screenshot(path=os.path.join(OUT, 'share_auth_390.png'), full_page=False)
            # sign in via demo and ensure share resumes
            if pg.locator('[data-sx="emailin"]').count():
                pg.fill('#sxEmail', 'ram@voxarc.io')
                pg.fill('#sxPw', 'password1')
                pg.click('[data-sx="emailin"]'); pg.wait_for_timeout(800)
                sheet2 = pg.inner_text('#sheet') if pg.locator('#sheet:not([hidden])').count() else ''
                check('Share Signal' in sheet2 and 'Team Desk' in sheet2, 'After sign-in, pending Share Signal resumes')
        else:
            check(False, 'No Share Signal button found to test auth gate')
        pg.evaluate("window.__vx && window.__vx.closeSheet && window.__vx.closeSheet()")

        # ---- Coming soon followable on Manage topics ----
        pg.click('#topbar [data-tab="settings"]'); pg.wait_for_timeout(400)
        if pg.locator('[data-settopics]').count():
            pg.click('[data-settopics]'); pg.wait_for_timeout(500)
        coming_switch = pg.locator('[data-follow="energy-power"], [data-follow="semiconductors"], [data-follow="trade-sanctions"]')
        check(coming_switch.count() >= 1, 'Coming soon topics have follow switches')
        # follow a coming topic if not followed
        el = coming_switch.first
        was = el.get_attribute('aria-checked')
        el.click(); pg.wait_for_timeout(400)
        check(el.get_attribute('aria-checked') != was or el.get_attribute('aria-checked') == 'true', 'Coming soon topic toggles follow')

        # Desk empty state for coming topic
        pg.click('#tabbar [data-tab="feed"]'); pg.wait_for_timeout(400)
        # pick a coming chip if present
        followed = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
        coming_ids = ['energy-power','semiconductors','trade-sanctions','ai-investment-infrastructure','strategic-supply-chains','defense-technology','economic-security','cyber-digital-sovereignty','space-satellites']
        target = next((x for x in followed if x in coming_ids), None)
        if target:
            pg.click(f'[data-topic="{target}"]'); pg.wait_for_timeout(500)
            body = pg.inner_text('#main')
            check('coming soon' in body.lower(), 'Coming soon desk shows empty/coming state')
            pg.screenshot(path=os.path.join(OUT, 'coming_desk_390.png'), full_page=False)

        # ---- Onboarding topic picker screenshot with coming selected ----
        pg.evaluate("localStorage.removeItem('vx.onboarded'); localStorage.removeItem('vx.follow');")
        pg.reload(); pg.wait_for_timeout(1500)
        # skip intro if present
        if pg.locator('[data-obnext]').count():
            pg.click('[data-obnext]'); pg.wait_for_timeout(500)
        # select a coming topic
        if pg.locator('[data-ob="topics"][data-v="energy-power"]').count():
            pg.click('[data-ob="topics"][data-v="energy-power"]'); pg.wait_for_timeout(300)
            on = pg.locator('[data-ob="topics"][data-v="energy-power"]').get_attribute('aria-pressed')
            check(on == 'true', 'Onboarding Coming soon topic is selectable')
            pg.screenshot(path=os.path.join(OUT, 'onboard_topics_390.png'), full_page=False)
            # banner exactly one
            banners = pg.evaluate("""() => {
              const html = document.querySelectorAll('#feedBanner');
              return { html: html.length, text: [...html].map(e => e.textContent.trim()) };
            }""")
            check(banners['html'] == 1, f'Exactly one HTML banner during onboarding ({banners})')

        b.close()

    print('\n'.join(notes + fails))
    print(f'RESULT {len(fails)} failed, {len(notes)} passed')
    return 1 if fails else 0

if __name__ == '__main__':
    sys.exit(main())
