"""Verify the canonical HTTPS site, version marker, and a sample of critical links."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
import os
import re
import time

HOST = 'residualinertia.com'
ASSETS = Path(__file__).resolve().parents[1] / '.runtime' / 'worker-assets'
PAGES = ('/', '/en/', '/overview/', '/en/overview/', '/research/', '/en/research/',
         '/factors/', '/en/factors/', '/market-watch/', '/global/', '/assets/site.css',
         '/assets/edition.css', '/assets/edition.js', '/sitemap.xml')
REDIRECTS = {'/factor-query/': '/factors/', '/en/factor-query/': '/en/factors/',
             '/factors/workspace/': '/factors/', '/en/factors/workspace/': '/en/factors/',
             '/snapshots/': '/overview/#daily-snapshots'}
ALIAS_PATH = '/en/overview/?lang=en&source=publication'


def check(path, revision):
    host = 'www.' + HOST if path == ALIAS_PATH else HOST
    conn = HTTPSConnection(host, timeout=12)
    try:
        conn.request('GET', path, headers={'Accept-Encoding': 'identity', 'Cache-Control': 'no-cache',
                                          'User-Agent': 'ResidualInertia-SiteCheck/1.0'})
        resp = conn.getresponse()
        if path == ALIAS_PATH or path in REDIRECTS:
            status, dest = ((308, 'https://' + HOST + path) if path == ALIAS_PATH
                            else (301, REDIRECTS[path]))
            location = resp.getheader('Location', '')
            if dest.startswith('/'):
                location = location.removeprefix('https://' + HOST)
            if resp.status != status or location != dest:
                return f'{host}{path} unexpected redirect ({resp.status})'
            return
        if resp.status != 200 or resp.getheader('X-RI-Revision') != revision:
            return f'{path} HTTP {resp.status}, expected release not yet live'
        body = resp.read()
        expected = ASSETS / path.lstrip('/')
        if path.endswith('/'):
            title = re.search(rb'<title>[^<]+</title>', (expected / 'index.html').read_bytes())
            if not title or title[0] not in body:
                return f'{path} unexpected page title'
            if path in ('/factors/', '/en/factors/'):
                lang = b'en' if path.startswith('/en/') else b'zh'
                if (body.count(b'class="factor-frame"') != 1 or
                        b'/account?view=factors&amp;embed=1&amp;lang=' + lang not in body or
                        b'class="lens-form"' in body or b'data-factor-name=' in body):
                    return f'{path} expected the original embedded company workspace'
        elif body != expected.read_bytes():
            return f'{path} asset mismatch'
    except (OSError, HTTPException) as exc:
        return f'{host}{path} {type(exc).__name__}'
    finally:
        conn.close()


def main():
    revision = os.environ['GITHUB_SHA']
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise SystemExit('Invalid Git revision')
    paths = [*PAGES, *REDIRECTS, ALIAS_PATH]
    pending = paths[:]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for wait in (0, 3, 8, 15, 30, 45):
            if wait:
                time.sleep(wait)
            results = list(pool.map(lambda path: check(path, revision), pending))
            pending = [path for path, error in zip(pending, results) if error]
            if not pending:
                print(f'Confirmed {revision[:12]} on {HOST}. {len(paths)} live checks passed.')
                return
            print('Waiting for the release. ' + ', '.join(filter(None, results)), flush=True)
    raise SystemExit('Live website verification failed')


if __name__ == '__main__':
    main()
