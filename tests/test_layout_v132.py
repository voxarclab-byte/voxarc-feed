#!/usr/bin/env python3
"""1.3.2 layout: badge wrap, compact filters, dock; responsive widths."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__))
ROOT=os.path.dirname(HERE)
sys.path.insert(0, HERE)
src=open(os.path.join(HERE,'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src, globals())
fails=[]
def check(cond, msg):
    print(('PASS ' if cond else 'FAIL ') + msg)
    if not cond: fails.append(msg)

WIDTHS=[320,360,390,430,768,1024]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    for w in WIDTHS:
        c=b.new_context(viewport={'width':w,'height':844}, device_scale_factor=2, is_mobile=w<768, has_touch=True)
        c.route('**/*', lambda r: serve(r, False, False, False)); pg=c.new_page()
        pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');window.open=function(){return null};")
        pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1200)
        # overflow: no horizontal page scroll from filter bar
        overflow=pg.evaluate("document.documentElement.scrollWidth > document.documentElement.clientWidth + 1")
        check(not overflow, f'{w}px: no document horizontal overflow')
        check(pg.locator('#main .ff-compact [data-opensfilters]').count()==1, f'{w}px: Filters button present')
        # badges wrap container exists
        check(pg.locator('#main .pi-badges').count()>0, f'{w}px: badge wrap row present')
        # open filters sheet — clickable
        pg.locator('#main [data-opensfilters]').first.click(); pg.wait_for_timeout(400)
        check(pg.locator('#sheet .ff-sheet').count()==1, f'{w}px: filter sheet opens')
        box=pg.locator('#sheet [data-ff=fImpact][data-fv=High]').bounding_box()
        check(box and box['height']>=32, f'{w}px: filter chip target tall enough')
        pg.locator('#sheet [data-closesheet]').first.click(); pg.wait_for_timeout(200)
        # detail dock
        sid=pg.evaluate("((document.querySelector('#main .bcard.pi[data-open],#main .bcard[data-open]')||{}).dataset||{}).open")
        pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(700)
        check(pg.locator('#reader .pi-actions.pinbar [data-pdf]').count()==1, f'{w}px: Export PDF')
        check(pg.locator('#reader .pi-actions.pinbar [data-watch]').count()==1, f'{w}px: Watch')
        check(pg.locator('#reader .pi-actions.pinbar [data-moredesk]').count()==1, f'{w}px: More')
        check(pg.locator('#reader .pi-social').count()==0, f'{w}px: no duplicate social row')
        # dock buttons min height
        h=pg.evaluate("Math.min(...[...document.querySelectorAll('#reader .pi-actions.pinbar .btn')].map(e=>e.getBoundingClientRect().height))")
        check(h>=40, f'{w}px: dock buttons >=40px tall (got {h})')
        pg.locator('#reader [data-moredesk]').click(force=True); pg.wait_for_timeout(300)
        check(pg.locator('#sheet [data-flag]').count()==1, f'{w}px: More has Flag')
        pg.evaluate("window.__vx.closeSheet()"); c.close()
    b.close()
print('RESULT', len(fails), 'failed')
sys.exit(1 if fails else 0)
