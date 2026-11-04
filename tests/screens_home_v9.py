"""SIGNAL BRIEF home. Usage: screens_home_v9.py OUT PREFIX [WWW_DIR]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT, PRE = sys.argv[1], sys.argv[2]
import e2e_harness as H
if len(sys.argv) > 3: H.WWW = sys.argv[3]
from playwright.sync_api import sync_playwright
os.makedirs(OUT, exist_ok=True)
def shot(pg, n): pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(OUT, PRE + '_' + n)); print(n)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3}, init="localStorage.setItem('vx.tipSignals','1');")
    pg.wait_for_timeout(1500)
    print(pg.evaluate("[].map.call(document.querySelectorAll('.btier'),function(s){return s.querySelector('h2').textContent+': '+s.querySelectorAll('.bcard').length}).join(', ')"))
    shot(pg, '01_critical_shifts.png')
    pg.evaluate("document.getElementById('bt-intel').scrollIntoView({block:'start'}); document.getElementById('main').scrollTop-=8"); shot(pg, '02_intel_brief.png')
    pg.evaluate("document.getElementById('bt-radar').scrollIntoView({block:'start'}); document.getElementById('main').scrollTop-=8"); shot(pg, '03_on_the_radar.png')
    pg.locator('#main .bcard.crit').first.screenshot(path=os.path.join(OUT, PRE + '_04_card_closeup.png'))
    pg.evaluate("document.querySelector('#main .bcard.crit .bunlock').click()"); pg.wait_for_timeout(900)
    pg.evaluate("document.querySelector('.audit').scrollIntoView({block:'center'})"); shot(pg, '05_detail_audit_trail.png')
    print('errors:', errs); c.close(); b.close()
