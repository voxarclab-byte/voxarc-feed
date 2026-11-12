#!/usr/bin/env python3
"""1.4.1: users can follow and pin any number of topics, from 1 to all 13. 3 to 5 is a suggestion only."""
import os, sys, mimetypes, unittest
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WWW = os.path.join(ROOT, 'www')
CHROME = '/workspace/pw/browsers/chromium-1248/chrome-linux64/chrome'
ORIGIN = 'https://app.local/'
OUT = os.environ.get('V141_SHOT_DIR', '/workspace/voxarc/app_v141')
G = 'https://voxarclab-byte.github.io/voxarc-feed-web'
DEMO_CFG = "window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false,deleteUrl:'%s/delete-account.html',guidelinesUrl:'%s/community-guidelines.html'};" % (G, G)

COMING = [
    'ai-investment-infrastructure', 'energy-power', 'trade-sanctions',
    'strategic-supply-chains', 'defense-technology', 'semiconductors',
    'economic-security', 'cyber-digital-sovereignty', 'space-satellites',
]
LIVE = ['arctic-security', 'ai-governance', 'critical-minerals']
ALL13 = LIVE + COMING + ['geo']


class StaticChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = open(os.path.join(ROOT, 'www/js/app.js')).read()
        cls.css = open(os.path.join(ROOT, 'www/css/app.css')).read()

    def test_no_hard_caps(self):
        self.assertNotIn('Choose up to 5 topics', self.app)
        self.assertNotIn('Home shows up to 5 topics', self.app)
        self.assertNotIn('Choose 3 to 5 topics', self.app)
        self.assertNotIn('usually 3 to 5', self.app)
        self.assertNotIn('length >= 5', self.app)
        self.assertNotRegex(self.app, r'topics.*length\s*>=\s*5')
        self.assertNotRegex(self.app, r'follow\.length\s*>=\s*5')

    def test_suggestion_copy_is_soft(self):
        self.assertIn('Choose the topics you want to follow', self.app)
        self.assertIn('Most people start with 3 to 5', self.app)
        self.assertIn('you can pin any or all of them', self.app)
        self.assertIn('You can follow any or all of them', self.app)

    def test_coming_soon_chips_and_pin_all(self):
        self.assertIn('chip-soon', self.app)
        self.assertIn('Coming soon</em>', self.app)
        self.assertIn('data-followevery', self.app)
        self.assertIn('Pin all ', self.app)
        self.assertIn('function catalogIds()', self.app)
        self.assertIn('.chip-soon', self.css)
        self.assertIn('id="feedBanner"', open(os.path.join(ROOT, 'www/index.html')).read())


    def test_topic_status_follows_the_feed(self):
        self.assertIn('function syncTopicStatus()', self.app)
        self.assertGreaterEqual(self.app.count('syncTopicStatus();'), 2)
        self.assertIn('g.liveFromFeed', self.app)
        tax = open(os.path.join(ROOT, 'www/js/taxonomy.js')).read()
        self.assertIn('syncTopicStatus()', tax)

    def test_min_one_still_required(self):
        self.assertIn("toast('Follow at least one topic')", self.app)
        self.assertIn('Choose at least one', self.app)


def serve(route):
    url = route.request.url
    if url.startswith(ORIGIN):
        path = url[len(ORIGIN):].split('?')[0] or 'index.html'
        if path == 'js/social-config.js':
            return route.fulfill(status=200, body=DEMO_CFG, content_type='application/javascript')
        fp = os.path.join(WWW, path)
        if os.path.isfile(fp):
            return route.fulfill(status=200, body=open(fp, 'rb').read(), content_type=mimetypes.guess_type(fp)[0] or 'application/octet-stream')
        return route.fulfill(status=404, body='')
    return route.abort('failed')


def check(cond, msg, fails, notes):
    (notes if cond else fails).append(('PASS ' if cond else 'FAIL ') + msg)


def ui_main():
    os.makedirs(OUT, exist_ok=True)
    fails, notes = [], []
    b = pg = None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
            c = b.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
            c.route('**/*', serve)
            pg = c.new_page()
            # 1.5.1 shows an optional welcome before topic onboarding. This test covers topics, so the welcome is already dismissed.
            pg.add_init_script("localStorage.setItem('vx.acctWelcome', JSON.stringify({choice:'skip', t:1, v:1}));")
            pg.goto(ORIGIN + 'index.html')
            pg.wait_for_timeout(1600)

            if pg.locator('[data-obnext]').count():
                pg.click('[data-obnext]')
                pg.wait_for_timeout(500)
            check(pg.locator('#ob-h').count() == 1, 'Onboarding topic heading present', fails, notes)
            heading = pg.inner_text('#ob-h') if pg.locator('#ob-h').count() else ''
            sub = pg.inner_text('.ob-sub') if pg.locator('.ob-sub').count() else ''
            check('Choose the topics you want to follow' in heading, f'Onboarding title is uncapped ({heading!r})', fails, notes)
            check('Most people start with 3 to 5' in sub, 'Onboarding suggests 3 to 5 without enforcing it', fails, notes)
            check(pg.locator('#onboard [data-ob="topics"]').count() == 13, 'Onboarding lists all 13 topics', fails, notes)

            for tid in ALL13:
                btn = pg.locator(f'#onboard [data-ob="topics"][data-v="{tid}"]')
                check(btn.count() == 1, f'Onboarding offers {tid}', fails, notes)
                if btn.count() and btn.get_attribute('aria-pressed') != 'true':
                    btn.click()
                    pg.wait_for_timeout(80)
                if btn.count():
                    check(btn.get_attribute('aria-pressed') == 'true', f'{tid} is selected', fails, notes)

            check(pg.locator('#onboard [data-ob="topics"][data-v="energy-power"]').inner_text().find('Coming soon') >= 0,
                  'Onboarding keeps Coming soon tag on a selected topic', fails, notes)
            cta = pg.inner_text('#onboard [data-obdone]') if pg.locator('#onboard [data-obdone]').count() else ''
            check('Follow 13 topics' in cta, f'CTA counts all 13 ({cta!r})', fails, notes)
            banners = pg.evaluate("() => document.querySelectorAll('#feedBanner').length")
            check(banners == 1, f'Exactly one Voxarc Feed banner on onboarding ({banners})', fails, notes)
            pg.evaluate("() => { const b=document.querySelector('#onboard .ob-body'); if (b) b.scrollTop=0; }")
            pg.wait_for_timeout(200)
            pg.screenshot(path=os.path.join(OUT, 'onboard_all13_390.png'), full_page=True)

            toast = pg.inner_text('#toast') if pg.locator('#toast').count() else ''
            check('up to 5' not in toast.lower(), f'No 5-topic cap toast ({toast!r})', fails, notes)

            pg.click('#onboard [data-obdone]')
            pg.wait_for_timeout(1800)
            pg.wait_for_timeout(800)
            follow = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
            check(len(follow) == 13, f'All 13 topics stored after onboarding ({follow})', fails, notes)
            check(sorted(follow) == sorted(ALL13), f'Stored follow list is the full catalog ({follow})', fails, notes)

            chips = pg.evaluate("""() => [...document.querySelectorAll('#main .chips [data-topic]')].map(e => ({
              id: e.getAttribute('data-topic'), text: e.innerText.trim(), soon: !!e.querySelector('.chip-soon')
            }))""")
            ids = [c['id'] for c in chips]
            check(ids[:1] == ['all'], 'Home chip row starts with Overview', fails, notes)
            check(len(ids) == 14, f'Home shows Overview plus all 13 pinned topics ({len(ids)})', fails, notes)
            soon_ids = {c['id'] for c in chips if c['soon']}
            check(soon_ids == set(COMING), f'Coming soon tags on coming desks only ({soon_ids})', fails, notes)
            overflow = pg.evaluate("""() => {
              const c = document.querySelector('#main .chips');
              if (!c) return null;
              return { scrollWidth: c.scrollWidth, clientWidth: c.clientWidth };
            }""")
            check(overflow and overflow['scrollWidth'] > overflow['clientWidth'], f'Home chip row scrolls when all 13 are pinned ({overflow})', fails, notes)
            banners = pg.evaluate("() => document.querySelectorAll('#feedBanner').length")
            check(banners == 1, 'Orange Voxarc Feed banner on home', fails, notes)
            check(pg.locator('#main .bcard, #main .pi, #main .card').count() >= 1, 'Home still renders full signal cards under the chip row', fails, notes)
            pg.screenshot(path=os.path.join(OUT, 'home_all13_390.png'), full_page=False)

            pg.click('[data-topic="energy-power"]')
            pg.wait_for_timeout(400)
            desk = pg.inner_text('#main')
            check('coming soon' in desk.lower(), 'Pinned Coming soon desk shows coverage-coming-soon note', fails, notes)

            pg.click('#tabbar [data-tab="feed"]')
            pg.wait_for_timeout(250)
            if pg.locator('[data-managetopics]').count():
                pg.locator('[data-managetopics]').first.click()
                pg.wait_for_timeout(500)
            else:
                pg.click('#topbar [data-tab="settings"]')
                pg.wait_for_timeout(400)
                if pg.locator('[data-settopics]').count():
                    pg.click('[data-settopics]')
                    pg.wait_for_timeout(500)
            page = pg.inner_text('#main')
            check('Manage topics' in page, 'Manage topics screen opened', fails, notes)
            check('Most people start with 3 to 5' in page, 'Manage topics keeps 3 to 5 as a suggestion', fails, notes)
            check('usually 3 to 5' not in page, 'Manage topics no longer says usually 3 to 5 as a cap', fails, notes)
            check('13 pinned' in page, 'Manage topics counts 13 pinned', fails, notes)
            check(pg.locator('[data-followevery]').count() == 1, 'Pin all 13 topics action is present', fails, notes)
            on = pg.evaluate("() => [...document.querySelectorAll('#main [data-follow]')].filter(e => e.getAttribute('aria-checked')==='true').map(e => e.getAttribute('data-follow'))")
            check(len(on) == 13, f'All 13 switches are on ({on})', fails, notes)
            pg.evaluate("() => { const m=document.querySelector('#main'); if (m) m.scrollTop=0; }")
            pg.wait_for_timeout(150)
            pg.screenshot(path=os.path.join(OUT, 'manage_topics_all13_390.png'), full_page=False)

            el = pg.locator('[data-follow="semiconductors"]')
            el.click()
            pg.wait_for_timeout(300)
            fol = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
            check(len(fol) == 12 and 'semiconductors' not in fol, f'Can unpin a coming topic ({len(fol)})', fails, notes)
            el.click()
            pg.wait_for_timeout(300)
            fol = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
            check(len(fol) == 13 and 'semiconductors' in fol, 'Can re-pin a coming topic with 12 already pinned', fails, notes)
            toast = pg.inner_text('#toast') if pg.locator('#toast').count() else ''
            check('up to 5' not in toast.lower(), f'Re-pin does not hit a cap toast ({toast!r})', fails, notes)

            pg.click('[data-followevery]')
            pg.wait_for_timeout(300)
            remaining = pg.evaluate("() => (window.__vx.S.follow || []).slice()")
            for tid in remaining[1:]:
                pg.locator(f'[data-follow="{tid}"]').click()
                pg.wait_for_timeout(60)
            fol = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
            check(len(fol) == 1, f'Can reduce follows to 1 ({fol})', fails, notes)
            last = fol[0]
            pg.locator(f'[data-follow="{last}"]').click()
            pg.wait_for_timeout(250)
            fol2 = pg.evaluate("() => (window.__vx && window.__vx.S.follow) || []")
            toast = pg.inner_text('#toast') if pg.locator('#toast').count() else ''
            check(len(fol2) == 1 and 'at least one' in toast.lower(), 'Last followed topic cannot be turned off', fails, notes)
            b.close()
    except Exception as e:
        fails.append('FAIL UI exception: ' + repr(e))
        try:
            if pg:
                pg.screenshot(path=os.path.join(OUT, 'debug_exception_390.png'), full_page=False)
        except Exception:
            pass
        try:
            if b:
                b.close()
        except Exception:
            pass
    print('\n'.join(notes + fails))
    print(f'UI RESULT {len(fails)} failed, {len(notes)} passed')
    return 1 if fails else 0


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(StaticChecks)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    ui_rc = ui_main()
    sys.exit(0 if result.wasSuccessful() and ui_rc == 0 else 1)
