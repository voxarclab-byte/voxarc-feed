"""Android redesign batch 1 screenshots: headless Chromium web preview of www/ (393x852 @3x, real bundled feed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_redesign_b1'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    pg.wait_for_timeout(1500)
    OUT2 = OUT
    for n, (tab, name) in enumerate([('feed', 'home'), ('signals', 'signals'), ('brief', 'dashboard'), ('saved', 'watchlist'), ('ask', 'ask')]):
        pg.click(f'#tabbar [data-tab="{tab}"]'); pg.wait_for_timeout(300)
        if tab == 'feed': pg.click('#tabbar [data-tab="feed"]')
        if tab == 'saved' and pg.locator('#main .card').count() == 0:
            pg.click('#tabbar [data-tab="feed"]'); pg.wait_for_timeout(200)
            pg.locator('#main [data-bm]').first.click(); pg.locator('#main [data-bm]').nth(2).click()
            pg.click('#tabbar [data-tab="saved"]')
        if tab == 'ask': pg.fill('#q', os.environ.get('ASKQ', 'rare earths')); pg.wait_for_timeout(600)
        pg.evaluate("document.getElementById('main').scrollTop = 0; document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(400)
        path = os.path.join(OUT, f'0{n+1}_{name}.png'); pg.screenshot(path=path); print(path)
    print('errors:', errs)
    c.close(); b.close()
