"""1.1.0 signal redesign screenshots: headless Chromium web preview of www/ (393x852 @3x, real bundled feed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_redesign_signals'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(400); p = os.path.join(OUT, n); pg.screenshot(path=p); print(p)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    pg.wait_for_timeout(1500)
    pg.evaluate("var m=document.getElementById('main'), t=m.querySelector('.trend'); m.scrollTop = t ? t.offsetTop - 70 : 0"); shot(pg, '01_home_trend_controls.png')
    pg.evaluate("var m=document.getElementById('main'); m.scrollTop = m.querySelector('.sgc').offsetTop - 70"); shot(pg, '02_home_signal_cards.png')
    pg.click('[data-sf="sigSort"][data-sv="top"]'); pg.click('[data-sf="fImp"][data-sv="High"]'); pg.click('[data-sf="fHz"][data-sv="Near term"]'); pg.wait_for_timeout(300)
    pg.evaluate("var m=document.getElementById('main'); m.scrollTop = m.querySelector('.sg-ctl').offsetTop - 70"); shot(pg, '03_filters_top_high_near.png')
    pg.locator('#main .sgc .open').first.click(); pg.wait_for_timeout(700)
    pg.evaluate("var r=document.getElementById('rscroll'); r.scrollTop = r.querySelector('.sd').offsetTop - 60"); shot(pg, '04_signal_detail.png')
    pg.evaluate("var r=document.getElementById('rscroll'); r.scrollTop = r.querySelector('.sd-watch').offsetTop - 200"); shot(pg, '05_signal_detail_related_watch.png')
    pg.locator('#reader .sd-rb').first.click(); pg.wait_for_timeout(700)
    pg.evaluate("var r=document.getElementById('rscroll'); r.scrollTop = r.querySelector('.sd').offsetTop - 60"); shot(pg, '06_related_signal_opened.png')
    print('errors:', errs); c.close(); b.close()
