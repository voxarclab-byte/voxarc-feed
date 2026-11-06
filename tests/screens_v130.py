"""1.3.0 policy-intelligence screens (demo backend, phone 393x852 @3x). Usage: screens_v130.py OUT"""
import os, sys
OUT = sys.argv[1] if len(sys.argv) > 1 else '/workspace/voxarc/app_v130_screens'
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src)
os.makedirs(OUT, exist_ok=True)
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
    # 01 feed brief
    shot(pg, '01_feed_signal_brief.png')
    # 02 free card with anchors / primary source
    pg.evaluate("var a=document.querySelector('#main .bcard'); a&&a.scrollIntoView({block:'start'}); document.getElementById('main').scrollTop-=40")
    shot(pg, '02_free_card_mechanism.png')
    # 03 unlock visible
    pg.evaluate("var u=document.querySelector('#main [data-unlock]'); u&&u.scrollIntoView({block:'center'})")
    shot(pg, '03_card_unlock_when_detail.png')
    # open expanded
    sid = pg.evaluate("([...] .concat(document.querySelectorAll('#main .bcard[data-open]')).find(e=>document.querySelector('[data-unlock=\"'+e.dataset.open+'\"]'))||document.querySelector('#main .bcard[data-open]')).dataset.open".replace('[...] .concat','Array.from'))
    # simpler:
    sid = pg.evaluate("""(() => {
      const unlocks=[...document.querySelectorAll('#main [data-unlock]')].map(e=>e.dataset.unlock);
      if (unlocks.length) return unlocks[0];
      return document.querySelector('#main .bcard[data-open]').dataset.open;
    })()""")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(900)
    shot(pg, '04_expanded_policy_detail.png')
    pg.evaluate("document.querySelector('#reader .pi-audit')&&document.querySelector('#reader .pi-audit').scrollIntoView({block:'center'})")
    shot(pg, '05_audit_trail.png')
    pg.evaluate("document.querySelector('#reader .pi-actions')&&document.querySelector('#reader .pi-actions').scrollIntoView({block:'center'})")
    shot(pg, '06_enterprise_actions.png')
    # PDF
    sx(pg, '#reader [data-pdf]'); pg.wait_for_timeout(500)
    shot(pg, '07_export_pdf_print_brief.png')
    # Flag
    sx(pg, '#reader [data-flag]'); shot(pg, '08_flag_to_legal.png')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet()"); pg.wait_for_timeout(250)
    # Watchlist
    sx(pg, '#reader [data-watch]'); pg.wait_for_timeout(400)
    shot(pg, '09_watchlist_added.png')
    # Tables / full analysis if present
    if pg.locator('#reader .fa').count():
        pg.evaluate("document.querySelector('#reader .fa').scrollIntoView({block:'start'})"); shot(pg, '10_history_table.png')
    else:
        shot(pg, '10_history_table.png')  # still capture reader state
    # Comments remain in detail
    pg.evaluate("document.querySelector('#reader .sx-cm')&&document.querySelector('#reader .sx-cm').scrollIntoView({block:'start'})")
    shot(pg, '11_comments_in_detail.png')
    pg.evaluate("document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(400)
    # no social row on feed
    pg.evaluate("document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(400)
    shot(pg, '12_feed_no_social_row.png')
    b.close()
