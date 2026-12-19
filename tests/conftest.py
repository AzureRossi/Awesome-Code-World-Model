import functools
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))

from catalog import load_catalog


@pytest.fixture(scope='session')
def catalog_data():
    return load_catalog(ROOT)


@pytest.fixture(scope='session')
def built_site():
    subprocess.run([sys.executable, str(ROOT/'scripts/build.py'), '--out', str(ROOT/'dist')], check=True)
    return ROOT/'dist'


@pytest.fixture(scope='session')
def server_url(built_site):
    handler = functools.partial(SimpleHTTPRequestHandler, directory=built_site)
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
