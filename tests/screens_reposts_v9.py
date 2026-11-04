"""Reposts on public profiles + Following feed. Usage: screens_reposts_v9.py OUT PREFIX [WWW_DIR]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT, PRE = sys.argv[1], sys.argv[2]
import e2e_harness as H
if len(sys.argv) > 3: H.WWW = sys.argv[3]
from playwright.sync_api import sync_playwright
os.makedirs(OUT, exist_ok=True)
def go(pg, a, i=''): pg.evaluate("(function(){var b=document.createElement('button');b.dataset.sx='%s';b.dataset.id='%s';document.body.appendChild(b);b.click();b.remove()})()" % (a, i)); pg.wait_for_timeout(600)
def shot(pg, n): pg.evaluate("document.getElementById('toast').classList.remove('show')"); pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(OUT, PRE + '_' + n)); print(n)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3}, init="localStorage.setItem('vx.tipSignals','1');")
    pg.wait_for_timeout(1200)
    go(pg, 'google'); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelectorAll('#main [data-repost]')[1].click()"); pg.wait_for_timeout(300)
    pg.fill('#repc', 'Sharing with my team: the comment deadline matters here.'); pg.click('[data-repin]'); pg.wait_for_timeout(500)
    go(pg, 'profile', 'me'); shot(pg, '01_my_profile_reposts.png')
    go(pg, 'profile', 'u1'); shot(pg, '02_public_profile_reposts.png')
    pg.locator('#sheet [data-sx=follow]').click(); pg.wait_for_timeout(600)
    go(pg, 'ffeed'); shot(pg, '03_following_feed.png')
    print('errors:', errs); c.close(); b.close()
