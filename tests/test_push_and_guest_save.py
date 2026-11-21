"""Topic alerts register only after opt-in. Saves and notes work with no account."""
import json
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SELECT = os.path.join(ROOT, 'supabase/functions/notify-topics/select.mjs')


class PushSelection(unittest.TestCase):
    def test_only_new_high_signals_in_followed_desks(self):
        script = (
            "import { pendingAlerts, isHigh } from %s;\n"
            "const items = [\n"
            "  { id: 'a', title: 'High minerals', topics: ['minerals'], signal: { importance: 'high' } },\n"
            "  { id: 'b', title: 'Low minerals', topics: ['minerals'], signal: { importance: 'low' } },\n"
            "  { id: 'c', title: 'High arctic', topics: ['arctic'], signal: { importance: 'high' } },\n"
            "  { id: 'a', title: 'dup', topics: ['minerals'], signal: { importance: 'high' } }\n"
            "];\n"
            "const devices = [{ device_id: 'vx-device-00000001', token: 'tok', platform: 'ios', topics: ['minerals'] }];\n"
            "const sent = [{ device_id: 'vx-device-00000001', signal_id: 'old' }];\n"
            "const rows = pendingAlerts(items, devices, sent);\n"
            "if (!isHigh(items[0]) || isHigh(items[1])) process.exit(2);\n"
            "if (rows.length !== 1 || rows[0].signal_id !== 'a' || rows[0].title !== 'High minerals') process.exit(3);\n"
            "process.stdout.write('ok');\n"
        ) % json.dumps(SELECT)
        out = subprocess.check_output(['node', '--input-type=module', '-e', script], text=True)
        self.assertEqual(out.strip(), 'ok')

    def test_function_reads_secrets_and_does_not_embed_a_key(self):
        src = open(os.path.join(ROOT, 'supabase/functions/notify-topics/index.ts'), encoding='utf-8').read()
        self.assertIn('Deno.env.get("APNS_KEY_P8")', src)
        self.assertIn('Deno.env.get("FCM_SERVICE_ACCOUNT")', src)
        self.assertNotIn('BEGIN PRIVATE KEY', src)
        self.assertNotIn('BEGIN EC PRIVATE KEY', src)
        pbx = open(os.path.join(ROOT, 'ios/App/App.xcodeproj/project.pbxproj'), encoding='utf-8').read()
        self.assertNotIn('aps-environment', pbx)
        self.assertNotIn('CODE_SIGN_ENTITLEMENTS', pbx)
        self.assertFalse(os.path.exists(os.path.join(ROOT, 'ios/App/App/App.entitlements')))
        sql = open(os.path.join(ROOT, 'supabase/migrations/20261121_device_tokens.sql'), encoding='utf-8').read()
        self.assertIn('enable row level security', sql)
        self.assertIn('grant execute on function public.register_device', sql)


class GuestSaveFlow(unittest.TestCase):
    def test_save_note_merge_and_alert_opt_in(self):
        from playwright.sync_api import sync_playwright
        demo = (
            "window.VX_SUPABASE={url:'YOUR-URL',anonKey:'YOUR-KEY',googleEnabled:false,"
            "deleteUrl:'https://voxarclab-byte.github.io/voxarc-feed-web/delete-account.html',"
            "guidelinesUrl:'https://voxarclab-byte.github.io/voxarc-feed-web/community-guidelines.html'};"
        )
        with sync_playwright() as p:
            b = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox', '--disable-dev-shm-usage'])
            ctx = b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            ctx.add_init_script("try{sessionStorage.setItem('vx.introPlayed','1')}catch(e){}; localStorage.setItem('vx.onboarded', JSON.stringify({t:1,v:1})); window.__pushCalls=[];")
            pg = ctx.new_page()
            pg.route('**/social-config.js', lambda route: route.fulfill(status=200, body=demo, content_type='application/javascript'))
            pg.goto('http://127.0.0.1:8765/index.html', wait_until='domcontentloaded')
            pg.wait_for_timeout(1200)
            pg.evaluate("""() => {
              window.__pushCalls = [];
              const plug = {
                requestPermissions: () => { window.__pushCalls.push('request'); return Promise.resolve({ receive: 'granted' }); },
                register: () => { window.__pushCalls.push('register'); return Promise.resolve(); },
                addListener: (name, fn) => { window.__pushCalls.push('listen:' + name); if (name === 'registration') setTimeout(() => fn({ value: 'device-token-demo' }), 0); return Promise.resolve(); }
              };
              window.Capacitor = window.Capacitor || {};
              window.Capacitor.Plugins = window.Capacitor.Plugins || {};
              window.Capacitor.Plugins.PushNotifications = plug;
              window.Capacitor.isNativePlatform = () => true;
              window.Capacitor.getPlatform = () => 'ios';
            }""")
            self.assertEqual(pg.evaluate('window.__pushCalls.slice()'), [])
            sid = 'fr-2026-21462'
            pg.evaluate("(id) => window.__vx.openArticle(id)", sid)
            pg.wait_for_selector('#reader .save-pill')
            pg.locator('#reader .save-pill').click()
            pg.wait_for_timeout(300)
            saved = pg.evaluate("(id) => !!(JSON.parse(localStorage.getItem('vx.watchlist')||'{}')[id])", sid)
            self.assertTrue(saved)
            self.assertEqual(pg.locator('#sheet [data-sx="emailin"]').count(), 0)
            pg.screenshot(path='/opt/cursor/artifacts/saved_while_signed_out.png')
            pg.evaluate("""(id) => {
              const b = document.createElement('button');
              b.setAttribute('data-privnote', id);
              document.body.appendChild(b);
              b.click();
            }""", sid)
            pg.fill('#privNote', 'Offline note for this signal')
            pg.locator('[data-notesave]').click()
            pg.wait_for_timeout(300)
            note = pg.evaluate("(id) => (JSON.parse(localStorage.getItem('vx.privateNotes')||'{}')[id]||{}).body", sid)
            self.assertEqual(note, 'Offline note for this signal')
            pg.evaluate("document.querySelector('[data-tab=settings]').click()")
            pg.wait_for_timeout(300)
            pg.locator('[data-n16="open"]').click()
            pg.wait_for_timeout(200)
            pg.locator('[data-n16="open"][data-view="push"]').click()
            pg.wait_for_timeout(200)
            self.assertIn('Topic alerts', pg.locator('h2').inner_text())
            pg.screenshot(path='/opt/cursor/artifacts/topic_alerts_opt_in.png')
            pg.locator('[data-n16="alerts"]').click()
            pg.wait_for_timeout(400)
            calls = pg.evaluate('window.__pushCalls.slice()')
            self.assertEqual(calls, [])
            self.assertIn('This device posts a notification', pg.locator('body').inner_text())
            pg.locator('[data-n16="back"]').click()
            pg.wait_for_timeout(200)
            pg.locator('[data-sx="signin"]').click()
            pg.wait_for_timeout(200)
            pg.fill('#sxName', 'Local Reader')
            pg.fill('#sxEmail', 'local-reader@example.com')
            pg.fill('#sxPw', 'longpassword1')
            pg.check('#sxGl')
            pg.locator('[data-sx="emailup"]').click()
            pg.wait_for_timeout(600)
            self.assertIn('Keep saves from this device', pg.locator('#sheet').inner_text())
            pg.screenshot(path='/opt/cursor/artifacts/save_merge_offer.png')
            pg.locator('[data-sx="mergelocal"]').click()
            pg.wait_for_timeout(400)
            demo_notes = pg.evaluate("JSON.parse(localStorage.getItem('vx.demo')||'{}').notes || []")
            self.assertTrue(any(n.get('story_id') == sid for n in demo_notes))
            pg.evaluate("document.querySelector('[data-tab=settings]').click()")
            pg.wait_for_timeout(300)
            pg.evaluate("document.querySelector('[data-sx=signout]') && document.querySelector('[data-sx=signout]').click()")
            pg.wait_for_timeout(400)
            still = pg.evaluate("(id) => ({w: !!(JSON.parse(localStorage.getItem('vx.watchlist')||'{}')[id]), n: (JSON.parse(localStorage.getItem('vx.privateNotes')||'{}')[id]||{}).body})", sid)
            self.assertTrue(still['w'])
            self.assertEqual(still['n'], 'Offline note for this signal')
            b.close()


if __name__ == '__main__':
    unittest.main()
