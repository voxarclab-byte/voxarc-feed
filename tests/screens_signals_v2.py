"""v2 home per Ram's mockup: headless Chromium web preview of www/ (393x852 @3x, real bundled feed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_redesign_signals_v2'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(400); p = os.path.join(OUT, n); pg.screenshot(path=p); print(p)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    pg.wait_for_timeout(1500)
    pg.locator('#main .hc [data-react="like"]').first.click(); pg.locator('#main .hc [data-bm]').first.click()
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '01_home.png')
    pg.click('#tabbar [data-tab="signals"]'); pg.wait_for_timeout(300)
    pg.click('[data-sf="sigSort"][data-sv="top"]'); pg.click('[data-sf="fImp"][data-sv="High"]'); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '02_signals_tab_top_high.png')
    pg.evaluate("var m=document.getElementById('main'); m.scrollTop = m.querySelector('.sgc').offsetTop - 70"); shot(pg, '03_signals_tab_cards.png')
    pg.locator('#main .sgc .open').first.click(); pg.wait_for_timeout(700)
    pg.evaluate("var r=document.getElementById('rscroll'); r.scrollTop = r.querySelector('.ractions').offsetTop - 80"); shot(pg, '04_signal_detail.png')
    pg.locator('#reader [data-repost]').first.click(); pg.wait_for_timeout(500); shot(pg, '05_repost_sheet.png')
    print('errors:', errs); c.close(); b.close()
