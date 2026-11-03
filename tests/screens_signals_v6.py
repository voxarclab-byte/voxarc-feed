"""v5: signal-extraction copy. Headless Chromium web preview (393x852 @3x)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_redesign_signals_v6'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(500); p = os.path.join(OUT, n); pg.screenshot(path=p); print(p)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    pg.wait_for_timeout(1500)
    print(pg.evaluate("document.getElementById('main').innerText.slice(0,300)"))
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '01_home_data_cards.png')
    pg.locator('#main .hdata').screenshot(path=os.path.join(OUT, '02_data_cards_closeup.png')); print('ok')
    print('errors:', errs); c.close(); b.close()
