"""Check the public search, full workspace, and static data boundary."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class FactorEntryTests(unittest.TestCase):
    def test_public_entry_in_both_languages(self):
        for prefix, label in [('', '完整公司因子研究台'), ('en/', 'Full company factor research dashboard')]:
            root = ROOT / 'dist' / prefix / 'factors'
            entry = (root / 'index.html').read_text(encoding='utf-8')
            self.assertIn('class="lens-page"', entry)
            self.assertIn('class="lens-form"', entry)
            self.assertIn('href="/' + prefix + 'factors/workspace/"', entry)
            self.assertIn('/assets/factor-lens.js?v=', entry)
            self.assertEqual(entry.count('data-factor-name='), 16)
            self.assertEqual(entry.count('data-pool='), 2)
            self.assertNotIn('class="factor-frame"', entry)
            self.assertNotIn('/_lens/', entry)
            page = (root / 'workspace/index.html').read_text(encoding='utf-8')
            self.assertIn(label, page)
            self.assertIn('class="factor-frame"', page)
            self.assertIn('/account?view=factors&amp;embed=1&amp;lang=', page)
            self.assertIn('class="factors-page"', page)
            self.assertNotIn('data-factor-owner', page)
            self.assertNotIn('data-factor-access', page)
            self.assertNotIn('factor-access.js', page)
            self.assertIn('factors/', (ROOT / 'dist' / prefix / 'index.html').read_text(encoding='utf-8'))

    def test_no_private_snapshot_in_static_output(self):
        self.assertFalse((ROOT / 'dist/factor-query/app.js').exists())
        self.assertFalse(list((ROOT / 'dist').rglob('*.duckdb')))

    def test_legacy_address_reaches_current_public_entry(self):
        for prefix in ('', 'en/'):
            page=(ROOT/'dist'/prefix/'factor-query/index.html').read_text(encoding='utf-8')
            self.assertIn('/'+prefix+'factors/',page)
        self.assertFalse((ROOT/'dist/assets/factor-access.js').exists())
