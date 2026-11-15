"""Verify that this checkout's current Pharos frontend is the one being served."""
import argparse
import hashlib
import json
import socket
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


def frontend_fingerprint(frontend: Path) -> str:
    names = ['index.html', 'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts', 'build-info.mjs', 'build-info.d.mts']
    for directory in ['src', 'public']:
        names.extend(path.relative_to(frontend).as_posix() for path in (frontend / directory).rglob('*') if path.is_file())
    digest = hashlib.sha256()
    for name in sorted(names):
        raw = (frontend / name).read_bytes()
        if Path(name).suffix in {'.ts', '.tsx', '.css', '.html', '.json', '.svg', '.mjs', '.mts'}:
            raw = raw.replace(b'\r\n', b'\n')
        digest.update(name.encode() + b'\0' + raw + b'\0')
    return digest.hexdigest()


class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        value = attrs.get('src') if tag == 'script' else attrs.get('href') if tag == 'link' else None
        if value and value.startswith('/') and not value.startswith('//'):
            self.paths.append(urlsplit(value).path.lstrip('/'))


def verify_build(root: Path) -> dict:
    frontend = root / 'frontend'
    dist = frontend / 'dist'
    try:
        info = json.loads((dist / 'build-info.json').read_text(encoding='utf-8'))
        html = (dist / 'index.html').read_text(encoding='utf-8')
    except (OSError, ValueError) as exc:
        raise ValueError('The frontend is missing or has no build identity. Run: cd frontend; npm ci; npm run build') from exc
    if info.get('product') != 'Pharos' or info.get('interface') != 'liquid-glass' or '<title>Pharos</title>' not in html:
        raise ValueError('This is an old frontend build. Rebuild the frontend from the current main branch.')
    if info.get('source_hash') != frontend_fingerprint(frontend):
        raise ValueError('The frontend build is out of date with this checkout. Run: cd frontend; npm run build')
    assets = Assets()
    assets.feed(html)
    for relative in assets.paths:
        target = (dist / relative).resolve()
        if not target.is_relative_to(dist.resolve()) or not target.is_file():
            raise ValueError(f'The built frontend is missing an asset: {relative}. Rebuild the frontend.')
    return info


def check_port(port: int):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(('127.0.0.1', port))
        except OSError as exc:
            raise ValueError(f'Port {port} is unavailable. Stop the older server before launching this checkout, or choose another port.') from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int)
    args = parser.parse_args()
    try:
        info = verify_build(ROOT)
        if args.port is not None:
            if not 1 <= args.port <= 65535:
                raise ValueError('Port must be between 1 and 65535.')
            check_port(args.port)
    except (OSError, ValueError) as exc:
        parser.exit(1, f'Pharos startup check failed: {exc}\n')
    try:
        revision = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        revision = 'ZIP checkout'
    print(f'Pharos checkout: {ROOT}')
    print(f'Git revision: {revision}; frontend build: {info["source_hash"][:12]} (liquid glass)')


if __name__ == '__main__':
    main()
