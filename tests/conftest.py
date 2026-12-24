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
    parser.addoption("--live", action="store_true", help="Run public source integration tests.")
    parser.addoption("--paid", action="store_true", help="Include billable model tests with --live.")
    parser.addoption(
        "--reuse-site", action="store_true", help="Use the site built by the preceding validation step."
    )


def pytest_collection_modifyitems(config, items):
    live = config.getoption("--live")
    paid = config.getoption("--paid")
    if paid and not (live and {"--live", "--paid"} <= set(config.invocation_params.args)):
        raise pytest.UsageError("Pass --live --paid together on the command line for billable tests.")
    for item in items:
        if item.get_closest_marker("paid") and not paid:
            item.add_marker(pytest.mark.skip(reason="Requires --live --paid"))
        elif item.get_closest_marker("live") and not live:
            item.add_marker(pytest.mark.skip(reason="Requires --live"))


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
