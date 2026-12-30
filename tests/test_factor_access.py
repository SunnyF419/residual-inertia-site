"""The public factor entry goes directly to the original bilingual workspace."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class FactorEntryTests(unittest.TestCase):
    def test_public_entry_in_both_languages(self):
        for prefix, label in [('', '完整公司因子研究台'), ('en/', 'Full company factor research dashboard')]:
            page = (ROOT / 'dist' / prefix / 'factors/index.html').read_text(encoding='utf-8')
            lang = 'en' if prefix else 'zh'
            self.assertIn(label, page)
            self.assertEqual(page.count('class="factor-frame"'), 1)
            self.assertIn(f'/account?view=factors&amp;embed=1&amp;lang={lang}"', page)
            self.assertIn('class="wrap factors-main"', page)
            for marker in ('lens-page', 'lens-form', 'lens-suggestions', 'coverage-list',
                           'data-factor-name=', 'factor-lens.js', '/factors/workspace/',
                           '各因子历史覆盖公司数', 'Companies by factor'):
                self.assertNotIn(marker, page)
            self.assertIn('class="factors-page"', page)
            self.assertNotIn('data-factor-owner', page)
            self.assertNotIn('data-factor-access', page)
            self.assertNotIn('factor-access.js', page)
            self.assertIn('factors/', (ROOT / 'dist' / prefix / 'index.html').read_text(encoding='utf-8'))

    def test_no_private_snapshot_in_static_output(self):
        self.assertFalse((ROOT / 'dist/factor-query/app.js').exists())
        self.assertFalse((ROOT / 'dist/assets/factor-lens.js').exists())
        self.assertFalse(list((ROOT / 'dist').rglob('*.duckdb')))

    def test_legacy_address_reaches_current_public_entry(self):
        for prefix in ('', 'en/'):
            for alias in ('factor-query', 'factors/workspace'):
                page = (ROOT / 'dist' / prefix / alias / 'index.html').read_text(encoding='utf-8')
                self.assertIn(f'content="0;url=/{prefix}factors/"', page)
        self.assertFalse((ROOT/'dist/assets/factor-access.js').exists())
