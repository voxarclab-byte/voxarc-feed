"""1.3.1 vc13 terminal screens (demo, 393x852 @3x). Usage: screens_v131.py OUT"""
import os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_v131_screens'
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src)
os.makedirs(OUT, exist_ok=True)
# wipe old screens
for f in os.listdir(OUT):
    if f.endswith('.png'): os.remove(os.path.join(OUT, f))
def shot(pg, n):
    pg.evaluate("document.getElementById('toast')&&document.getElementById('toast').classList.remove('show')")
    pg.wait_for_timeout(450); pg.screenshot(path=os.path.join(OUT, n)); print(os.path.join(OUT, n))
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c = b.new_context(viewport={'width': 393, 'height': 852}, device_scale_factor=3, is_mobile=True, has_touch=True, timezone_id='America/Toronto')
    c.route('**/*', lambda r: serve(r, False, False, False)); pg = c.new_page()
    pg.add_init_script("localStorage.setItem('vx.tipSignals','1');window.open=function(){return null};")
    pg.goto(ORIGIN + 'index.html'); pg.wait_for_timeout(1500)
    if pg.locator('#onboard').count() and pg.is_visible('#onboard'):
        pg.locator('#onboard [data-obdone], #onboard [data-obnext]').first.click(); pg.wait_for_timeout(500)
    pg.evaluate("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}))"); pg.reload(); pg.wait_for_timeout(1500)
    shot(pg, '01_signal_desk_cards.png')
    pg.evaluate("var a=document.querySelector('#main .bcard.pi'); a&&a.scrollIntoView({block:'start'})")
    shot(pg, '02_card_tier_score_status.png')
    sid = pg.evaluate("""(() => {
      const unlocks=[...document.querySelectorAll('#main [data-dossier]')].map(e=>e.dataset.dossier);
      if (unlocks.length) return unlocks[0];
      const c=document.querySelector('#main .bcard.pi[data-open], #main .bcard[data-open]');
      return c && c.dataset.open;
    })()""")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(900)
    shot(pg, '03_detail_instrument_no_hero.png')
    pg.evaluate("document.querySelector('#reader .pi-chips')&&document.querySelector('#reader .pi-chips').scrollIntoView({block:'center'})")
    shot(pg, '04_geo_industry_chips.png')
    pg.evaluate("document.querySelector('#reader .pi-tl')&&document.querySelector('#reader .pi-tl').scrollIntoView({block:'center'})")
    shot(pg, '05_stage_timeline.png')
    pg.evaluate("document.querySelector('#reader .pi-rubric')&&document.querySelector('#reader .pi-rubric').scrollIntoView({block:'center'})")
    shot(pg, '06_impact_score_rubric.png')
    pg.evaluate("document.querySelector('#reader .pi-actions')&&document.querySelector('#reader .pi-actions').scrollIntoView({block:'end'})")
    shot(pg, '07_pinned_actions.png')
    pg.evaluate("document.querySelector('#reader .pi-social')&&document.querySelector('#reader .pi-social').scrollIntoView({block:'center'})")
    shot(pg, '08_desk_actions.png')
    pg.evaluate("document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('[data-tab=brief]').click()"); pg.wait_for_timeout(700)
    shot(pg, '09_dashboard_importance_horizon.png')
    pg.evaluate("document.querySelector('#main .dash-bars')&&document.querySelector('#main .dash-bars').scrollIntoView({block:'start'})")
    shot(pg, '10_dashboard_impact_by_country.png')
    pg.evaluate("var bars=[...document.querySelectorAll('#main .dash-sec')]; var ind=bars.find(s=>/industry/i.test(s.innerText)); ind&&ind.scrollIntoView({block:'start'})")
    shot(pg, '11_dashboard_impact_by_industry.png')
    pg.evaluate("document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(400)
    shot(pg, '12_feed_no_social_no_hero.png')
    pg.evaluate("document.querySelector('[data-tab=ask]').click()"); pg.wait_for_timeout(500)
    pg.fill('#q','UFLPA'); pg.press('#q','Enter'); pg.wait_for_timeout(900)
    shot(pg, '13_ask_grounded_copilot.png')
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(600)
    pg.evaluate("var t=document.querySelector('[data-trust=methodology]'); t&&t.scrollIntoView({block:'center'})")
    shot(pg, '14_settings_trust.png')
    b.close()
