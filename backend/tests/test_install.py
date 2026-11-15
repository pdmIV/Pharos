import importlib.util
import json
import socket
from pathlib import Path

import pytest

module_spec = importlib.util.spec_from_file_location('pharos_install', Path(__file__).resolve().parents[2] / 'scripts/check_install.py')
install = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(install)


@pytest.fixture
def checkout(tmp_path):
    frontend = tmp_path / 'frontend'
    (frontend / 'src').mkdir(parents=True)
    (frontend / 'public').mkdir()
    (frontend / 'dist/assets').mkdir(parents=True)
    for name in ['index.html', 'package.json', 'package-lock.json', 'tsconfig.json', 'vite.config.ts', 'build-info.mjs', 'build-info.d.mts']:
        (frontend / name).write_bytes(b'fixture\n')
    (frontend / 'src/App.tsx').write_bytes(b'Pharos interface\n')
    (frontend / 'public/logo.png').write_bytes(b'fixture-logo')
    (frontend / 'dist/logo.png').write_bytes(b'fixture-logo')
    (frontend / 'dist/assets/app.js').write_bytes(b'compiled')
    (frontend / 'dist/index.html').write_text('<title>Pharos</title><link rel="icon" href="/logo.png?v=1"><script src="/assets/app.js"></script>')
    info = {'product': 'Pharos', 'interface': 'liquid-glass', 'source_hash': install.frontend_fingerprint(frontend)}
    (frontend / 'dist/build-info.json').write_text(json.dumps(info))
    return tmp_path


def test_current_build_is_accepted_and_old_source_is_detected(checkout):
    assert install.verify_build(checkout)['product'] == 'Pharos'
    (checkout / 'frontend/src/App.tsx').write_bytes(b'Different interface\n')
    with pytest.raises(ValueError, match='out of date'):
        install.verify_build(checkout)


def test_fingerprint_is_stable_across_windows_line_ending_conversion(checkout):
    frontend = checkout / 'frontend'
    before = install.frontend_fingerprint(frontend)
    path = frontend / 'src/App.tsx'
    path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
    assert install.frontend_fingerprint(frontend) == before


def test_missing_favicon_or_legacy_build_cannot_silently_launch(checkout):
    (checkout / 'frontend/dist/logo.png').unlink()
    with pytest.raises(ValueError, match='missing an asset'):
        install.verify_build(checkout)
    (checkout / 'frontend/dist/build-info.json').unlink()
    with pytest.raises(ValueError, match='no build identity'):
        install.verify_build(checkout)


def test_occupied_port_reports_an_older_running_server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen(1)
        with pytest.raises(ValueError, match='Stop the older server'):
            install.check_port(listener.getsockname()[1])
