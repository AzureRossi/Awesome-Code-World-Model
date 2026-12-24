"""Bounded HTTP transport for public sources, without application credentials."""

import ipaddress
import socket
import zlib
from contextlib import closing, contextmanager
from urllib.parse import parse_qsl, urljoin, urlsplit, urlunsplit
from urllib.request import getproxies_environment, proxy_bypass_environment

import urllib3

MAX_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_TEXT_BYTES = 1024 * 1024
MAX_REDIRECTS = 4
MAX_URL_LENGTH = 2048


class SourceError(ValueError):
    """A diagnostic safe to return to the caller without private request details."""


def source_url(value):
    """Syntax check for credential-free public-source URLs, before DNS resolution."""
    if (
        not isinstance(value, str)
        or len(value) > MAX_URL_LENGTH
        or not value
        or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value)
        or "\\" in value
    ):
        raise SourceError("Invalid source URL")
    parsed = urlsplit(value)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
        or not parsed.hostname.isascii()
        or "%" in parsed.hostname
    ):
        raise SourceError("Use public HTTPS URLs on the standard port")
    host = parsed.hostname.lower().rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        raise SourceError("Non-public source URL blocked")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and not public_ip(str(address)):
        raise SourceError("Non-public source URL blocked")
    # Signed/private links are inappropriate as publication evidence. Query
    # identifiers (for example OpenReview id) remain supported.
    sensitive = {
        "token",
        "access_token",
        "auth",
        "authorization",
        "api_key",
        "apikey",
        "signature",
        "sig",
        "password",
        "secret",
        "x-amz-signature",
        "x-amz-credential",
    }
    if any(key.casefold() in sensitive for key, _ in parse_qsl(parsed.query, keep_blank_values=True)):
        raise SourceError("Credential-bearing source URL blocked")
    return parsed


def public_ip(value):
    try:
        address = ipaddress.ip_address(value)
        address = getattr(address, "ipv4_mapped", None) or address
        if isinstance(address, ipaddress.IPv6Address) and (
            address.sixtofour is not None
            or address.teredo is not None
            or address in ipaddress.ip_network("64:ff9b::/96")
            or address in ipaddress.ip_network("64:ff9b:1::/48")
        ):
            return False
        return (
            address.is_global
            and not address.is_multicast
            and not address.is_reserved
            and not address.is_loopback
            and not address.is_link_local
            and not address.is_unspecified
            and not address.is_private
        )
    except ValueError:
        return False


def public_address(url):
    parsed = source_url(url)
    results = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    addresses = [result[4][0] for result in results]
    if not addresses or any(not public_ip(address) for address in addresses):
        raise SourceError("Non-public address blocked")
    return parsed, 443, addresses[0]


def source_proxies():
    """Read only the HTTPS proxy and bypass list, without passing credentials to workers."""
    proxies = getproxies_environment()
    proxy = proxies.get("https")
    if not proxy:
        return {}
    parsed = urlsplit(proxy)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.port == 0
        or parsed.username is not None
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise SourceError("Expected a credential-free HTTP or HTTPS proxy")
    return {key: proxies[key] for key in ("https", "no") if key in proxies}


@contextmanager
def public_response(url, method="GET", headers=None, *, timeout=10, retries=False):
    """Connect only to a verified IP. Keep TLS checks and Host bound to the original name."""
    parsed, port, address = public_address(url)
    proxies = source_proxies()
    proxy = None if proxy_bypass_environment(parsed.netloc, proxies) else proxies.get("https")
    tls = dict(server_hostname=parsed.hostname, assert_hostname=parsed.hostname, timeout=timeout)
    # Tunnel to the checked IP so a proxy cannot resolve the source hostname a second time.
    host = f"[{address}]" if ":" in address else address
    target = urlunsplit(("https", f"{host}:{port}", parsed.path or "/", parsed.query, ""))
    with urllib3.ProxyManager(proxy, **tls) if proxy else urllib3.PoolManager(**tls) as pool:
        with closing(
            pool.request(
                method,
                target,
                headers={**(headers or {}), "Host": parsed.netloc, "Accept-Encoding": "gzip, identity"},
                retries=retries,
                redirect=False,
                preload_content=False,
                decode_content=False,
            )
        ) as response:
            yield response


def read_response(response, limit):
    """Bound both the wire payload and the decompressed body."""
    if response.status != 200:
        raise SourceError(f"HTTP {response.status}")
    encoding = (response.headers.get("Content-Encoding") or "identity").strip().lower()
    if encoding not in {"identity", "gzip"}:
        raise SourceError("Unsupported response encoding")
    data = response.read(limit)
    if encoding == "identity":
        incomplete = len(data) == limit and response.headers.get("Content-Length") != str(limit)
        return data, incomplete
    decoder = zlib.decompressobj(zlib.MAX_WBITS | 16)
    try:
        decoded = decoder.decompress(data, limit + 1)
    except zlib.error as exc:
        raise SourceError("Invalid gzip response") from exc
    if len(decoded) > limit or decoder.unconsumed_tail:
        raise SourceError("Decoded response exceeds the download budget")
    if not decoder.eof or decoder.unused_data:
        raise SourceError("Incomplete or trailing gzip data")
    return decoded, False


def download(url, limit):
    for _ in range(MAX_REDIRECTS + 1):
        with public_response(url) as response:
            if response.status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                url = urljoin(url, response.headers.get("Location"))
                source_url(url)
                continue
            content_type = (response.headers.get("Content-Type") or "").lower()
            pdf = "pdf" in content_type or urlsplit(url).path.lower().endswith(".pdf")
            limit = min(limit, MAX_RESPONSE_BYTES if pdf else MAX_TEXT_BYTES)
            data, truncated = read_response(response, limit)
            return url, data, content_type, pdf, truncated
    raise SourceError("Too many redirects")
