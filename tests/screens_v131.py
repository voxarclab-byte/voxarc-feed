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
      const prefer='fr-2026-22094';
      if (window.__vx && window.__vx.byId && window.__vx.byId(prefer)) return prefer;
      const unlocks=[...document.querySelectorAll('#main [data-dossier]')].map(e=>e.dataset.dossier);
      if (unlocks.length) return unlocks[0];
      const c=document.querySelector('#main .bcard.pi[data-open], #main .bcard[data-open]');
      return c && c.dataset.open;
    })()""")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(1100)
    # dump presence for diagnostics
    print('detail sections', pg.evaluate("""(() => {
      const q=s=>!!document.querySelector('#reader '+s);
      const sc=document.querySelector('#rscroll');
      return {tl:q('.pi-tl'),rubric:q('.pi-rubric'),actions:q('.pi-actions'),chips:q('.pi-chips'),social:q('.pi-social'),audit:q('.pi-audit'),scrollH:sc&&sc.scrollHeight,clientH:sc&&sc.clientHeight};
    })()"""))
    def scroll_shot(name, sel=None, y=None):
      if sel:
        pg.evaluate(f"""(() => {{
          const el=document.querySelector('#reader {sel}');
          const sc=document.querySelector('#rscroll');
          if (el && sc) {{
            const top = el.getBoundingClientRect().top - sc.getBoundingClientRect().top + sc.scrollTop - 40;
            sc.scrollTop = Math.max(0, top);
          }} else if (sc && {('null' if y is None else y)} !== null) {{
            sc.scrollTop = {0 if y is None else y};
          }}
        }})()""")
      elif y is not None:
        pg.evaluate(f"var sc=document.querySelector('#rscroll'); if(sc) sc.scrollTop={y};")
      shot(pg, name)
    scroll_shot('03_detail_instrument_no_hero.png', y=0)
    scroll_shot('04_geo_industry_chips.png', sel='.pi-chips', y=400)
    scroll_shot('05_stage_timeline.png', sel='.pi-tl', y=700)
    scroll_shot('06_impact_score_rubric.png', sel='.pi-rubric', y=1100)
    scroll_shot('07_pinned_actions.png', sel='.pi-actions', y=1400)
    scroll_shot('08_desk_actions.png', sel='.pi-social', y=1800)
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
