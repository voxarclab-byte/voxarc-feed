"""1.6.1 must keep the 1.5.1 card, detail, save, and share controls.

The eleven on-device features are additive. They must not replace the
Share Signal row, the Watchlist bookmark, or the account gate.
"""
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

    def test_card_and_detail_controls_match_151(self):
        for name, end in (
            ('function shareSignalBtn(i)', 'function watchBtn'),
            ('function watchBtn(i)', 'function actRowHTML'),
            ('function actRowHTML(i)', 'var TOPIC_ART'),
            ('function topTodayHTML()', 'function topicsGridHTML'),
            ('function relWhen(iso)', 'function byId'),
        ):
            self.assertEqual(between(self.app, name, end), between(self.base, name, end), name)
        # Home top rows, the signals list, and the detail tools use the same markup.
        for snippet in (
            "return '<article class=\"top-row\" data-open=\"' + esc(i.id) + '\">' +",
            "'<div class=\"pi-tools\">' + shareSignalBtn(i) + '</div>' +",
            "h += '<div class=\"pi-tools detail\">' + shareSignalBtn(i) + '</div>';",
            "aria-label=\"Share Signal\"",
            '<span>Share Signal</span>',
            'function repostSheet(id) { shareSignalSheet(id); }',
            '<h3>Share Signal</h3>',
            '>Team Desk</button>',
            '>Private Desk</button>',
            '>Share outside the app</button>',
        ):
            self.assertIn(snippet, self.app)
            self.assertIn(snippet, self.base)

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
