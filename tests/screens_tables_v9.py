"""Full analysis tables screenshots. Usage: screens_tables_v9.py OUT PREFIX [WWW_DIR]"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT, PRE = sys.argv[1], sys.argv[2]
import e2e_harness as H
if len(sys.argv) > 3: H.WWW = sys.argv[3]
from playwright.sync_api import sync_playwright
os.makedirs(OUT, exist_ok=True)
ID = 'nrcan-canada-invests-to-unlock-lithium-potential-and-improve-conne'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3}, init="localStorage.setItem('vx.tipSignals','1');")
    pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('#main [data-open=\"%s\"]').click()" % ID); pg.wait_for_timeout(1000)
    pg.evaluate("document.querySelector('.fa').scrollIntoView({block:'start'})"); pg.wait_for_timeout(400)
    pg.screenshot(path=os.path.join(OUT, PRE + '_01_full_analysis.png'))
    pg.evaluate("document.querySelectorAll('.fa-scroll').forEach(function(s){s.scrollLeft=260})"); pg.wait_for_timeout(300)
    pg.screenshot(path=os.path.join(OUT, PRE + '_02_scrolled_sticky_column.png'))
    pg.evaluate("document.querySelectorAll('.fa-t')[1].scrollIntoView({block:'start'}); document.querySelectorAll('.fa-scroll').forEach(function(s){s.scrollLeft=0})"); pg.wait_for_timeout(300)
    pg.screenshot(path=os.path.join(OUT, PRE + '_03_second_table.png'))
    print('errors:', errs); c.close(); b.close()
