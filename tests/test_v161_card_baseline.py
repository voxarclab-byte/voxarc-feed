"""1.6.1 keeps the 1.5.1 account gates and adds Save plus Share Signal on list cards."""
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = '6b34e3d'


def git_show(path):
    return subprocess.check_output(['git', 'show', '%s:%s' % (BASE, path)], cwd=ROOT, text=True)


def between(src, start, end):
    i = src.find(start)
    if i < 0:
        return ''
    j = src.find(end, i + len(start))
    return src[i:j if j > i else None]


class CardBaseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = open(os.path.join(ROOT, 'www/js/app.js'), encoding='utf-8').read()
        cls.base = git_show('www/js/app.js')
        cls.native = open(os.path.join(ROOT, 'www/js/native16.js'), encoding='utf-8').read()

    def test_list_cards_have_save_and_share_signal(self):
        mark = between(self.app, 'function saveMarkHTML(i)', 'function shareRowHTML')
        self.assertIn('aria-label="Save signal"', mark)
        self.assertIn('class="bm save-ico', mark)
        self.assertNotIn('<span>Save', mark)
        self.assertNotIn('Repost', mark)
        share = between(self.app, 'function shareSignalBtn(i)', 'function saveMarkHTML')
        self.assertIn('<span>Share Signal</span>', share)
        top = between(self.app, 'function topTodayHTML()', 'function topicsGridHTML')
        pi = between(self.app, 'function piCardHTML(i, tier)', 'function critCardHTML')
        plain = between(self.app, 'function cardHTML(i, hero, n)', 'var HZ_SHORT')
        for block, name in ((top, 'top'), (pi, 'pi'), (plain, 'plain')):
            self.assertIn('saveMarkHTML(i)', block, name)
            self.assertIn('shareRowHTML(i)', block, name)
        self.assertNotIn('card-acts', self.app)
        self.assertNotIn('cardActsHTML', self.app)
        self.assertIn("h += '<div class=\"pi-tools detail\">' + shareSignalBtn(i) + '</div>';", self.app)
        self.assertIn('<h3>Share Signal</h3>', self.app)
        self.assertIn('>Team Desk</button>', self.app)
        self.assertIn('>Private Desk</button>', self.app)
        self.assertIn('>Share outside the app</button>', self.app)
        self.assertNotIn('<h3>Repost', self.app)
        self.assertNotIn('>Repost<', self.app)

    def test_share_requires_an_account_and_save_is_local(self):
        share = "requireAuth('Sign in or create a free account to share a signal. Reading stays free without an account.', function () { shareSignalSheet(id); })"
        self.assertIn(share, self.app)
        self.assertIn(share, self.base)
        watch = between(self.app, 'function toggleWatch(id)', 'function hashCode')
        save = between(self.app, 'function toggleSave(id)', 'function refreshReader')
        self.assertNotIn('needAccount', watch)
        self.assertNotIn('needAccount', save)
        self.assertIn('saveWatch()', watch)
        self.assertIn("store.set('vx.saved', S.saved)", watch)
        self.assertIn("toast('Added to Watchlist')", watch)
        self.assertIn("'Saved on this device'", save)
        # 1.5.1 gated the same buttons. 1.6.2 keeps the copy on the device without an account.
        self.assertIn("needAccount('Sign in or create a free account to save this signal. Reading stays free without an account.'", self.base)

    def test_home_banner_does_not_replace_the_desk(self):
        self.assertNotIn('n16banner', self.native)
        self.assertNotIn("insertBefore(bar, main.firstChild)", self.native)
        # The features stay reachable from Settings, without taking over the home list.
        self.assertIn('On this device', self.native)
        self.assertIn("S.setView === 'n16'", self.app)


if __name__ == '__main__':
    unittest.main()
