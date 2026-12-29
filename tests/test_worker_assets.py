"""Ensure migrations preserve URLs and cannot accidentally publish private files."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json

from scripts import package_worker as worker


class StaticAssetsTests(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dist = self.root / 'dist'
        self.target = self.root / '.runtime' / 'worker-assets'
        fields = patch.multiple(worker, ROOT=self.root, DIST=self.dist, OUTPUT=self.target)
        fields.start()
        self.addCleanup(fields.stop)
        for rel in ('index.html', 'en/index.html', '404.html', 'en/404.html',
                    'sitemap.xml', 'overview/index.html', 'CNAME', '.nojekyll'):
            self.write(rel, 'public')

    def write(self, rel, text):
        path = self.dist / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def test_historical_links_and_clean_rebuild(self):
        self.write('overview.html', '<meta http-equiv="refresh" content="0;url=/overview/">')
        self.write('snapshots/index.html', '<meta http-equiv="refresh" content="0;url=/overview/#daily-snapshots">')
        self.write('assets/old.js', 'test')
        worker.package('a' * 40)
        self.assertEqual((self.target / '_headers').read_text(), '/*\n  X-RI-Revision: ' + 'a' * 40 + '\n')
        self.assertTrue((self.target / 'overview/index.html').is_file())
        for path in ('overview.html', 'snapshots/index.html', '.nojekyll', 'CNAME'):
            self.assertFalse((self.target / path).exists())
        rules = (self.target / '_redirects').read_text().splitlines()
        self.assertCountEqual(rules, [f'{p} /overview/#daily-snapshots 301'
                                     for p in ('/snapshots/', '/snapshots', '/snapshots/index.html')])
        (self.dist / 'assets/old.js').unlink()
        worker.package()
        self.assertFalse((self.target / 'assets/old.js').exists())
        self.assertFalse((self.target / '_headers').exists())

    def test_rejects_control_files_bad_links_and_bad_revision(self):
        worker.package('a' * 40)
        for name in ('_headers', '_worker.js', '.env', 'assets/.git/config', '_redirects'):
            self.write(name, 'unexpected')
            with self.assertRaises(ValueError):
                worker.package()
            (self.dist / name).unlink()
        with self.assertRaises(ValueError):
            worker.package('bad\n  other-header: bad')
        for target in ('https://example.com/', '//example.com/', '/../outside/', '/missing/'):
            self.write('old.html', f'<meta http-equiv="refresh" content="0;url={target}">')
            with self.assertRaises(ValueError):
                worker.package()
        self.assertIn('a' * 40, (self.target / '_headers').read_text())

    def test_worker_has_no_routes_or_account_bindings(self):
        config = json.loads((Path(__file__).resolve().parents[1] / 'wrangler.jsonc').read_text('utf-8'))
        self.assertEqual(config['name'], 'residual-inertia-site')
        self.assertFalse(config['workers_dev'])
        self.assertFalse(config['preview_urls'])
        self.assertEqual(config['assets']['directory'], './.runtime/worker-assets')
        self.assertFalse({'main', 'routes', 'route', 'services', 'account_id', 'vars'} & config.keys())
