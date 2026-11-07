"""1.3.4 screens with scrolled Visibility + completed Ask answer provenance."""
import os, sys, json, hashlib
from datetime import datetime
OUT=sys.argv[1] if len(sys.argv)>1 else '/workspace/voxarc/app_v134_screens'
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'e2e.py')).read().split('with sync_playwright() as p:')[0]
exec(src)
os.makedirs(OUT, exist_ok=True)
for f in os.listdir(OUT):
    if f.endswith('.png'): os.remove(os.path.join(OUT,f))
prov=[]
def shot(pg,n,state):
    pg.evaluate("document.getElementById('toast')&&document.getElementById('toast').classList.remove('show')")
    pg.wait_for_timeout(400)
    path=os.path.join(OUT,n); pg.screenshot(path=path)
    h=hashlib.sha256(open(path,'rb').read()).hexdigest()
    tab=pg.evaluate("window.__vx&&window.__vx.S&&window.__vx.S.tab")
    signed=pg.evaluate("!!(window.VXSocial&&window.VXSocial.user&&window.VXSocial.user())")
    sheet=pg.evaluate("!(document.getElementById('sheet')||{hidden:true}).hidden")
    main_txt=(pg.inner_text('#main') or '')[:240]
    rec={'file':n,'sha256':h,'state':state,'tab':tab,'signed_in':signed,'sheet_open':sheet,
         'main_excerpt':main_txt.replace('\n',' | '),
         'captured_at_america_toronto':datetime.now().strftime('%Y-%m-%d %H:%M:%S %Z')}
    prov.append(rec); print(n, '=>', state[:70])
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c=b.new_context(viewport={'width':390,'height':844}, device_scale_factor=3, is_mobile=True, has_touch=True, timezone_id='America/Toronto')
    c.route('**/*', lambda r: serve(r, False, False, False)); pg=c.new_page()
    pg.add_init_script("localStorage.setItem('vx.tipSignals','1');localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));window.open=function(){return null};")
    pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1600)
    shot(pg,'01_desk_signed_out.png','signed-out Signal Desk; no Google promise in chrome')
    sid=pg.evaluate("(()=>{const p='fr-2026-22094'; if(window.__vx.byId(p)) return p; const c=document.querySelector('#main .bcard[data-open]'); return c&&c.dataset.open;})()")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(1100)
    shot(pg,'02_dossier_dock_watch_note.png',f'dossier {sid}; Export/Watch/More dock')
    sxforce(pg,'#reader .pi-actions.pinbar [data-watch]'); pg.wait_for_timeout(500)
    shot(pg,'03_watch_toast.png','Watching state; local watch; no Sign-in sheet')
    sxforce(pg,'#reader [data-moredesk]'); pg.wait_for_timeout(450)
    shot(pg,'04_more_private_actions.png','More: Flag/Forward/Note/Helpful/Cite private; public gated note')
    sx(pg,'#sheet [data-privnote]'); pg.wait_for_timeout(450)
    shot(pg,'05_private_note_sheet.png','Private Note sheet')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet()"); pg.wait_for_timeout(250)
    pg.evaluate("document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(350)
    # Completed Ask answer
    pg.evaluate("document.querySelector('[data-tab=ask]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("window.__vx.S.query='Entity List'; window.__vx.S.tab='ask'; window.__vx.render()"); pg.wait_for_timeout(900)
    # scroll answer into view if needed
    pg.evaluate("const a=document.querySelector('#main .ask-ans'); if(a) a.scrollIntoView({block:'start'})"); pg.wait_for_timeout(300)
    shot(pg,'06_ask_grounded.png','Ask completed answer: material/mitigation literals or true deltas; Save to Private Desk; [Sn]+dates')
    pg.evaluate("document.querySelector('[data-tab=saved]').click()"); pg.wait_for_timeout(700)
    shot(pg,'07_watchlist.png','Watchlist Watching + private Watch rules (HS/material/country)')
    # Settings: open then scroll until Visibility heading is near top
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(500)
    pg.evaluate("""()=>{
      const main=document.querySelector('#main');
      const nodes=[...document.querySelectorAll('#main .group-h')];
      const vis=nodes.find(n=>/Visibility/i.test(n.textContent));
      if(vis){ const top=vis.getBoundingClientRect().top - main.getBoundingClientRect().top + main.scrollTop - 8; main.scrollTop=top; }
      else { main.scrollTop=main.scrollHeight*0.45; }
    }"""); pg.wait_for_timeout(450)
    shot(pg,'08_settings_visibility_stealth.png','Settings Visibility: Stealth is on by default (no DEFAULT_VISIBILITY flag); Cite=Private Desk local')
    # Extra: onboarding stealth/roles proof via edit profile
    pg.evaluate("document.querySelector('[data-editprofile]')&&document.querySelector('[data-editprofile]').click()"); pg.wait_for_timeout(700)
    # advance to role if on regions
    if pg.locator('#onboard [data-obnext]').count():
        pg.locator('#onboard [data-obnext]').first.click(); pg.wait_for_timeout(500)
    shot(pg,'09_onboarding_role_picker.png','Onboarding/edit role picker (procurement, supply chain, analyst, legal, other, …)')
    if pg.locator('#onboard [data-obnext]').count():
        pg.locator('#onboard [data-obnext]').first.click(); pg.wait_for_timeout(500)
    shot(pg,'10_onboarding_stealth_choice.png','Onboarding Stealth is on by default; Public disabled')
    b.close()
meta={'version':'1.3.4','suite':'screens_v134.py','publicSocial':False,'defaultVisibility':'STEALTH','googleEnabled':False,
      'spec_sha256':'c8bb7b2ebf9a0f13294c950a29560a498d3a3d20575a4b2f6357a949c7e1c1e1','screens':prov}
open(os.path.join(OUT,'PROVENANCE.json'),'w').write(json.dumps(meta,indent=2))
print('wrote provenance', len(prov))
