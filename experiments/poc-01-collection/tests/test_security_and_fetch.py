from __future__ import annotations

import asyncio
import socket

import httpx
import pytest

from poc01_collection.contracts import FailureClass
from poc01_collection.fetcher import AsyncRateLimiter, HTTPFetcher
from poc01_collection.security import (
    URLPolicyError,
    URLSecurityPolicy,
    _PinnedDNSBackend,
    _is_forbidden_address,
)


def test_external_policy_blocks_private_and_local_addresses(official_policy):
    with pytest.raises(URLPolicyError):
        official_policy.validate("http://127.0.0.1:8000/")
    with pytest.raises(URLPolicyError):
        official_policy.validate("http://hanoi.gov.vn:8080/")


def test_external_policy_rejects_userinfo_and_unlisted_host(official_policy):
    with pytest.raises(URLPolicyError):
        official_policy.validate("https://user:password@hanoi.gov.vn/")
    with pytest.raises(URLPolicyError):
        official_policy.validate("https://example.com/")


def test_dns_rebinding_private_result_is_rejected(monkeypatch):
    def fake_getaddrinfo(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.4", 443))]

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    policy = URLSecurityPolicy(allowed_hosts=frozenset({"example.com"}))
    with pytest.raises(URLPolicyError, match="private"):
        policy.validate("https://example.com/")


@pytest.mark.parametrize("address", ["100.64.0.1", "192.0.0.1", "::ffff:10.0.0.1"])
def test_non_global_and_ipv4_mapped_addresses_are_forbidden(address):
    assert _is_forbidden_address(address)


def test_socket_boundary_connects_to_policy_checked_ip(monkeypatch):
    calls: list[str] = []

    def fake_getaddrinfo(*args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]

    async def fake_connect(self, host, port, **kwargs):
        calls.append(host)
        return object()

    monkeypatch.setattr(socket, "getaddrinfo", fake_getaddrinfo)
    monkeypatch.setattr("httpcore._backends.anyio.AnyIOBackend.connect_tcp", fake_connect)
    backend = _PinnedDNSBackend(URLSecurityPolicy(allowed_hosts=frozenset({"example.com"})))
    asyncio.run(backend.connect_tcp("example.com", 443))
    assert calls == ["93.184.216.34"]


def test_socket_boundary_rechecks_dns_before_connect(monkeypatch):
    results = iter(
        (
            [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
            [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.4", 443))],
        )
    )

    monkeypatch.setattr(socket, "getaddrinfo", lambda *args, **kwargs: next(results))
    policy = URLSecurityPolicy(allowed_hosts=frozenset({"example.com"}))
    policy.validate("https://example.com/")
    with pytest.raises(URLPolicyError, match="private"):
        asyncio.run(_PinnedDNSBackend(policy).connect_tcp("example.com", 443))


def test_local_redirect_is_validated_per_hop(fixture_server, local_policy):
    base, _ = fixture_server
    fetcher = HTTPFetcher(local_policy)
    result = asyncio.run(fetcher.get(f"{base}/redirect-invalid"))
    assert result.failure == FailureClass.REDIRECT_REJECTED
    assert "localhost" in (result.error_detail or "")


def test_malformed_redirect_is_typed_without_leaking_or_raising(fixture_server, local_policy):
    base, _ = fixture_server
    result = asyncio.run(HTTPFetcher(local_policy).get(f"{base}/redirect-malformed"))
    assert result.failure == FailureClass.REDIRECT_REJECTED
    assert "<invalid-url>" in (result.error_detail or "")


def test_fetcher_streaming_limit_status_classification_and_etag(fixture_server, local_policy):
    base, state = fixture_server

    async def run():
        fetcher = HTTPFetcher(local_policy, max_response_bytes=100)
        too_large = await fetcher.get(f"{base}/oversized")
        forbidden = await fetcher.get(f"{base}/status/403")
        limited = await fetcher.get(f"{base}/status/429")
        server_error = await fetcher.get(f"{base}/status/500")
        first = await fetcher.get(f"{base}/etag")
        second = await fetcher.get(f"{base}/etag", etag=first.etag)
        return too_large, forbidden, limited, server_error, first, second

    too_large, forbidden, limited, server_error, first, second = asyncio.run(run())
    assert too_large.failure == FailureClass.RESPONSE_TOO_LARGE
    assert forbidden.failure == FailureClass.PERMISSION_LOST
    assert limited.failure == FailureClass.RATE_LIMITED
    assert server_error.failure == FailureClass.SERVER_ERROR
    assert first.ok and first.etag == '"v1"'
    assert second.status_code == 304
    assert second.failure == FailureClass.NONE
    assert state.request_paths.count("/etag") == 2


def test_error_response_body_is_bounded(fixture_server, local_policy):
    base, _ = fixture_server
    result = asyncio.run(HTTPFetcher(local_policy, max_response_bytes=100).get(f"{base}/oversized-error"))
    assert result.failure == FailureClass.RESPONSE_TOO_LARGE
    assert result.status_code == 500
    assert result.content == b""


def test_total_deadline_bounds_slow_stream(fixture_server, local_policy):
    base, _ = fixture_server
    fetcher = HTTPFetcher(
        local_policy,
        timeout=httpx.Timeout(1.0, connect=0.5),
        total_timeout_seconds=0.05,
    )
    result = asyncio.run(fetcher.get(f"{base}/slow-stream"))
    assert result.failure == FailureClass.TIMEOUT


def test_invalid_url_and_request_budget_are_typed_and_fail_before_network(fixture_server, local_policy):
    base, state = fixture_server
    fetcher = HTTPFetcher(local_policy)
    invalid = asyncio.run(fetcher.get("http://[invalid"))
    budget = asyncio.run(fetcher.get(f"{base}/detail/b", request_budget=0))
    assert invalid.failure == FailureClass.INVALID_URL
    assert budget.failure == FailureClass.BUDGET_EXCEEDED
    assert "/detail/b" not in state.request_paths


def test_dns_and_protocol_failures_are_typed(local_policy, monkeypatch):
    def fail_dns(*args, **kwargs):
        raise OSError("synthetic DNS failure")

    monkeypatch.setattr(socket, "getaddrinfo", fail_dns)
    dns_policy = URLSecurityPolicy(
        allowed_hosts=frozenset({"example.test"}),
        allowed_ports=frozenset({80}),
    )
    dns_result = asyncio.run(HTTPFetcher(dns_policy).get("http://example.test/item"))
    assert dns_result.failure == FailureClass.DNS_ERROR

    class ProtocolTransport(httpx.AsyncBaseTransport):
        async def handle_async_request(self, request):
            raise httpx.RemoteProtocolError("synthetic protocol failure")

        async def aclose(self):
            return None

    protocol_result = asyncio.run(
        HTTPFetcher(local_policy, transport=ProtocolTransport()).get("http://127.0.0.1/item")
    )
    assert protocol_result.failure == FailureClass.PROTOCOL_ERROR


def test_rate_limiter_is_applied_between_requests(fixture_server, local_policy):
    base, _ = fixture_server

    async def run():
        fetcher = HTTPFetcher(
            local_policy,
            rate_limiter=AsyncRateLimiter(min_interval_seconds=0.03),
        )
        started = asyncio.get_running_loop().time()
        await fetcher.get(f"{base}/detail/b")
        await fetcher.get(f"{base}/detail/b")
        return asyncio.get_running_loop().time() - started

    assert asyncio.run(run()) >= 0.02


def test_timeout_is_classified_and_does_not_hang(fixture_server, local_policy):
    base, _ = fixture_server
    fetcher = HTTPFetcher(
        local_policy,
        timeout=httpx.Timeout(0.1, connect=0.05),
    )
    result = asyncio.run(fetcher.get(f"{base}/slow"))
    assert result.failure == FailureClass.TIMEOUT
