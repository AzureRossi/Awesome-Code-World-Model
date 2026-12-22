"""Offline independent reviewer, evidence provenance and bounded source tests."""

import json
import subprocess
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

from cwm.agents.source_tools import SourceReader, download, public_address, public_ip, source_url


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "http://example.org",
        "https://user@example.org",
        "https://127.0.0.1",
        "https://[::1]",
        "https://metadata.localhost",
        "https://example.org:8080",
        "https://example.org/\rpath",
        "https://example.org/?token=abc",
    ],
)
def test_unsafe_source_urls_rejected(url):
    with pytest.raises(ValueError):
        source_url(url)


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "::1",
        "::ffff:127.0.0.1",
        "224.0.0.1",
        "0.0.0.0",
        "fc00::1",
        "fe80::1234",
        "192.0.2.1",
    ],
)
def test_nonpublic_ip_rejected(address):
    assert not public_ip(address)


def test_dns_and_redirect_revalidated(monkeypatch):
    from cwm.agents import source_tools

    def dns(host, port, **kwargs):
        addr = "127.0.0.1" if host == "private.example.org" else "93.184.216.34"
        return [(0, 0, 0, "", (addr, 443))]

    monkeypatch.setattr(source_tools.socket, "getaddrinfo", dns)
    assert public_address("https://public.example.org")[2] == "93.184.216.34"
    pool = Mock()
    pool.request.return_value = Mock(status=302, headers={"Location": "https://private.example.org/"})
    from contextlib import nullcontext

    https = Mock(return_value=nullcontext(pool))
    monkeypatch.setattr(source_tools.urllib3, "HTTPSConnectionPool", https)
    with pytest.raises(ValueError, match="Non-public"):
        download("https://public.example.org/", 1000)
    https.assert_called_once_with(
        "93.184.216.34",
        443,
        server_hostname="public.example.org",
        assert_hostname="public.example.org",
        timeout=10,
    )
    pool.request.return_value.close.assert_called_once()
    assert pool.request.call_args.kwargs["redirect"] is False
    assert pool.request.call_args.kwargs["headers"] == {"Host": "public.example.org"}


def test_tool_budget_timeout_and_failed_reads():
    calls = Mock(side_effect=subprocess.TimeoutExpired("trusted worker", 1))
    reader = SourceReader(max_calls=5, max_bytes=4, deadline=time.monotonic() + 30, transport=calls)
    result = json.loads(reader.fetch_url(URL))
    assert result["status"] == "unavailable"
    assert reader.remaining_bytes == 0 and reader.failures == 1
    assert json.loads(reader.fetch_url(URL))["status"] == "unavailable"
    calls.assert_called_once()
    counter = Mock(side_effect=transport)
    reader = SourceReader(max_calls=1, max_bytes=10, deadline=time.monotonic() + 30, transport=counter)
    assert json.loads(reader.fetch_url(URL))["status"] == "ok"
    assert reader.remaining_bytes == 9
    assert json.loads(reader.fetch_url(URL))["status"] == "unavailable"
    counter.assert_called_once()


def test_source_worker_has_no_credentials_or_arbitrary_command(monkeypatch):
    from cwm.agents import source_tools

    for key in ("GITHUB_TOKEN", "LLM_API_KEY"):
        monkeypatch.setenv(key, "test-secret")
    child = Mock(return_value=Mock(stdout='{"status":"unavailable"}'))
    monkeypatch.setattr(source_tools.subprocess, "run", child)
    source_tools.run_child({"operation": "inspect", "url": URL, "limit": 1}, 1)
    args, kwargs = child.call_args
    assert args[0][1:] == ["-I", str(Path(source_tools.__file__).resolve()), "--worker"]
    assert kwargs["env"] == {"LANG": "C.UTF-8"}
    assert "test-secret" not in repr(child.call_args)
    assert not kwargs.get("shell", False)


def transport(request, timeout):
    assert timeout > 0 and request["operation"] == "inspect"
    return {
        "status": "ok",
        "bytes": 1,
        "sha256": "c" * 64,
        "url": request["url"],
        "requested_url": request["url"],
        "text": "Read source text.",
        "location": "Page text",
        "limited": False,
    }


URL = "https://example.org/paper"


def test_unicode_continuation_and_citation_boundary(monkeypatch):
    from cwm.agents import source_tools as tools

    data = ("论文" * 3000 + " final page").encode()
    monkeypatch.setattr(tools, "download", lambda url, limit: (url, data, "text/plain", False, False))
    first = tools.worker({"operation": "inspect", "url": URL, "limit": 20000})
    second = tools.worker(
        {"operation": "inspect", "url": URL, "limit": 20000, "offset": first["next_offset"]}
    )
    assert first["text"] + second["text"] == data.decode()
    assert "next_offset" not in second
    observed = [{"url": URL, "requested_url": URL}]
    assert tools.inspected_evidence([URL + " section 1"], observed)
    assert not tools.inspected_evidence([URL + "2 section 1"], observed)
    assert not tools.inspected_evidence([URL + " https://unseen.org/"], observed)
