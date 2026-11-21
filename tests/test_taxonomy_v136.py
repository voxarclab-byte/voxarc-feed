#!/usr/bin/env python3
"""1.3.7 taxonomy, banner, Share Signal auth gate, followable Coming soon, Ask input."""
import os, re, json, subprocess, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_tax():
    out = subprocess.check_output(['node', '-e',
        'global.window=global; eval(require("fs").readFileSync(process.argv[1],"utf8")); process.stdout.write(JSON.stringify({groups:window.VX_TAXONOMY, rec:window.VX_TOPIC_RECOMMENDED}))',
        os.path.join(ROOT, 'www/js/taxonomy.js')])
    return json.loads(out)

class TaxonomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = load_tax()
        cls.groups = cls.data['groups']
        cls.app = open(os.path.join(ROOT, 'www/js/app.js')).read()
        cls.social = open(os.path.join(ROOT, 'www/js/social.js')).read()
        cls.html = open(os.path.join(ROOT, 'www/index.html')).read()
        cls.css = open(os.path.join(ROOT, 'www/css/app.css')).read()
        cls.styles = open(os.path.join(ROOT, 'android/app/src/main/res/values/styles.xml')).read()
        cls.styles27 = open(os.path.join(ROOT, 'android/app/src/main/res/values-v27/styles.xml')).read()

    def test_twelve_groups_with_three_to_five_subtopics(self):
        self.assertEqual(len(self.groups), 12)
        ids = [g['id'] for g in self.groups]
        self.assertEqual(len(ids), len(set(ids)))
        for g in self.groups:
            subs = g['subs']
            self.assertGreaterEqual(len(subs), 3, g['id'])
            self.assertLessEqual(len(subs), 5, g['id'])
            self.assertEqual(len(subs), len({s['id'] for s in subs}))
            for s in subs:
                self.assertTrue(s['id'].startswith(g['id'] + '-'), s['id'])
                self.assertTrue(s['label'].strip())

    def test_only_sourced_desks_are_active(self):
        active = sorted(g['id'] for g in self.groups if g['status'] == 'active')
        coming = sorted(g['id'] for g in self.groups if g['status'] == 'coming')
        self.assertEqual(active, ['ai-governance', 'arctic-security', 'critical-minerals'])
        self.assertEqual(len(coming), 9)
        for g in self.groups:
            self.assertIn(g['status'], ('active', 'coming'))

    def test_aliases_preserve_old_ids(self):
        by = {g['id']: g for g in self.groups}
        self.assertIn('arctic', by['arctic-security']['aliases'])
        self.assertIn('ai', by['ai-governance']['aliases'])
        self.assertIn('minerals', by['critical-minerals']['aliases'])
        self.assertIn("id === 'geo') return 'geo'", self.app)
        self.assertIn('Saved desk from the previous catalog', self.app)

    def test_recommended_is_three_to_five_active(self):
        rec = self.data['rec']
        self.assertGreaterEqual(len(rec), 3)
        self.assertLessEqual(len(rec), 5)
        active = {g['id'] for g in self.groups if g['status'] == 'active'}
        self.assertTrue(set(rec) <= active)

    def test_banner_and_single_share_signal(self):
        self.assertIn('id="feedBanner"', self.html)
        self.assertIn('>Voxarc Feed</div>', self.html)
        self.assertIn('Share Signal', self.app)
        self.assertIn('function shareSignalSheet', self.app)
        self.assertIn('Team Desk', self.app)
        self.assertIn('Private Desk', self.app)
        self.assertIn('Stealth is on by default. Choose Public to post comments', self.app)
        self.assertNotIn('linkedin.com', self.app.lower())
        self.assertNotIn('twitter.com', self.app.lower())
        self.assertNotRegex(self.app, r'data-share="[^"]+"[^>]*>\s*(X|Facebook|LinkedIn|WhatsApp)')
        self.assertIn('.bcard .arow.social{display:none}', self.css)

    def test_android_theme_has_no_action_bar(self):
        self.assertIn('Theme.AppCompat.DayNight.NoActionBar', self.styles)
        self.assertIn('parent="Theme.AppCompat.DayNight.NoActionBar"', self.styles)
        self.assertIn('name="AppTheme" parent="Theme.AppCompat.DayNight.NoActionBar"', self.styles)
        self.assertNotIn('DarkActionBar', self.styles)
        # API 27+ overlay must keep NoActionBar parent (was the double-banner bug)
        self.assertIn('parent="Theme.AppCompat.DayNight.NoActionBar"', self.styles27)
        self.assertIn('windowActionBar">false', self.styles27)
        self.assertIn('windowNoTitle">true', self.styles27)

    def test_coming_soon_topics_are_followable(self):
        # canonId returns any taxonomy group, not only active
        self.assertIn('return g ? g.id : null', self.app)
        self.assertNotIn("return g && g.status === 'active' ? g.id : null", self.app)
        # Onboarding renders selectable cards for every group (no disabled soon div)
        self.assertNotIn('ob-opt soon', self.app)
        self.assertIn("including Coming soon topics", self.app)
        # Manage topics always shows a switch
        self.assertIn('Coming soon topics can be followed', self.app)
        self.assertIn("data-follow=\"' + g.id + '\"", self.app)
        # Empty desk copy
        self.assertIn('Coverage for this topic is coming soon', self.app)
        # No hard block toast for coming topics
        self.assertNotIn('Coming soon. This topic is not live coverage.', self.app)

    def test_share_signal_requires_account(self):
        self.assertIn('function requireAuth', self.social)
        self.assertIn('requireAuth: requireAuth', self.social)
        self.assertIn("Sign in or create a free account to share a signal", self.app)
        self.assertIn('window.VXSocial.requireAuth', self.app)
        self.assertIn("!window.VXSocial.user()", self.app)
        self.assertIn('pendingAfterAuth', self.social)
        # Reading stays free: watch/follow desk does not require auth in share path only
        self.assertIn('Reading stays free without an account', self.app)

    def test_ask_input_is_editable_and_submittable(self):
        self.assertIn('id="askQ"', self.app)
        self.assertIn('data-asksend', self.app)
        self.assertIn('function submitAsk', self.app)
        self.assertIn("e.target.id === 'askQ'", self.app)
        # Resize must not re-render while an input is focused (Android keyboard bug)
        self.assertIn("ae.tagName === 'INPUT'", self.app)
        self.assertIn('opens the keyboard via resize', self.app)
        # Suggestion chips use gutter
        self.assertIn('.sugg,.ask-sugg', self.css)
        self.assertIn('var(--gutter)', self.css[self.css.find('.sugg,.ask-sugg'):self.css.find('.sugg,.ask-sugg')+120])
        self.assertIn('pointer-events:none', self.css)

    def test_coming_soon_is_not_blocking_copy(self):
        self.assertIn('Manage topics', self.app)
        self.assertIn('homeChipsHTML', self.app)
        self.assertNotIn("label: 'All' }", self.app)

    def test_versions(self):
        gradle = open(os.path.join(ROOT, 'android/app/build.gradle')).read()
        pbx = open(os.path.join(ROOT, 'ios/App/App.xcodeproj/project.pbxproj')).read()
        cm = open(os.path.join(ROOT, 'codemagic.yaml')).read()
        self.assertIn('versionCode 27', gradle)
        self.assertIn('versionName "1.6.1"', gradle)
        self.assertNotIn('versionCode 26', gradle)
        self.assertNotIn('versionName "1.6.0"', gradle)
        self.assertNotIn('versionCode 25', gradle)
        self.assertNotIn('versionName "1.5.1"', gradle)
        self.assertNotIn('versionCode 24', gradle)
        self.assertNotIn('versionName "1.5.0"', gradle)
        self.assertNotIn('versionCode 23', gradle)
        self.assertNotIn('versionName "1.4.1"', gradle)
        self.assertNotIn('versionCode 22', gradle)
        self.assertNotIn('versionName "1.4.0"', gradle)
        self.assertNotIn('versionCode 18', gradle)
        self.assertNotIn('versionName "1.3.6"', gradle)
        self.assertNotIn('versionCode 17', gradle)
        self.assertNotIn('versionName "1.3.5"', gradle)
        self.assertIn('MARKETING_VERSION = 1.6.2;', pbx)
        self.assertIn('CURRENT_PROJECT_VERSION = 32;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 31;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 30;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.6.1;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 23;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.6.0;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 22;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.5.1;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 21;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.5.0;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.4.1;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.4.0;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 20;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 19;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 18;', pbx)
        self.assertNotIn('MARKETING_VERSION = 1.3.6;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 14;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 13;', pbx)
        self.assertIn('FLOOR=32', cm)
        self.assertNotIn('FLOOR=31', cm)
        self.assertNotIn('FLOOR=30', cm)
        self.assertNotIn('FLOOR=23', cm)
        self.assertNotIn('FLOOR=22', cm)
        self.assertNotIn('FLOOR=21', cm)
        self.assertRegex(self.app, r"version:\s*'1\.6\.2'")
        self.assertIn('Your AI Assistant.', self.app)
        self.assertNotIn('Your AI intelligence assistant.', self.app)
        self.assertIn('function openInApp', self.app)

    def test_full_cards_not_stripped_by_dense(self):
        # Dense must not hide Checked / summary / anchors / cues / bookmark
        self.assertNotIn("bcard pi dense\" data-open", self.app)  # old stripped template marker
        self.assertIn('always render the full card', self.app)
        self.assertIn('cardFull138', self.app)
        self.assertIn('pi-checked', self.app)
        self.assertIn('anchorsHTML(i)', self.app)

    def test_no_new_fetch_and_for_you_string_kept(self):
        self.assertIn("{ id: 'all', label: 'For you'", self.app)
        self.assertEqual(len(re.findall(r'\bfetch\(', self.app)), 4)

if __name__ == '__main__':
    unittest.main(verbosity=1)
