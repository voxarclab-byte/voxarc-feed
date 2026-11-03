"""v3: labeled badges, related industries, (i) sheet, first-run tip, Repost in Voxarc + My Reposts. Headless Chromium (393x852 @3x)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_redesign_signals_v3'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(400); p = os.path.join(OUT, n); pg.screenshot(path=p); print(p)
def el(pg, sel, n): pg.locator(sel).first.screenshot(path=os.path.join(OUT, n)); print(os.path.join(OUT, n))
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '01_home_first_run_tip.png')
    el(pg, '#main .hc', '02_home_card_closeup.png')
    pg.locator('#main .hc [data-sinfo]').first.click(); pg.wait_for_timeout(500); shot(pg, '03_explainer_sheet.png')
    pg.click('[data-closesheet]'); pg.click('[data-tipdone]'); pg.wait_for_timeout(200)
    pg.click('#tabbar [data-tab="signals"]'); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '04_signals_tab_labels.png')
    el(pg, '#main .sgc', '05_signal_card_closeup.png')
    pg.locator('#main .sgc [data-repost]').first.click(); pg.wait_for_timeout(400)
    pg.fill('#repc', 'Gallium is the clock to watch for chip supply this winter.'); shot(pg, '06_repost_sheet.png')
    pg.click('[data-repin]'); pg.wait_for_timeout(300)
    el(pg, '#main .sgc', '07_card_reposted_icon_orange.png')
    pg.click('#tabbar [data-tab="saved"]'); pg.wait_for_timeout(200); pg.click('[data-savedview="reposts"]'); pg.wait_for_timeout(300)
    pg.evaluate("document.getElementById('main').scrollTop = 0"); shot(pg, '08_watchlist_my_reposts.png')
    pg.locator('#main .sgc .open').first.click(); pg.wait_for_timeout(700)
    pg.evaluate("var r=document.getElementById('rscroll'); r.scrollTop = r.querySelector('.sd').offsetTop - 60"); shot(pg, '09_detail_related_industries.png')
    print('errors:', errs); c.close(); b.close()
