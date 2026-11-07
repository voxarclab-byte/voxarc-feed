"""1.3.4 screens with state provenance for Prompt Stack v4 private-scope review."""
import os, sys, json, time, hashlib
from datetime import datetime
OUT=sys.argv[1] if len(sys.argv)>1 else '/workspace/voxarc/app_v134_screens'
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src)
os.makedirs(OUT, exist_ok=True)
# keep e2e_results; remove old pngs
for f in os.listdir(OUT):
    if f.endswith('.png'): os.remove(os.path.join(OUT,f))
prov=[]
def shot(pg,n,state):
    pg.evaluate("document.getElementById('toast')&&document.getElementById('toast').classList.remove('show')")
    pg.wait_for_timeout(450)
    path=os.path.join(OUT,n)
    pg.screenshot(path=path)
    h=hashlib.sha256(open(path,'rb').read()).hexdigest()
    tab=pg.evaluate("window.__vx&&window.__vx.S&&window.__vx.S.tab")
    signed=pg.evaluate("!!(window.VXSocial&&window.VXSocial.user&&window.VXSocial.user())")
    sheet=pg.evaluate("!(document.getElementById('sheet')||{hidden:true}).hidden")
    rec={'file':n,'sha256':h,'state':state,'tab':tab,'signed_in':signed,'sheet_open':sheet,'captured_at_america_toronto':datetime.now().strftime('%Y-%m-%d %H:%M:%S %Z')}
    prov.append(rec); print(path, state)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c=b.new_context(viewport={'width':390,'height':844}, device_scale_factor=3, is_mobile=True, has_touch=True, timezone_id='America/Toronto')
    c.route('**/*', lambda r: serve(r, False, False, False)); pg=c.new_page()
    pg.add_init_script("localStorage.setItem('vx.tipSignals','1');localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));window.open=function(){return null};")
    pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1600)
    shot(pg,'01_desk_signed_out.png','signed-out feed; public Signal Desk cards; no reaction/repost row; publicSocial=false')
    sid=pg.evaluate("(()=>{const p='fr-2026-22094'; if(window.__vx.byId(p)) return p; const c=document.querySelector('#main .bcard.pi[data-open],#main .bcard[data-open]'); return c&&c.dataset.open;})()")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(1100)
    pg.evaluate("var sc=document.querySelector('#rscroll'); if(sc) sc.scrollTop=0")
    shot(pg,'02_dossier_dock_watch_note.png',f'signed-out dossier open id={sid}; pinbar Export/Watch/More; no public comments')
    sxforce(pg,'#reader .pi-actions.pinbar [data-watch]'); pg.wait_for_timeout(600)
    shot(pg,'03_watch_toast.png',f'after local Watch toggle on {sid}; no Sign-in sheet; watchlist local-only')
    sxforce(pg,'#reader [data-moredesk]'); pg.wait_for_timeout(500)
    shot(pg,'04_more_private_actions.png','More sheet: Flag, Forward, Private Note, Helpful/Not Relevant, Cite private; public cite gated')
    sx(pg,'#sheet [data-privnote]'); pg.wait_for_timeout(500)
    shot(pg,'05_private_note_sheet.png','Private Note sheet (local; no account required)')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet()"); pg.wait_for_timeout(300)
    pg.evaluate("document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('[data-tab=ask]')&&document.querySelector('[data-tab=ask]').click()"); pg.wait_for_timeout(700)
    # seed an ask answer if UI allows
    if pg.locator('#askGo, [data-ask], #btnAsk').count() or True:
        pg.evaluate("""()=>{const S=window.__vx&&window.__vx.S; if(!S||!S.items||!S.items.length) return; const q=document.querySelector('#askQ,textarea[name=ask],#askInput'); if(q){q.value='What HS codes appear in recent BIS rules?'; q.dispatchEvent(new Event('input',{bubbles:true}));} const go=document.querySelector('[data-askgo],#askGo,button.ask-go'); if(go) go.click();}""")
        pg.wait_for_timeout(900)
    shot(pg,'06_ask_grounded.png','Ask tab (grounded copilot when answer present); Cite/Save to Workspace in answer actions when rendered')
    pg.evaluate("document.querySelector('[data-tab=saved]')&&document.querySelector('[data-tab=saved]').click()"); pg.wait_for_timeout(700)
    shot(pg,'07_watchlist.png','Saved tab Watching / Private Notes (local signed-out desk)')
    pg.evaluate("document.querySelector('[data-tab=settings]')&&document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(600)
    shot(pg,'08_settings_visibility_stealth.png','Settings Visibility: Stealth default; Comment/Cite/Tracked-by private/off; Find peers hidden')
    b.close()
meta={'version':'1.3.4','suite':'screens_v134.py','publicSocial':False,'defaultVisibility':'STEALTH','screens':prov,
      'spec_sha256':'c8bb7b2ebf9a0f13294c950a29560a498d3a3d20575a4b2f6357a949c7e1c1e1'}
open(os.path.join(OUT,'PROVENANCE.json'),'w').write(json.dumps(meta,indent=2))
print('wrote', os.path.join(OUT,'PROVENANCE.json'), len(prov), 'screens')
