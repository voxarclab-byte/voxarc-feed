"""Sprint Week 2 screenshots (same method as Week 1: headless Chromium, 393x852 at 3x, www/ served from disk,
returning user). Uses the real bundled feed (www/data/feed.json, built from live official sources)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app/sprint_w2'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    def page(): return H.new_page(b, 393, 852, ctx={'device_scale_factor': 3, 'timezone_id': 'America/Toronto'})
    def shot(pg, name): pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(OUT, name)); print(os.path.join(OUT, name))
    c, pg, errs = page()
    pg.evaluate("document.querySelector('.dlsec').scrollIntoView({block: 'start'}); document.getElementById('main').scrollTop -= 8")
    shot(pg, '01_upcoming_deadlines.png')
    pg.evaluate("document.querySelector('#main .card.hero').scrollIntoView({block: 'start'})")
    shot(pg, '02_feed_primary_source_so_what_deadline.png')
    pg.evaluate("document.querySelectorAll('#main .card .ps-chip')[2].closest('.card').scrollIntoView({block: 'start'})")
    shot(pg, '03_feed_primary_sources_data_card.png')
    pid = pg.evaluate("document.querySelector('#main .card .dl-chip').closest('.card').dataset.open")
    pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', pid); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#reader .sowhat').scrollIntoView({block: 'center'})")
    shot(pg, '04_reader_so_what_key_dates_primary.png')
    pg.click('#reader [data-back]'); pg.wait_for_timeout(400)
    cid = pg.evaluate("[...document.querySelectorAll('#main .card')].find(e => /Nickel|Copper/.test((e.querySelector('.dcard') || {}).textContent || '')).dataset.open")
    pg.evaluate('id => document.querySelector(`#main .card[data-open="${id}"]`).click()', cid); pg.wait_for_timeout(500)
    pg.evaluate("document.querySelector('#reader .dcard').scrollIntoView({block: 'center'})")
    shot(pg, '05_reader_data_card_so_what.png')
    pg.click('#reader [data-back]'); pg.wait_for_timeout(400)
    pg.click('[data-topic="arctic"]'); pg.wait_for_timeout(300)
    pg.evaluate("[...document.querySelectorAll('#main .card')].find(e => e.querySelector('.ps-chip') && e.querySelector('.dcard')).scrollIntoView({block: 'start'}); document.getElementById('main').scrollTop -= 8")
    shot(pg, '06_arctic_feed_primary_source_sea_ice_card.png')
    print('errors:', errs)
    c.close(); b.close()
