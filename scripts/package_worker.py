"""Package a validated public dist/ for Cloudflare's directory-index routing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
import html
import os
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'
OUTPUT = ROOT / '.runtime' / 'worker-assets'
REFRESH = re.compile(r'<meta http-equiv="refresh" content="0;url=([^"]+)"', re.I)


def package(revision=None):
    if revision is not None and not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Expected a full Git revision')
    if DIST.is_symlink() or DIST.resolve() != DIST or OUTPUT.parent.resolve() != OUTPUT.parent:
        raise ValueError('Expected local build directories')
    for required in ('index.html', 'en/index.html', '404.html', 'en/404.html', 'sitemap.xml'):
        if not (DIST / required).is_file():
            raise ValueError(f'Build and validate dist/ before packaging. Missing {required}')
    OUTPUT.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=OUTPUT.parent, prefix='cf-public-') as tmp:
        directory = Path(tmp) / 'assets'
        redirects = {}
        count = 0
        for source in sorted(DIST.rglob('*')):
            rel = source.relative_to(DIST)
            if source.is_symlink() or not source.resolve().is_relative_to(DIST.resolve()):
                raise ValueError(f'Unexpected link: {rel}')
            if source.is_dir() or rel.as_posix() in ('CNAME', '.nojekyll'):
                continue
            if rel.parts[0] in ('_worker.js', '_redirects', '_headers', '_routes.json') or any(part.startswith('.') for part in rel.parts):
                raise ValueError(f'Unexpected control file: {rel}')
            if source.stat().st_size > 25 * 1024**2:
                raise ValueError(f'File exceeds 25 MiB: {rel}')
            if source.suffix == '.html':
                match = REFRESH.search(source.read_text(encoding='utf-8'))
                if match:
                    path = '/' + rel.as_posix()
                    target = html.unescape(match[1])
                    canonical = urlsplit(target)
                    if not re.fullmatch(r'/[A-Za-z0-9_./-]*/?(?:#[A-Za-z0-9_-]+)?', target) or canonical.netloc or '..' in target:
                        raise ValueError(f'Unsafe redirect: {path}')
                    if not (DIST / canonical.path.lstrip('/') / 'index.html').is_file():
                        raise ValueError(f'Missing redirect destination: {path}')
                    # Workers already routes /page.html to /page/ if only
                    # /page/index.html exists. Do not publish conflicting files.
                    if target == path[:-5] + '/':
                        continue
                    redirects[path] = target
                    if source.name == 'index.html':
                        folder = path[:-len('index.html')]
                        redirects[folder] = redirects[folder.rstrip('/')] = target
                    continue
            destination = directory / rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            count += 1
        if count > 20000 or len(redirects) > 2000:
            raise ValueError('Static deployment limits exceeded')
        rules = ''.join(f'{key} {value} 301\n' for key, value in sorted(redirects.items()))
        (directory / '_redirects').write_text(rules, encoding='utf-8', newline='\n')
        if revision:
            (directory / '_headers').write_text(
                f'/*\n  X-RI-Revision: {revision}\n', encoding='utf-8', newline='\n')
        if OUTPUT.exists():
            if OUTPUT.is_symlink() or not OUTPUT.is_dir() or OUTPUT.resolve() != OUTPUT:
                raise ValueError('Refusing to replace an external directory')
            OUTPUT.rename(Path(tmp) / 'previous-assets')
        try:
            directory.rename(OUTPUT)
        except OSError:
            previous = Path(tmp) / 'previous-assets'
            if previous.is_dir() and not OUTPUT.exists():
                previous.rename(OUTPUT)
            raise
        print(f'Packaged {count} public assets and {len(redirects)} legacy redirects.')


if __name__ == '__main__':
    package(os.environ.get('GITHUB_SHA'))
