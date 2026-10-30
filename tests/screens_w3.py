"""Sprint Week 3 screenshots (same method as Weeks 1-2: headless Chromium, 393x852 at 3x, www/ served from disk,
returning user, real bundled feed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app/sprint_w3'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
OPEN = 'id => document.querySelector(`#main .card[data-open="${id}"]`).click()'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    def page(): return H.new_page(b, 393, 852, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    def shot(pg, name): pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(OUT, name)); print(os.path.join(OUT, name))
    c, pg, errs = page()
    pg.evaluate("document.querySelector('.dlsec').scrollIntoView({block: 'start'}); document.getElementById('main').scrollTop -= 8")
    shot(pg, '01_upcoming_deadlines_with_grants_gov.png')
    pg.evaluate(OPEN, '6ac8edbd6722b5b4db1fbb20'); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#reader .sowhat').scrollIntoView({block: 'start'})")
    shot(pg, '02_back_catalogue_reader_edited_so_what.png')
    pg.evaluate("document.querySelector('#reader .sources').scrollIntoView({block: 'center'})")
    shot(pg, '03_back_catalogue_reader_backfilled_sources.png')
    pg.click('#reader [data-back]'); pg.wait_for_timeout(400)
    pg.evaluate("[...document.querySelectorAll('#main .card .ps-chip')].find(e => /NRCan/.test(e.textContent)).closest('.card').scrollIntoView({block: 'start'}); document.getElementById('main').scrollTop -= 8")
    shot(pg, '04_feed_nrcan_card_usgs_lithium.png')
    cid = pg.evaluate("[...document.querySelectorAll('#main .card')].find(e => /Rare earths: world/.test((e.querySelector('.dcard') || {}).textContent || '')).dataset.open")
    pg.evaluate(OPEN, cid); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#reader .dcard').scrollIntoView({block: 'center'})")
    shot(pg, '05_reader_usgs_rare_earths_card.png')
    print('errors:', errs)
    c.close(); b.close()
