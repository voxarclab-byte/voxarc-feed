"""fix2: key_number on home, primary source audit trail, unlock note. Usage: OUT PREFIX [WWW]"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT, PRE = sys.argv[1], sys.argv[2]
import e2e_harness as H
if len(sys.argv) > 3: H.WWW = sys.argv[3]
from playwright.sync_api import sync_playwright
os.makedirs(OUT, exist_ok=True)
F = json.load(open(os.path.join(H.WWW, 'data', 'feed.json')))
NI = next(i['id'] for i in F['items'] if 'Japan Times' in i['signal']['source_name'])
RB = next(i['id'] for i in F['items'] if i['signal']['source_name'] == 'European Parliament')
LI = 'nrcan-canada-invests-to-unlock-lithium-potential-and-improve-conne'
def shot(pg, n): pg.wait_for_timeout(450); pg.screenshot(path=os.path.join(OUT, PRE + '_' + n)); print(n)
def unlock(pg, i): pg.evaluate("(function(){var b=document.createElement('button');b.dataset.unlock='%s';document.getElementById('main').appendChild(b);b.click();b.remove()})()" % i); pg.wait_for_timeout(900)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    c, pg, errs = H.new_page(b, 393, 852, onboarded=True, ctx={'device_scale_factor': 3}, init="localStorage.setItem('vx.tipSignals','1');")
    pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('bt-crit').scrollIntoView({block:'start'}); document.getElementById('main').scrollTop-=8"); shot(pg, '01_home_critical_key_numbers.png')
    pg.evaluate("document.querySelectorAll('#main .bcard.crit')[2].scrollIntoView({block:'start'})"); shot(pg, '02_home_more_cards.png')
    pg.locator('#main .bcard.crit').first.screenshot(path=os.path.join(OUT, PRE + '_03_card_closeup_unlock.png')); print('03')
    unlock(pg, LI); shot(pg, '04_unlock_full_analysis_note.png')
    pg.evaluate("document.querySelector('#rscroll .audit').scrollIntoView({block:'center'})"); shot(pg, '05_audit_primary_source_official.png')
    pg.evaluate("history.back()"); pg.wait_for_timeout(500); unlock(pg, RB); pg.evaluate("document.querySelector('#rscroll .audit').scrollIntoView({block:'center'})"); shot(pg, '06_audit_primary_and_reported_by.png')
    pg.evaluate("history.back()"); pg.wait_for_timeout(500); unlock(pg, NI); pg.evaluate("document.querySelector('#rscroll .audit').scrollIntoView({block:'center'})"); shot(pg, '07_audit_not_identified.png')
    print('errors:', errs); c.close(); b.close()
