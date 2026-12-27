import functools
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from cwm.catalog.loader import derive_catalog, load_catalog
from cwm.catalog.validate import validate_catalog

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def offline_telemetry(request, monkeypatch):
    if not request.node.get_closest_marker("llm"):
        monkeypatch.delenv("LOGFIRE_TOKEN", raising=False)


@pytest.fixture(scope="session")
def catalog_data():
    catalog, vocabularies = load_catalog(ROOT)
    assert not validate_catalog(catalog, vocabularies)
    return derive_catalog(catalog), vocabularies


def pytest_addoption(parser):
    parser.addoption("--live", action="store_true", help="Run public source integration tests.")
    parser.addoption("--llm", action="store_true", help="Include billable model tests with --live.")
    parser.addoption(
        "--reuse-site", action="store_true", help="Use the site built by the preceding validation step."
    )


def pytest_collection_modifyitems(config, items):
    live = config.getoption("--live")
    llm = config.getoption("--llm")
    if llm and not (live and {"--live", "--llm"} <= set(config.invocation_params.args)):
        raise pytest.UsageError("Pass --live --llm together on the command line for billable tests.")
    for item in items:
        if item.get_closest_marker("llm") and not llm:
            item.add_marker(pytest.mark.skip(reason="Requires --live --llm"))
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


def maintenance_config(**changes):
    from cwm.automation import settings

    config = settings()
    return config.model_copy(update={"maintenance": config.maintenance.model_copy(update=changes)})
