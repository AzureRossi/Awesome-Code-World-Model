import functools
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cwm.catalog.core import derive_catalog, load_catalog, validate_catalog

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def catalog_data():
    catalog, vocabularies = load_catalog(ROOT)
    assert not validate_catalog(catalog, vocabularies)
    return derive_catalog(catalog), vocabularies


def pytest_addoption(parser):
    parser.addoption(
        "--reuse-site", action="store_true", help="Use the site built by the preceding validation step."
    )


@pytest.fixture(scope="session")
def built_site(request):
    if request.config.getoption("--reuse-site"):
        if not (ROOT / "dist/index.html").is_file():
            pytest.fail("--reuse-site requires a successful site build")
        return ROOT / "dist"
    subprocess.run([sys.executable, "-m", "cwm", "build", "--out", str(ROOT / "dist")], check=True)
    return ROOT / "dist"


@pytest.fixture(scope="session")
def server_url(built_site):
    handler = functools.partial(SimpleHTTPRequestHandler, directory=built_site)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
