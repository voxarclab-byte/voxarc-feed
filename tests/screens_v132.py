"""1.3.2 screens: compact filters, filter sheet, detail dock, More sheet."""
import os, sys
OUT=sys.argv[1] if len(sys.argv)>1 else '/workspace/voxarc/app_v132_screens'
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src)
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith('.png'): os.remove(os.path.join(OUT,f))
def shot(pg,n):
    pg.evaluate("document.getElementById('toast')&&document.getElementById('toast').classList.remove('show')")
    pg.wait_for_timeout(400); pg.screenshot(path=os.path.join(OUT,n)); print(os.path.join(OUT,n))
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c=b.new_context(viewport={'width':390,'height':844}, device_scale_factor=3, is_mobile=True, has_touch=True, timezone_id='America/Toronto')
    c.route('**/*', lambda r: serve(r, False, False, False)); pg=c.new_page()
    pg.add_init_script("localStorage.setItem('vx.tipSignals','1');localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));window.open=function(){return null};")
    pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1500)
    shot(pg,'01_feed_compact_filters.png')
    pg.locator('#main [data-opensfilters]').first.click(); pg.wait_for_timeout(500)
    shot(pg,'02_filter_sheet.png')
    pg.locator('#sheet [data-closesheet]').first.click(); pg.wait_for_timeout(300)
    sid=pg.evaluate("(()=>{const p='fr-2026-22094'; if(window.__vx.byId(p)) return p; const c=document.querySelector('#main .bcard.pi[data-open],#main .bcard[data-open]'); return c&&c.dataset.open;})()")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(1000)
    pg.evaluate("var sc=document.querySelector('#rscroll'); if(sc) sc.scrollTop=0")
    shot(pg,'03_detail_top.png')
    pg.evaluate("var sc=document.querySelector('#rscroll'); if(sc) sc.scrollTop=sc.scrollHeight")
    pg.wait_for_timeout(400)
    shot(pg,'04_detail_dock.png')
    pg.locator('#reader [data-moredesk]').click(force=True); pg.wait_for_timeout(400)
    shot(pg,'05_more_sheet.png')
    b.close()
