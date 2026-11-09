#!/usr/bin/env python3
"""1.3.6 taxonomy, coverage gate, orange banner and single Share Signal."""
import os, re, json, subprocess, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def load_tax():
    js = open(os.path.join(ROOT, 'www/js/taxonomy.js')).read()
    out = subprocess.check_output(['node', '-e',
        'global.window=global; eval(require("fs").readFileSync(process.argv[1],"utf8")); process.stdout.write(JSON.stringify({groups:window.VX_TAXONOMY, rec:window.VX_TOPIC_RECOMMENDED}))',
        os.path.join(ROOT, 'www/js/taxonomy.js')])
    return json.loads(out), js

class TaxonomyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.src = load_tax()
        cls.groups = cls.data['groups']
        cls.app = open(os.path.join(ROOT, 'www/js/app.js')).read()
        cls.html = open(os.path.join(ROOT, 'www/index.html')).read()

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
        self.assertIn('Public, not available in this build', self.app)
        self.assertNotIn('linkedin.com', self.app.lower())
        self.assertNotIn('twitter.com', self.app.lower())
        self.assertNotRegex(self.app, r'data-share="[^"]+"[^>]*>\s*(X|Facebook|LinkedIn|WhatsApp)')
        # The crowded social row stays hidden if the class is still present.
        css = open(os.path.join(ROOT, 'www/css/app.css')).read()
        self.assertIn('.bcard .arow.social{display:none}', css)

    def test_coming_soon_is_not_followable_copy(self):
        self.assertIn('Coming soon. Not live coverage.', self.app)
        self.assertIn('Coming soon. This topic is not live coverage.', self.app)
        self.assertIn('Manage topics', self.app)
        self.assertIn('homeChipsHTML', self.app)
        self.assertNotIn("label: 'All' }", self.app)

    def test_versions(self):
        gradle = open(os.path.join(ROOT, 'android/app/build.gradle')).read()
        pbx = open(os.path.join(ROOT, 'ios/App/App.xcodeproj/project.pbxproj')).read()
        self.assertIn('versionCode 18', gradle)
        self.assertIn('versionName "1.3.6"', gradle)
        self.assertNotIn('versionCode 17', gradle)
        self.assertNotIn('versionName "1.3.5"', gradle)
        self.assertIn('MARKETING_VERSION = 1.3.6;', pbx)
        self.assertIn('CURRENT_PROJECT_VERSION = 14;', pbx)
        self.assertNotIn('CURRENT_PROJECT_VERSION = 13;', pbx)
        self.assertRegex(self.app, r"version:\s*'1\.3\.6'")

    def test_no_new_fetch_and_for_you_string_kept(self):
        self.assertIn("{ id: 'all', label: 'For you'", self.app)
        self.assertEqual(len(re.findall(r'\bfetch\(', self.app)), 4)

if __name__ == '__main__':
    unittest.main(verbosity=1)
