from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
import httpcore
from httpcore._backends.anyio import AnyIOBackend


class URLPolicyError(ValueError):
    pass


def redact_url(url: str) -> str:
    try:
        parsed = urlsplit(url)
    except ValueError:
        return "<invalid-url>"
    host = parsed.hostname or ""
    try:
        port = f":{parsed.port}" if parsed.port else ""
    except ValueError:
        port = ""
    return f"{parsed.scheme}://{host}{port}{parsed.path or '/'}"


def _is_forbidden_address(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    mapped = ip.ipv4_mapped if isinstance(ip, ipaddress.IPv6Address) else None
    if mapped is not None:
        ip = mapped
    return any(
        (
            ip.is_loopback,
            ip.is_private,
            ip.is_link_local,
            ip.is_reserved,
            ip.is_multicast,
            ip.is_unspecified,
            not ip.is_global,
        )
    )


@dataclass(frozen=True)
class URLSecurityPolicy:
    allowed_hosts: frozenset[str]
    allow_local_test: bool = False
    allowed_ports: frozenset[int] = frozenset({80, 443})
    max_redirects: int = 5

    def _resolve(self, host: str, port: int) -> tuple[str, ...]:
        try:
            results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise URLPolicyError(f"DNS resolution failed for {host}") from exc
        addresses = tuple(dict.fromkeys(result[4][0] for result in results))
        if not addresses:
            raise URLPolicyError(f"DNS resolution returned no addresses for {host}")
        if not self.allow_local_test and any(
            _is_forbidden_address(address) for address in addresses
        ):
            raise URLPolicyError("private, loopback, link-local, or metadata IP is blocked")
        if self.allow_local_test and host not in {"127.0.0.1", "localhost"}:
            if any(_is_forbidden_address(address) for address in addresses):
                raise URLPolicyError("private, loopback, link-local, or metadata IP is blocked")
        return addresses

    def resolve_host(self, host: str, port: int) -> tuple[str, ...]:
        """Resolve an already policy-validated host for the socket boundary.

        The returned IPs are passed directly to the network backend. The
        backend therefore does not perform a second uncontrolled DNS lookup.
        """
        normalized_host = host.rstrip(".").lower()
        if normalized_host not in self.allowed_hosts:
            raise URLPolicyError("URL host is outside the source allowlist")
        if port not in self.allowed_ports and not self.allow_local_test:
            raise URLPolicyError("URL port is outside the collection policy")
        try:
            literal = str(ipaddress.ip_address(normalized_host))
        except ValueError:
            return self._resolve(normalized_host, port)
        if not self.allow_local_test and _is_forbidden_address(literal):
            raise URLPolicyError("private, loopback, link-local, or metadata IP is blocked")
        return (literal,)

    def validate(self, url: str) -> str:
        try:
            parsed = urlsplit(url)
        except ValueError as exc:
            raise URLPolicyError("invalid URL syntax") from exc
        if parsed.scheme not in {"http", "https"}:
            raise URLPolicyError("only http and https URLs are allowed")
        if parsed.username or parsed.password:
            raise URLPolicyError("URL userinfo is blocked")
        host = (parsed.hostname or "").rstrip(".").lower()
        if not host:
            raise URLPolicyError("URL host is required")
        try:
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
        except ValueError as exc:
            raise URLPolicyError("invalid URL port") from exc
        if port not in self.allowed_ports and not self.allow_local_test:
            raise URLPolicyError("URL port is outside the collection policy")
        if host not in self.allowed_hosts:
            raise URLPolicyError("URL host is outside the source allowlist")
        if self.allow_local_test and host not in {"127.0.0.1", "localhost"}:
            self._resolve(host, port)
        else:
            try:
                literal = str(ipaddress.ip_address(host))
            except ValueError:
                self._resolve(host, port)
            else:
                if not self.allow_local_test and _is_forbidden_address(literal):
                    raise URLPolicyError("private, loopback, link-local, or metadata IP is blocked")
        return url


class BoundaryValidatingTransport(httpx.AsyncBaseTransport):
    """Validate immediately before handing a request to the socket transport.

    The network backend performs the final policy-checked DNS resolution and
    connects directly to the returned IP. This closes the validation gap
    across redirects and avoids an uncontrolled resolver call at the socket
    boundary.
    """

    def __init__(self, policy: URLSecurityPolicy, inner: httpx.AsyncBaseTransport | None = None):
        self.policy = policy
        if inner is not None and not policy.allow_local_test:
            raise ValueError("custom transports are only allowed for local isolated tests")
        if inner is not None:
            self.inner = inner
        else:
            transport = httpx.AsyncHTTPTransport(retries=0)
            # HTTPX 0.28 does not expose httpcore's network_backend argument;
            # replace the transport's pool with the locked httpcore API.
            transport._pool = httpcore.AsyncConnectionPool(  # type: ignore[attr-defined]
                retries=0,
                network_backend=_PinnedDNSBackend(policy),
            )
            self.inner = transport

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.policy.validate(str(request.url))
        return await self.inner.handle_async_request(request)

    async def aclose(self) -> None:
        await self.inner.aclose()


class _PinnedDNSBackend(AnyIOBackend):
    """Connect to the IPs selected by URLSecurityPolicy, not by a second DNS lookup."""

    def __init__(self, policy: URLSecurityPolicy):
        super().__init__()
        self.policy = policy

    async def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options=None,
    ):
        addresses = self.policy.resolve_host(host, port)
        last_error = None
        for address in addresses:
            try:
                return await super().connect_tcp(
                    address,
                    port,
                    timeout=timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except Exception as exc:  # httpcore maps connect failures to typed errors
                last_error = exc
        if last_error is not None:
            raise last_error
        raise URLPolicyError("DNS resolution returned no usable addresses")
