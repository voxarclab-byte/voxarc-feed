"""Part B: every factual claim in grounded Ask output has [Sn] and a source date."""
import os, re, sys, mimetypes, json
from playwright.sync_api import sync_playwright
HERE=os.path.dirname(os.path.abspath(__file__)); ROOT=os.path.dirname(HERE); WWW=os.path.join(ROOT,'www')
CHROME='/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN='https://app.local/'
DEMO="window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false};"
fails, notes=[], []
def check(c,m): (notes if c else fails).append(('PASS ' if c else 'FAIL ')+m)
def serve(route):
    url=route.request.url
    if url.startswith(ORIGIN):
        path=url[len(ORIGIN):].split('?')[0] or 'index.html'
        if path=='js/social-config.js': return route.fulfill(status=200, body=DEMO, content_type='application/javascript')
        fp=os.path.join(WWW,path)
        if os.path.isfile(fp): return route.fulfill(status=200, body=open(fp,'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    return route.abort('failed')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c=b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
    c.route('**/*', lambda r: serve(r)); pg=c.new_page()
    pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');")
    pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('[data-tab=ask]').click()"); pg.wait_for_timeout(400)
    # Use a query that hits real bundled signals
    pg.evaluate("window.__vx.S.query='Entity List'; window.__vx.render()"); pg.wait_for_timeout(700)
    html=pg.inner_html('#main .ask-ans') if pg.locator('#main .ask-ans').count() else ''
    text=pg.inner_text('#main .ask-ans') if html else ''
    check(bool(html), 'Ask produced a grounded answer for Entity List')
    check('[S1]' in text, 'answer includes [S1] source tag')
    # every <li> under action/material/mitigate that is not a placeholder must have [Sn] and ask-d or date phrase
    stats=pg.evaluate("""()=>{
      const root=document.querySelector('#main .ask-ans.copilot'); if(!root) return {ok:false,reason:'no copilot'};
      const sections=[...root.querySelectorAll('h4')];
      const bad=[]; let claims=0;
      for (const h of sections){
        if(!/ACTION|MATERIAL|MITIGATION/i.test(h.textContent)) continue;
        let ul=h.nextElementSibling; if(!ul||ul.tagName!=='UL') continue;
        [...ul.children].forEach(li=>{
          const t=li.innerText||'';
          if(/Not in provided sources|No supported pathway/i.test(t)) return;
          claims++;
          if(!/\\[S\\d+\\]/.test(t)) bad.push('missing tag: '+t.slice(0,80));
          if(!/(\\d{4}|[A-Z][a-z]{2} \\d|date not in source|ago|Today|Yesterday)/i.test(t) && !li.querySelector('.ask-d'))
            bad.push('missing date: '+t.slice(0,80));
        });
      }
      const sources=[...root.querySelectorAll('.ask-cites li')].map(e=>e.innerText);
      const stale=!!root.querySelector('.ask-stale');
      return {ok:true, claims, bad, sources:sources.length, stale, hasConflict:!!root.querySelector('.ask-conflict')};
    }""")
    check(stats.get('ok'), f"parsed answer structure ({stats})")
    check(stats.get('claims',0)>=1, f"at least one factual claim line ({stats.get('claims')})")
    check(not stats.get('bad'), 'every factual claim has [Sn] and date: '+'; '.join(stats.get('bad') or [])[:300])
    check(stats.get('sources',0)>=1, 'SOURCES list present with dates')
    # Google not advertised
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(400)
    st=pg.inner_text('#main')
    check('Google or email' not in st and 'Continue with Google' not in st, 'Settings/account does not promise Google while disabled')
    # Visibility section exists
    pg.evaluate("const m=document.querySelector('#main'); m.scrollTop=m.scrollHeight"); pg.wait_for_timeout(300)
    check('Stealth Corporate Mode' in pg.inner_text('#main'), 'Visibility Stealth controls present when scrolled')
    b.close()
print('\n'.join(notes+fails)); print(f'\n{len(notes)} passed, {len(fails)} failed'); sys.exit(1 if fails else 0)
