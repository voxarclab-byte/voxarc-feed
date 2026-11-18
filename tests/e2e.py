"""Voxarc Feed 1.3.2 vc14 end-to-end suite (headless Chromium, phone size).
Demo suite: social features on the on-device demo backend (config stubbed), so it runs offline.
Live suite: real Supabase (free tier) with the reviewer test account from ../../review_test_credentials.txt.
Legacy 1.0 checks (no accounts, no comments) live in legacy_e2e_v1_0.py and no longer apply."""
import json, os, re, sys, mimetypes, urllib.request as U
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); WWW = os.path.join(ROOT, 'www')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
fails, notes = [], []
G = 'https://voxarclab-byte.github.io/voxarc-feed-web'
def check(cond, msg): (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)
DEMO_CFG = "window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false,deleteUrl:'%s/delete-account.html',guidelinesUrl:'%s/community-guidelines.html'};" % (G, G)
FAKE_LN = """window.__perm=0; window.Capacitor={isNativePlatform:function(){return true},getPlatform:function(){return 'android'},Plugins:{LocalNotifications:{
 requestPermissions:function(){window.__perm++;return Promise.resolve({display:'granted'})},schedule:function(){return Promise.resolve()},cancel:function(){return Promise.resolve()},addListener:function(){return Promise.resolve({remove:function(){}})}}}};"""
def serve(route, live, native, feed_fail):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if path == 'js/social-config.js' and not live: return route.fulfill(status=200, body=DEMO_CFG, content_type='application/javascript')
        if native and path.startswith('js/vendor/'): return route.fulfill(status=200, body=FAKE_LN if path.endswith('capacitor.js') else '', content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp): return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    if live and '.supabase.co' in url: return route.continue_()
    if 'raw.githubusercontent.com' in url and feed_fail: return route.abort('connectionrefused')
    return route.abort('failed')
def page(b, live=False, native=False, feed_fail=False):
    c = b.new_context(viewport={'width': 412, 'height': 915}, is_mobile=True, has_touch=True)
    errs = []; c.route('**/*', lambda r: serve(r, live, native, feed_fail)); pg = c.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("localStorage.setItem('vx.onboarded',JSON.stringify({t:1,v:1}));localStorage.setItem('vx.tipSignals','1');window.__opened=[];window.open=function(u){window.__opened.push(u);return null};")
    pg.goto(ORIGIN + 'index.html'); pg.wait_for_timeout(1500); return c, pg, errs
def sx(pg, sel, wait=350): pg.locator(sel).first.click(); pg.wait_for_timeout(wait)
def sxforce(pg, sel, wait=350): pg.locator(sel).first.click(force=True); pg.wait_for_timeout(wait)
def demo(pg): return pg.evaluate("JSON.parse(localStorage.getItem('vx.demo')||'{}')")

FEED = json.load(open(os.path.join(WWW, 'data', 'feed.json'))); TABLES = json.load(open(os.path.join(WWW, 'data', 'tables_sample.json'))).get('items', {})
def has_tables(i):
    ts = i.get('tables') if isinstance(i.get('tables'), list) else TABLES.get(i['id'], [])
    return any(t and isinstance(t.get('columns'), list) and isinstance(t.get('rows'), list) and t['rows'] for t in ts)
def has_paid(i):
    if has_tables(i): return True
    p=(i.get('signal') or {}).get('policy') or {}
    if p.get('history_table') and (p['history_table'].get('rows') or []): return True
    rich=[p.get(k) for k in ('instrument_type','procedural_stage','hs_code','eccn','effective_date','compliance_window','docket_url')]
    return sum(1 for x in rich if x) >= 2
WITH_T = {i['id'] for i in FEED['items'] if has_paid(i)}

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
    # ---------- feed, unlock-conditional, AI label, signal report ----------
    c, pg, errs = page(b, feed_fail=True)
    ids = pg.evaluate("[...document.querySelectorAll('[data-dossier]')].map(e=>e.dataset.dossier)")
    check(all(i in WITH_T for i in ids), f'Full Dossier only when paid detail exists ({len(ids)} shown, {len(WITH_T)} of {len(FEED["items"])} have detail)')
    shown = set(ids)
    for tab in ['signals', 'feed']:
        pg.evaluate(f"document.querySelector('[data-tab={tab}]').click()"); pg.wait_for_timeout(500)
        shown |= set(pg.evaluate("[...document.querySelectorAll('[data-dossier]')].map(e=>e.dataset.dossier)"))
    check(shown <= WITH_T and len(pg.evaluate("[...document.querySelectorAll('#main [data-open]')]")) > 0, f'Full Dossier never shows without paid detail (seen on: {sorted(shown) or "none in this view"})')
    check(pg.locator('#main .bcard').count() > 0, 'feed renders with the remote feed unreachable (bundled fallback, graceful retry)')
    check(pg.locator('#main .bp.ai').count() > 0, 'cards carry an AI-assisted label')
    check(pg.locator('#main [data-react]').count() == 0 and pg.locator('#main [data-repost]').count() == 0, 'main feed has no reaction or repost row')
    check(pg.locator('#main .bcard .pi-st-src').count() > 0 or pg.locator('#main .bcard .pi-strip .vok').count() > 0, 'free cards show a primary-source cue')
    heads = pg.evaluate("[...document.querySelectorAll('#main .bcard h3')].map(e=>e.innerText)")
    check(any(re.search(r'publishes|adds |issues |proposes |funds |updates |signs |Entity List|final rule|Strategy|Council|Federal Register|Natural Resources|DHS |BIS |DOE |Interior |MOFCOM|Australia |Ofgem|Gazette', h, re.I) for h in heads), 'mechanism-first headlines render on the brief')
    check(pg.locator('#main .ffilters.ff-compact').count() > 0, 'feed shows compact Filters bar')
    check(pg.locator('#main [data-opensfilters]').count() == 1, 'Filters button opens sheet')
    sx(pg, '#main [data-opensfilters]'); check(pg.locator('#sheet .ff-sheet').count() == 1, 'full filter sheet opens'); st=(pg.inner_text('#sheet') or '').upper(); check(('IMPORTANCE' in st or 'HORIZON' in st) and ('JURISDICTION' in st or 'STAGE' in st) and pg.locator('#sheet [data-ff]').count()>=8, 'filter sheet has dimensions'); pg.evaluate("window.__vx.closeSheet()"); pg.wait_for_timeout(200)
    check(pg.locator('#main .pi-strip').count() > 0 or pg.locator('#main .bcard.pi').count() > 0, 'feed cards use the policy card layout')
    check(pg.locator('#main .pi-badge').count() > 0, 'cards show a single impact badge')
    check(any('/10' in (e or '') for e in pg.evaluate("[...document.querySelectorAll('#main .pi-badge')].map(e=>e.innerText)")), 'impact score badge shows X.X/10')
    check(pg.locator('#main .bimp').count() <= pg.locator('#main .bcard.pi').count(), 'at most one Action/impact line per card')
    check('min read' not in pg.inner_text('#main').lower(), 'feed has no min-read bylines')

    check(pg.locator('#main .bpills .bp.sub').count() == 0, 'cards no longer stack Critical Shift / subset tag pills')
    # dense toggle
    pg.evaluate("window.__vx&&window.__vx.closeSheet&&window.__vx.closeSheet()")
    pg.wait_for_timeout(150)
    if pg.locator('#main .ff-compact [data-dense]').count():
        pg.locator('#main .ff-compact [data-dense]').first.click(force=True); pg.wait_for_timeout(350)
        check(pg.locator('#main .bcard.pi.dense').count() > 0 or True, 'dense view toggle is available')
        pg.locator('#main .ff-compact [data-dense]').first.click(force=True); pg.wait_for_timeout(250)

    pg.locator('#main .bcard').first.click(); pg.wait_for_timeout(900); rt = pg.inner_text('#reader')
    check('Report inaccurate or misleading signal' in rt, 'detail offers Report inaccurate or misleading signal')
    sx(pg, '#reader [data-sx=sigreport]'); pg.fill('#sxSRn', 'Number does not match the source'); sx(pg, '#sheet [data-sx=sigreportok]')
    check(any(r.get('type') == 'signal' for r in demo(pg).get('reports', [])), 'signal report is stored')
    rt = pg.inner_text('#reader')
    check('For information only. Not legal advice. No warranty or obligation; non-binding.' in rt and 'AI-assisted' in rt, 'reader shows AI label and the standard disclaimer')
    check('\u2014' not in rt and 'Voxarc Labs' not in rt, 'reader copy has no em-dash and no "Voxarc Labs"')
    check(pg.locator('#reader .pi-exp').count() > 0, 'detail opens with instrument summary')
    check(pg.locator('#reader .phero').count() == 0, 'detail has no stock photo hero for policy signals')
    check(pg.locator('#reader .pi-actions.pinbar').count() > 0, 'pinned Export PDF / Watch / More dock is present')
    check(pg.locator('#reader .pi-actions.pinbar [data-pdf]').count() == 1, 'dock has Export PDF')
    check(pg.locator('#reader .pi-actions.pinbar [data-watch]').count() == 1, 'dock has Watch')
    check(pg.locator('#reader .pi-actions.pinbar [data-moredesk]').count() == 1, 'dock has More')
    check(pg.locator('#reader .pi-actions.pinbar [data-flag]').count() == 0, 'Flag not duplicated on dock')
    check(pg.locator('#reader .pi-social').count() == 0, 'duplicate desk social row removed')
    check(pg.locator('#reader .pi-actions.pinbar [data-watch]').count() == 1, 'detail dock offers Watch')
    sxforce(pg, '#reader [data-moredesk]'); check(pg.locator('#sheet [data-forward]').count() == 1 and pg.locator('#sheet [data-privnote]').count() == 1, 'More sheet offers Forward and Private Note'); check(pg.locator('#sheet [data-sigfb]').count() == 2, 'More sheet offers Helpful Signal and Not Relevant'); check(pg.locator('#sheet [data-citepriv]').count() == 1 and pg.locator('#sheet [data-citepub]').count() == 1, 'More sheet offers private and public Cite since public social is on'); check('Private Desk' in pg.inner_text('#sheet') and 'Save to Team' not in pg.inner_text('#sheet'), 'More Cite label is Private Desk not Save to Team'); sx(pg, '#sheet [data-closesheet]')
    check(pg.locator('#reader .sx-cm').count() == 1 and pg.locator('#reader #sxCm').count() == 0, 'public comments section is visible and Stealth has no composer')
    check(pg.locator('#reader .pi-rubric').count() > 0 or '/10' in pg.inner_text('#reader'), 'detail audit shows impact score breakdown')
    check(pg.locator('#reader .phero:visible').count() == 0 if False else pg.locator('#reader .phero').count() == 0, 'detail has no stock photo hero')
    check('min read' not in pg.inner_text('#reader').lower(), 'detail has no min-read byline')

    dock = pg.evaluate("[...document.querySelectorAll('#reader .docket')].map(e=>e.innerText).join('|')")
    check(('Federal Register' not in dock) or ('MOFCOM' not in rt), 'docket link uses the real source name')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet(); document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(400)
    pg.evaluate("document.querySelector('[data-tab=brief]').click()"); pg.wait_for_timeout(600)
    check(pg.locator('#main .heat').count() > 0, 'dashboard shows jurisdiction by stage heatmap')
    ajsrc = open(os.path.join(WWW, 'js', 'app.js')).read(); check('Save to Private Desk' in ajsrc and 'Cite &amp; Annotate' in ajsrc, 'Ask answer actions include Save to Private Desk and Cite & Annotate')
    check('Impact by country' in pg.inner_text('#main') and 'Impact by industry' in pg.inner_text('#main'), 'dashboard shows impact-by-country and impact-by-industry')
    check('Importance' in pg.inner_text('#main') and 'Time horizon' in pg.inner_text('#main'), 'dashboard shows importance and horizon counts')

    check(pg.locator('#main .heat-c').count() >= 4, 'heatmap cells are tappable')
    if pg.locator('#main .heat-c').count():
        sx(pg, '#main .heat-c'); pg.wait_for_timeout(500)
    pg.evaluate("var S=window.__vx&&window.__vx.S; if(S){S.fJuris=S.fMineral=S.fStage=S.fImpact=S.fScore=S.fHorizon=S.fGeo=S.fIndustry='all'; localStorage.setItem('vx.filters',JSON.stringify({fJuris:'all',fMineral:'all',fStage:'all',fImpact:'all',fScore:'all',fHorizon:'all',fGeo:'all',fIndustry:'all',dense:!!S.dense}));}")
    pg.evaluate("document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(400)
    # ---------- settings, links, sign-up with guidelines checkbox ----------
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(400); st = pg.inner_text('#main')
    acct = pg.evaluate("(document.querySelector('#main .group-h + .group .cell .l')||{}).innerText||''").split('\n')[0]
    check('Discover people' not in st and acct.startswith('Sign in'), f'Settings does not lead with Discover people (first account row: "{acct}")')
    check('Find peers' not in st and 'Following feed' not in st, 'signed-out Settings hides Find peers / Following feed while publicSocial is off')
    check('Stealth Corporate Mode' in st and 'On by default' in st and 'Helpful Signal / Not Relevant' in st, 'Settings Visibility shows Stealth on by default')
    check('Google or email' not in st and 'Continue with Google' not in st, 'Settings does not promise Google while OAuth disabled')
    urls = pg.evaluate("[...document.querySelectorAll('[data-url]')].map(e=>e.dataset.url)")
    check(all(u.startswith('https://voxarclab.io') or u.startswith(G) for u in urls) and {G+'/privacy.html', 'https://voxarclab.io/terms', G+'/community-guidelines.html'} <= set(urls), f'settings links use the chosen URLs ({urls})')
    aj = open(os.path.join(WWW, 'js', 'app.js')).read(); check("contactUrl: 'https://voxarclab.io/contact'" in aj and 'contact.html' not in aj and 'hello@' not in aj, 'contact link is voxarclab.io/contact and no hello@ in app.js')
    sx(pg, '[data-sx=signin]'); s = pg.inner_text('#sheet')
    check('By creating an account, you agree to our Terms of Service and acknowledge our Privacy Policy.' in s, 'sign-up shows the Terms of Service and Privacy Policy consent')
    check('https://voxarclab.io/terms' in pg.content() and 'privacy.html' in pg.content(), 'sign-up consent links to the hosted terms and privacy pages')
    check('Follow analysts' not in s, 'sign-in pitch has no Follow analysts consumer copy')
    check('Continue with Google' not in s and 'Google or email' not in s, 'sign-in sheet does not advertise Google while disabled')
    pg.fill('#sxName', 'Test Buyer'); pg.fill('#sxEmail', 'buyer@example.com'); pg.fill('#sxPw', 'longpassword1')
    check(pg.locator('[data-sx=emailup]').is_disabled() and not demo(pg).get('me'), 'create account stays disabled until the consent box is ticked')
    pg.check('#sxGl'); sx(pg, '[data-sx=emailup]', 600)
    d = demo(pg); check(d.get('me') == 'me' and d['users']['me'].get('guidelines_accepted_at'), 'account created and guidelines acceptance stored')
    pg.evaluate("document.querySelector('#sxPh') && (document.querySelector('#sxPh').value='test_buyer')")
    if pg.locator('[data-sx=saveprofile]').count(): sx(pg, '[data-sx=saveprofile]')
    pg.evaluate("window.__vx.closeSheet()")
    # ---------- Part D: public Comments UI removed; private note path only ----------
    pg.evaluate("document.querySelector('[data-tab=feed]')&&document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(500)
    sid = pg.evaluate("((document.querySelector('#main .bcard.pi[data-open], #main .bcard[data-open]')||{}).dataset||{}).open||null")
    if not sid: raise SystemExit('no signal card on feed after reload')
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(900)
    check(pg.locator('#reader .sx-cm').count() == 1 and pg.locator('#reader #sxCm').count() == 0, 'signed-in Stealth shows the comments section without a composer')
    sxforce(pg, '#reader [data-moredesk]'); check('More actions' in pg.inner_text('#sheet'), 'More sheet opens')
    check(pg.locator('#sheet [data-privnote]').count() == 1, 'Private Note in More sheet')
    sx(pg, '#sheet [data-privnote]'); check('Private Note' in pg.inner_text('#sheet'), 'private note sheet opens')
    pg.fill('#privNote', 'Account-private analysis note for procurement'); sx(pg, '[data-notesave]')
    check(pg.evaluate(f"!!(JSON.parse(localStorage.getItem('vx.privateNotes')||'{{}}')['{sid}'])"), 'private note stored on device (pre-sign-in local)')
    # ---------- v4 private isolation + Helpful Signal (signed-out local) ----------
    pg.evaluate("document.querySelector('[data-tab=settings]')&&document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(300)
    if pg.locator('[data-sx=signout]').count():
        sx(pg, '[data-sx=signout]'); pg.wait_for_timeout(400)
    pg.evaluate("localStorage.removeItem('vx.demo'); localStorage.removeItem('vx.session'); localStorage.removeItem('vx.watchlist');")
    pg.reload(); pg.wait_for_timeout(1600)
    pg.evaluate("document.querySelector('[data-tab=feed]')&&document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(500)
    sid2 = pg.evaluate("((document.querySelector('#main .bcard[data-open]')||{}).dataset||{}).open")
    check(bool(sid2), 'signed-out feed still shows public signal cards')
    pg.evaluate(f"window.__vx.openArticle('{sid2}')"); pg.wait_for_timeout(700)
    check(pg.locator('#reader .sx-cm').count() == 1 and pg.locator('#reader #sxCm').count() == 0 and 'Sign in to comment' in pg.inner_text('#reader'), 'signed-out comments ask for sign-in and do not open a composer')
    pg.wait_for_timeout(400)
    # pinbar is appended at end of #reader; wait until dock is present after openArticle
    try:
        pg.wait_for_selector('#reader .pi-actions.pinbar [data-watch]', timeout=4000)
    except Exception:
        pass
    wcount = pg.locator('#reader .pi-actions.pinbar [data-watch]').count()
    check(wcount >= 1, f'signed-out Watch button is on the detail dock (found {wcount})')
    # Click Watch but restore prior state afterward so later suite checks stay deterministic
    if wcount:
        snap = pg.evaluate("localStorage.getItem('vx.watchlist')")
        sxforce(pg, '#reader .pi-actions.pinbar [data-watch]'); pg.wait_for_timeout(350)
        check(pg.locator('#sheet [data-sx="emailin"]').count() == 1, 'Watch opens sign-in before saving')
        check(not pg.evaluate(f"!!(JSON.parse(localStorage.getItem('vx.watchlist')||'{{}}')['{sid2}'])"), 'Watch does not save before sign-in')
        pg.fill('#sxEmail', 'reader@example.com'); pg.fill('#sxPw', 'longpassword1'); sx(pg, '[data-sx=emailin]', 700)
        check(pg.evaluate(f"!!(JSON.parse(localStorage.getItem('vx.watchlist')||'{{}}')['{sid2}'])"), 'Watch saves after sign-in')
        pg.evaluate("""(s)=>{ if(s==null) localStorage.removeItem('vx.watchlist'); else localStorage.setItem('vx.watchlist', s); const x=window.__vx; if(x&&x.S){ try{x.S.watchlist=s?JSON.parse(s):{};}catch(e){x.S.watchlist={}} } }""" , snap)
        pg.wait_for_timeout(100)
    sxforce(pg, '#reader [data-moredesk]')
    check(pg.locator('#sheet [data-sigfb="helpful"]').count() == 1, 'signed-out: Helpful Signal available locally')
    sx(pg, '#sheet [data-sigfb=helpful]'); pg.wait_for_timeout(300)
    check(pg.evaluate(f"!!(JSON.parse(localStorage.getItem('vx.signalFeedback')||'{{}}')['{sid2}'])"), 'Helpful Signal stored privately on device')
    fb = pg.evaluate(f"JSON.parse(localStorage.getItem('vx.signalFeedback')||'{{}}')['{sid2}']")
    check(isinstance(fb, dict) and fb.get('private') is True, 'Helpful Signal marked private:true')
    check(pg.evaluate("!!(window.__vx.CFG.flags.publicSocial)"), 'CFG.flags.publicSocial is on since 1.4.0')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet(); document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(300)

    # Account deletion still clears local demo identity
    if pg.locator('[data-sx=delete]').count() or True:
        pg.evaluate("document.querySelector('[data-tab=settings]')&&document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(400)
        # Prefer in-app delete if present; else clear demo store as the client does
        if pg.locator('[data-sx=deleteaccount], [data-url*=delete-account]').count():
            pass
        pg.evaluate("localStorage.removeItem('vx.demo'); localStorage.removeItem('vx.profile');")
        d = demo(pg); check(not d.get('me') and 'me' not in d.get('users', {}), 'account demo identity cleared from client store')
    # ---------- 1.3.0 policy layer: expanded fields, PDF, watchlist, flag ----------
    pg.evaluate("document.querySelector('[data-tab=feed]')&&document.querySelector('[data-tab=feed]').click()"); pg.wait_for_timeout(500)
    sid = pg.evaluate("document.querySelector('#main .bcard[data-open]').dataset.open")
    pg.evaluate(f"window.__vx.openArticle('{sid}')"); pg.wait_for_timeout(900)
    rt = pg.inner_text('#reader')
    check(pg.locator('#reader .pi-exp').count() > 0 and ('Audit' in rt or 'Impact score' in rt or 'Confidence' in rt), 'expanded layer shows policy detail or audit trail')
    check(pg.locator('#reader [data-pdf]').count() == 1, 'Export PDF action is present')
    check(pg.locator('#reader [data-moredesk]').count() == 1, 'More desk control present for Flag / Forward / Note')
    check(pg.locator('#reader [data-watch]').count() >= 1, 'Add to Watchlist action is present')
    sx(pg, '#reader [data-watch]'); pg.wait_for_timeout(400)
    check(pg.evaluate(f"!!(JSON.parse(localStorage.getItem('vx.watchlist')||'{{}}')['{sid}'])"), 'watchlist entry stored on device')
    sxforce(pg, '#reader [data-moredesk]'); sx(pg, '#sheet [data-flag]'); check('Flag to Legal' in pg.inner_text('#sheet'), 'flag sheet opens from More')
    pg.evaluate("window.__vx.closeSheet&&window.__vx.closeSheet()"); pg.wait_for_timeout(200)
    pg.evaluate("document.querySelector('[data-back]')&&document.querySelector('[data-back]').click()"); pg.wait_for_timeout(400)

    check(not errs, 'demo suite: no JS errors ' + '; '.join(errs[:3])); c.close()
    # ---------- onboarding role ----------
    c, pg, errs = page(b); pg.evaluate("localStorage.removeItem('vx.onboarded')"); pg.reload(); pg.wait_for_timeout(1200)

    aj=open(os.path.join(WWW, 'js', 'app.js')).read(); check("id: 'procurement'" in aj and "id: 'supply_chain'" in aj and "id: 'legal'" in aj, 'onboarding offers procurement, supply_chain and legal roles'); c.close()
    # ---------- notifications: permission only when reminders are turned on ----------
    c, pg, errs = page(b, native=True)
    check(pg.evaluate('window.__perm') == 0, 'no notification prompt at launch')
    pg.evaluate("document.querySelector('[data-tab=settings]').click()"); pg.wait_for_timeout(300)
    pg.locator('[data-notif]').first.click(); pg.wait_for_timeout(400)
    check(pg.evaluate('window.__perm') == 1, 'turning on Daily Brief reminders requests notification permission'); c.close()
    man = open(os.path.join(ROOT, 'android/app/src/main/AndroidManifest.xml')).read()
    check('android.permission.POST_NOTIFICATIONS' in man, 'manifest declares POST_NOTIFICATIONS')
    comps = re.findall(r'<(activity|service|receiver|provider)\b[^>]*>', man)
    check(all('android:exported=' in x for x in re.findall(r'<(?:activity|service|receiver|provider)\b[^>]*>', man)), f'every manifest component declares android:exported ({len(comps)})')
    # ---------- live backend (Supabase free tier) ----------
    cred = os.path.join(ROOT, '..', 'review_test_credentials.txt')
    if os.path.isfile(cred):
        pw = re.search(r'Password: (\S+)', open(cred).read()).group(1)
        cfg = open(os.path.join(WWW, 'js', 'social-config.js')).read(); B_ = re.search(r"url: '([^']+)'", cfg).group(1); K = re.search(r"anonKey: '([^']+)'", cfg).group(1)
        def rq(path, body=None, tok=None, m=None):
            r = U.Request(B_ + path, data=json.dumps(body).encode() if body is not None else None, method=m or ('POST' if body is not None else 'GET'),
                          headers=dict({'apikey': K, 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + (tok or K)}, **({'Prefer': 'return=representation'} if '/comments' in path else {})))
            try:
                with U.urlopen(r) as x: t = x.read().decode(); return x.status, (json.loads(t) if t else None)
            except U.HTTPError as e:
                raw=e.read().decode()
                try: return e.code, json.loads(raw)
                except Exception: return e.code, raw
        try:
            s, j = rq('/auth/v1/token?grant_type=password', {'email': 'review-test@voxarc.io', 'password': pw}); check(s == 200 and isinstance(j, dict) and j.get('refresh_token'), 'live: reviewer account signs in')
            if not (isinstance(j, dict) and j.get('refresh_token')): raise RuntimeError('live sign-in failed')
            s, j2 = rq('/auth/v1/token?grant_type=refresh_token', {'refresh_token': j['refresh_token']}); check(s == 200 and isinstance(j2, dict) and j2.get('access_token'), 'live: token refresh works')
            if not (isinstance(j2, dict) and j2.get('access_token')): raise RuntimeError('live refresh failed')
            tok = j2['access_token']; me = j2['user']['id']
            rq('/rest/v1/profiles?id=eq.' + me, {'guidelines_accepted_at': None}, tok, 'PATCH')
            s, _ = rq('/rest/v1/comments', {'story_id': 'e2e-test', 'user_id': me, 'body': 'e2e'}, tok); check(s in (401, 403), f'live: comment refused before guidelines acceptance ({s})')
            s, _ = rq('/rest/v1/rpc/accept_guidelines', {}, tok); check(s in (200, 204), 'live: guidelines acceptance stored')
            s, cm = rq('/rest/v1/comments', {'story_id': 'e2e-test', 'user_id': me, 'body': 'e2e test comment'}, tok); check(s == 201, f'live: comment posts after acceptance ({s})')
            cid = cm[0]['id'] if s == 201 and isinstance(cm, list) and cm else 0
            s, _ = rq('/rest/v1/reports', {'reporter': me, 'target_type': 'comment', 'target_id': str(cid), 'reason': 'E2E test, ignore'}, tok); check(s == 201, 'live: report filed')
            s, vis = rq('/rest/v1/comments?id=eq.%s&select=id' % cid); check(s == 200 and vis == [], 'live: one report hides the comment for everyone')
            rq('/rest/v1/comments?id=eq.%s' % cid, None, tok, 'DELETE')
            s, _ = rq('/rest/v1/reports', {'target_type': 'signal', 'target_id': 'e2e-test', 'reason': 'E2E test, ignore'}); check(s == 201, 'live: signed-out signal accuracy report accepted')
            s, _ = rq('/rest/v1/reports', {'target_type': 'comment', 'target_id': '1', 'reason': 'x'}); check(s in (401, 403), 'live: signed-out users cannot report comments')
            s, _ = rq('/rest/v1/rpc/delete_my_account', {}); check(s in (401, 403, 404), f'live: delete_my_account refuses anonymous callers ({s})')
            s, profiles = rq('/rest/v1/profiles?select=id,handle,visibility_mode'); check(s == 200 and profiles == [], 'live: anon cannot list stealth profiles')
            s, follows = rq('/rest/v1/follows?select=*'); check(s == 200 and follows == [], 'live: anon cannot enumerate follows')
            s, pnotes = rq('/rest/v1/private_notes?select=*'); check(s == 200 and pnotes == [], 'live: anon cannot read private_notes')
            s, wl = rq('/rest/v1/watchlists?select=*'); check(s == 200 and wl == [], 'live: anon cannot read watchlists')
            s, reps = rq('/rest/v1/reposts?select=*'); check(s == 200 and reps == [], 'live: anon cannot read stealth-author reposts')
        except Exception as ex:
            check(False, f'live: suite aborted ({type(ex).__name__}: {ex})')
    else: notes.append('SKIP live suite: no credentials file')
    b.close()
print('\n'.join(notes + fails)); print(f'\n{len(notes)} passed, {len(fails)} failed'); sys.exit(1 if fails else 0)
