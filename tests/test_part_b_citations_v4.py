"""Part B: citations + section semantics (material=delta only; mitigate=pathways only)."""
import os, sys, mimetypes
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

def ask(pg, q):
    pg.evaluate(f"window.__vx.S.query={q!r}; window.__vx.S.tab='ask'; window.__vx.render()")
    pg.wait_for_timeout(500)
    return pg.evaluate("""()=>{
      const root=document.querySelector('#main .ask-ans.copilot'); if(!root) return null;
      const sec={};
      [...root.querySelectorAll('h4')].forEach(h=>{
        const ul=h.nextElementSibling; if(!ul||ul.tagName!=='UL') return;
        sec[h.textContent.trim()]=[...ul.children].map(li=>li.innerText.trim());
      });
      const claims=[];
      ['ACTION DIRECTIVE','MATERIAL AND VOLUME DELTA','MITIGATION PATHWAYS'].forEach(name=>{
        (sec[name]||[]).forEach(t=>{
          if(/Not in provided sources|No supported pathway/i.test(t)) return;
          claims.push(t);
        });
      });
      return {
        sec,
        text: root.innerText,
        claims,
        badClaims: claims.filter(t=>!/\\[S\\d+\\]/.test(t) || (!/(\\d{4}|[A-Z][a-z]{2} \\d|date not in source)/i.test(t) && !/ask-d/.test(t))),
        buttons: [...root.querySelectorAll('.pi-desk .rx')].map(b=>b.textContent.trim()),
        note: (root.querySelectorAll('.sd-note')[1]||{}).innerText||''
      };
    }""")

with sync_playwright() as p:
    b=p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    c=b.new_context(viewport={'width':390,'height':844}, is_mobile=True, has_touch=True)
    c.route('**/*', lambda r: serve(r)); pg=c.new_page()
    pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');")
    pg.goto(ORIGIN+'index.html'); pg.wait_for_timeout(1200)
    pg.evaluate("document.querySelector('[data-tab=ask]').click()"); pg.wait_for_timeout(300)

    # Entity List: typically no quantified price/volume/tariff/lead-time delta and no exemption pathway
    r=ask(pg,'Entity List')
    check(bool(r), 'Ask produced grounded answer for Entity List')
    mat=' '.join(r['sec'].get('MATERIAL AND VOLUME DELTA') or [])
    mit=' '.join(r['sec'].get('MITIGATION PATHWAYS') or [])
    check(mat.strip()=='Not in provided sources.', f'MATERIAL absence literal (got {mat!r})')
    check(mit.strip()=='No supported pathway in provided sources.', f'MITIGATION absence literal (got {mit!r})')
    check('Geographic impact' not in mat and 'Industry impact' not in mat, 'MATERIAL does not dump geo/industry tags')
    check('Compliance window' not in mit and 'HS code' not in mit and 'ECCN' not in mit, 'MITIGATION does not mislabel compliance/HS/ECCN')
    check(not r['badClaims'], 'factual claims (action) still have [Sn]+date')
    check('Save to Private Desk' in r['buttons'], 'Ask uses Save to Private Desk label')
    check('not send to teammates' in (r['note'] or '').lower() or 'do not send' in (r['note'] or '').lower(), 'Ask note denies team delivery')
    check('auto-sent' in (r['note'] or '').lower() or 'share sheet' in (r['note'] or '').lower(), 'Ask note explains Route uses share sheet')

    # Inject a synthetic item with a real price delta + exemption pathway and verify positive paths
    pg.evaluate("""()=>{
      const S=window.__vx.S;
      const base=S.items[0];
      const clone=JSON.parse(JSON.stringify(base));
      clone.id='e2e-delta-mitigation';
      clone.title='BIS proposes tariff rate change for gallium precursors';
      clone.summary='Tariff price and exemption pathway test fixture';
      clone.signal=clone.signal||{};
      clone.signal.policy=Object.assign({}, clone.signal.policy||{}, {
        operational_directive: 'Review gallium precursor sourcing against the proposed tariff schedule.',
        quantitative_anchors: [
          {value:'+25%', unit:'', label:'tariff rate increase vs prior schedule', kind:'percent', excerpt:'+25% tariff'}
        ],
        volume_delta: null,
        mitigation_pathways: ['License exception for verified dual-use medical research samples under stated end-use controls.'],
        exemptions: [],
        geo_impact: ['United States'],
        industry_impact: ['semiconductors'],
        compliance_window: 'Comment period closes in 45 days — NOT a mitigation pathway',
        hs_code: '2825.90',
        source_published_at: '2026-10-01'
      });
      S.items=[clone].concat(S.items);
    }""")
    r2=ask(pg,'gallium tariff')
    check(bool(r2), 'Ask produced answer for fixture with delta+pathway')
    mat2=' '.join(r2['sec'].get('MATERIAL AND VOLUME DELTA') or [])
    mit2=' '.join(r2['sec'].get('MITIGATION PATHWAYS') or [])
    check('+25%' in mat2 and 'tariff' in mat2.lower() and '[S1]' in mat2, f'MATERIAL shows quantified tariff delta with tag ({mat2!r})')
    check('Geographic impact' not in mat2, 'MATERIAL still excludes geo tags when delta present')
    check('License exception' in mit2 and '[S1]' in mit2, f'MITIGATION shows supported pathway with tag ({mit2!r})')
    check('Compliance window' not in mit2 and '2825.90' not in mit2, 'MITIGATION excludes compliance window and HS code')
    check(not r2['badClaims'], 'fixture claims all tagged+dated')

    # Settings natural stealth copy
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("""()=>{const main=document.querySelector('#main'); const vis=[...document.querySelectorAll('#main .group-h')].find(n=>/Visibility/i.test(n.textContent)); if(vis){main.scrollTop=vis.getBoundingClientRect().top-main.getBoundingClientRect().top+main.scrollTop-8;}}""")
    pg.wait_for_timeout(300)
    st=pg.inner_text('#main')
    check('Stealth is on by default' in st, 'Settings uses natural Stealth copy')
    check('DEFAULT_VISIBILITY' not in st, 'Settings does not show DEFAULT_VISIBILITY flag')
    check('Not sent to a team' in st or 'Private Desk on this device' in st, 'Settings Cite copy is local Private Desk')
    b.close()
print('\n'.join(notes+fails)); print(f'\n{len(notes)} passed, {len(fails)} failed'); sys.exit(1 if fails else 0)
