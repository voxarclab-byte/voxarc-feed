"""Phone screenshots of the 1.5.0 light premium UI. Does not publish."""
import os
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, 'www')
OUT = os.environ.get('V150_SHOT_DIR', '/opt/cursor/artifacts')
CHROME = os.environ.get('CHROME', '/usr/bin/google-chrome')
ORIGIN = 'https://app.local/'

def serve(route):
    url = route.request.url
    if not url.startswith(ORIGIN):
        return route.abort('failed')
    path = url[len(ORIGIN):].split('?')[0] or 'index.html'
    fp = os.path.join(WWW, path)
    if os.path.isfile(fp):
        return route.fulfill(status=200, body=open(fp, 'rb').read())
    return route.fulfill(status=404, body=b'')

def main():
    os.makedirs(OUT, exist_ok=True)
    errs = []
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox', '--disable-dev-shm-usage'])
        ctx = dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        # Welcome, held so the approved opening screen can be captured.
        c = b.new_context(**ctx)
        c.route('**/*', serve)
        pg = c.new_page()
        pg.add_init_script("window.__VX_HOLD_WELCOME=true;localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');")
        pg.on('pageerror', lambda e: errs.append('welcome ' + str(e)))
        pg.goto(ORIGIN + 'index.html')
        pg.wait_for_timeout(600)
        pg.screenshot(path=os.path.join(OUT, '01_welcome.png'))
        c.close()

        c = b.new_context(**ctx)
        c.route('**/*', serve)
        pg = c.new_page()
        pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');")
        pg.on('pageerror', lambda e: errs.append(str(e)))
        pg.goto(ORIGIN + 'index.html')
        pg.wait_for_function("() => document.getElementById('welcome').hidden", timeout=8000)
        pg.wait_for_selector('#main .bcard', timeout=8000)
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.screenshot(path=os.path.join(OUT, '02_home.png'))
        pg.evaluate("document.querySelector('.topic-grid') && document.querySelector('.topic-grid').scrollIntoView()")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(OUT, '02b_home_topics.png'))

        pg.click('#tabbar [data-tab="signals"]')
        pg.wait_for_selector('#sigQ', timeout=8000)
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(OUT, '03_signals.png'))

        pg.locator('#main .bcard .open').first.click()
        pg.wait_for_selector('#reader.open', timeout=8000)
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(OUT, '04_signal_detail.png'))
        pg.evaluate("var s=document.getElementById('rscroll'); if(s) s.scrollTop=520")
        pg.wait_for_timeout(200)
        pg.screenshot(path=os.path.join(OUT, '04b_signal_detail_sections.png'))
        pg.click('#reader [data-back]')
        pg.wait_for_timeout(400)

        pg.click('#tabbar [data-tab="brief"]')
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(OUT, '05_dashboard.png'))

        pg.click('#tabbar [data-tab="signals"]')
        pg.wait_for_timeout(300)
        pg.locator('#main [data-watch]').first.click()
        pg.wait_for_timeout(300)
        pg.click('#tabbar [data-tab="saved"]')
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.wait_for_timeout(300)
        pg.screenshot(path=os.path.join(OUT, '06_watchlist.png'))

        pg.click('#tabbar [data-tab="ask"]')
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.wait_for_timeout(200)
        pg.fill('#askQ', 'export controls')
        pg.click('[data-asksend]')
        pg.wait_for_timeout(500)
        pg.evaluate("document.getElementById('main').scrollTop=0")
        pg.screenshot(path=os.path.join(OUT, '07_ask.png'))

        # Coming soon desk is a note, not an empty dead end.
        pg.evaluate("window.__vx.S.query=''; window.__vx.S.searchOpen=false; window.__vx.S.tab='feed'; window.__vx.S.topic='all'; window.__vx.render();")
        pg.wait_for_timeout(400)
        pg.locator('.tcard[data-topic="space-satellites"]').click()
        pg.wait_for_timeout(400)
        pg.screenshot(path=os.path.join(OUT, '08_coming_soon.png'))
        c.close()
        b.close()
    print('errors', len(errs))
    for e in errs[:8]:
        print(e)
    if errs:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
