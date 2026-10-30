"""Sprint Week 4 screenshots (same method as Weeks 1-3: headless Chromium, 393x852 at 3x, www/ served from disk,
real bundled feed, America/Toronto time zone)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app/sprint_w4_topics'
from playwright.sync_api import sync_playwright
import e2e_harness as H
os.makedirs(OUT, exist_ok=True)
CTX = {'device_scale_factor': 3, 'timezone_id': 'America/Toronto'}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=H.CHROME, args=['--no-sandbox'])
    def shot(pg, name): pg.wait_for_timeout(500); pg.screenshot(path=os.path.join(OUT, name)); print(os.path.join(OUT, name))
    # first run: intro, then the topic picker with all four followed by default
    c, pg, errs = H.new_page(b, 393, 852, onboarded=False, ctx=CTX)
    pg.click('#onboard [data-obnext]'); pg.wait_for_timeout(600)
    shot(pg, '01_first_run_follow_topics.png')
    # the user turns off Geoeconomics and lands on For you
    pg.click('#onboard [data-v="geo"]'); pg.click('#onboard [data-obdone]'); pg.wait_for_timeout(1800)
    pg.evaluate("document.getElementById('main').scrollTop = 0")
    shot(pg, '02_for_you_feed.png')
    pg.evaluate("document.querySelector('#main .section-h').scrollIntoView({block: 'start'}); document.getElementById('main').scrollTop -= 8")
    shot(pg, '02b_for_you_latest_following.png')
    pg.evaluate("document.getElementById('main').scrollTop = 0")
    for tid, name in [('arctic', '03_arctic_desk.png'), ('minerals', '04_critical_minerals_desk.png'), ('ai', '05_ai_policy_desk.png'), ('geo', '07_geoeconomics_desk.png')]:
        pg.click(f'[data-topic="{tid}"]'); pg.wait_for_timeout(300); shot(pg, name)
    pg.click('[data-tab="settings"]'); pg.wait_for_timeout(200); pg.click('[data-settopics]'); pg.wait_for_timeout(300)
    shot(pg, '06_settings_topics.png')
    print('errors:', errs)
    c.close(); b.close()
