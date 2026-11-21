"""At a glance must not repeat the word Docket when the id already says Docket No."""
import os
import re
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def glance_fn():
    src = open(os.path.join(ROOT, 'www/js/app.js'), encoding='utf-8').read()
    m = re.search(r'function glanceLine\(s\) \{.*?\n  \}', src, re.S)
    if not m:
        raise AssertionError('glanceLine is missing from app.js')
    return m.group(0)


class DocketGlance(unittest.TestCase):
    def test_doubled_docket_collapses_once(self):
        src = open(os.path.join(ROOT, 'www/js/app.js'), encoding='utf-8').read()
        self.assertIn('esc(glanceLine(k))', src)
        script = glance_fn() + """
process.stdout.write(JSON.stringify([
  glanceLine('Docket Docket No. 261116-0005'),
  glanceLine('Docket Docket No. BOEM-2026-0331'),
  glanceLine('Docket No. TREAS-DO-2026-0595'),
  glanceLine('Docket  BIS-2026-0042'),
  glanceLine('Notice from Ocean Energy Management Bureau')
]));
"""
        out = subprocess.check_output(['node', '-e', script], text=True)
        import json
        got = json.loads(out)
        self.assertEqual(got[0], 'Docket No. 261116-0005')
        self.assertEqual(got[1], 'Docket No. BOEM-2026-0331')
        self.assertEqual(got[2], 'Docket No. TREAS-DO-2026-0595')
        self.assertEqual(got[3], 'Docket BIS-2026-0042')
        self.assertEqual(got[4], 'Notice from Ocean Energy Management Bureau')
        feed = open(os.path.join(ROOT, 'www/data/feed.json'), encoding='utf-8').read()
        self.assertNotIn('Docket Docket', feed)
        ingest = open(os.path.join(ROOT, 'scripts/ingest_primary.py'), encoding='utf-8').read()
        self.assertIn('def docket_glance(', ingest)
        self.assertNotIn("('Docket ' + doc['docket_ids'][0])", ingest)


if __name__ == '__main__':
    unittest.main()
