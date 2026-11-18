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
        acts = between(self.app, 'function cardActsHTML(i)', 'function actRowHTML')
        self.assertIn("on ? 'Saved' : 'Save'", acts)
        self.assertIn('<span>Share Signal</span>', acts)
        self.assertIn('data-watch=', acts)
        self.assertIn('data-sharesignal=', acts)
        self.assertNotIn('Repost', acts)
        # Home Top Signals, the signals list, and other list cards all use that row.
        top = between(self.app, 'function topTodayHTML()', 'function topicsGridHTML')
        pi = between(self.app, 'function piCardHTML(i, tier)', 'function critCardHTML')
        plain = between(self.app, 'function cardHTML(i, hero, n)', 'var HZ_SHORT')
        for block, name in ((top, 'top'), (pi, 'pi'), (plain, 'plain')):
            self.assertIn('cardActsHTML(i)', block, name)
        # Detail keeps the existing Share Signal control and the sheet title.
        self.assertIn("h += '<div class=\"pi-tools detail\">' + shareSignalBtn(i) + '</div>';", self.app)
        self.assertIn('<span>Share Signal</span>', between(self.app, 'function shareSignalBtn(i)', 'function watchBtn'))
        self.assertIn('<h3>Share Signal</h3>', self.app)
        self.assertIn('>Team Desk</button>', self.app)
        self.assertIn('>Private Desk</button>', self.app)
        self.assertIn('>Share outside the app</button>', self.app)
        self.assertNotIn('<h3>Repost', self.app)
        self.assertNotIn('>Repost<', self.app)

    def test_save_and_share_still_require_an_account(self):
        for snippet in (
            "needAccount('Sign in or create a free account to save this signal. Reading stays free without an account.'",
            "needAccount('Sign in or create a free account to bookmark this signal. Reading stays free without an account.'",
            "requireAuth('Sign in or create a free account to share a signal. Reading stays free without an account.', function () { shareSignalSheet(id); })",
            "toast('Added to Watchlist')",
            "toast(k >= 0 ? 'Removed from Saved' : 'Saved to your account')",
        ):
            self.assertIn(snippet, self.app)
            self.assertIn(snippet, self.base)
        self.assertNotIn('Guests save on this device', self.app)
        self.assertNotIn('Saved on this device', self.app)

    def test_home_banner_does_not_replace_the_desk(self):
        self.assertNotIn('n16banner', self.native)
        self.assertNotIn("insertBefore(bar, main.firstChild)", self.native)
        # The features stay reachable from Settings, without taking over the home list.
        self.assertIn('On this device', self.native)
        self.assertIn("S.setView === 'n16'", self.app)


if __name__ == '__main__':
    unittest.main()
