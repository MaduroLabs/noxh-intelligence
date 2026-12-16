from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import httpx

from .contracts import FailureClass, FetchResult
from .security import BoundaryValidatingTransport, URLPolicyError, URLSecurityPolicy, redact_url


@dataclass
class RequestMetrics:
    requests: int = 0
    response_bytes: int = 0
    seconds: float = 0.0


class AsyncRateLimiter:
    def __init__(self, min_interval_seconds: float = 0.0):
        self.min_interval_seconds = max(0.0, min_interval_seconds)
        self._lock = asyncio.Lock()
        self._last_request = 0.0

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = self.min_interval_seconds - (now - self._last_request)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request = time.monotonic()


def _classify_status(status_code: int) -> FailureClass:
    if status_code == 403:
        return FailureClass.PERMISSION_LOST
    if status_code == 404:
        return FailureClass.NOT_FOUND
    if status_code == 429:
        return FailureClass.RATE_LIMITED
    if 500 <= status_code <= 599:
        return FailureClass.SERVER_ERROR
    if 400 <= status_code <= 499:
        return FailureClass.BLOCKED
    return FailureClass.NONE


def _classify_policy_error(error: URLPolicyError) -> FailureClass:
    detail = str(error).lower()
    if "dns" in detail:
        return FailureClass.DNS_ERROR
    if "invalid url" in detail or "invalid port" in detail or "syntax" in detail:
        return FailureClass.INVALID_URL
    return FailureClass.BLOCKED


class _ResponseBudgetExceeded(Exception):
    def __init__(self, size: int):
        super().__init__(size)
        self.size = size


class HTTPFetcher:
    def __init__(
        self,
        policy: URLSecurityPolicy,
        *,
        timeout: httpx.Timeout | None = None,
        total_timeout_seconds: float = 30.0,
        max_response_bytes: int = 5 * 1024 * 1024,
        max_redirects: int | None = None,
        rate_limiter: AsyncRateLimiter | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.policy = policy
        self.timeout = timeout or httpx.Timeout(10.0, connect=5.0)
        self.total_timeout_seconds = total_timeout_seconds
        self.max_response_bytes = max_response_bytes
        self.max_redirects = max_redirects if max_redirects is not None else policy.max_redirects
        self.rate_limiter = rate_limiter or AsyncRateLimiter()
        self._custom_transport = transport
        self.source_allowed_hosts: frozenset[str] | None = None
        self.metrics = RequestMetrics()

    def _validate_request_url(self, url: str) -> None:
        try:
            parsed = urlsplit(url)
            host = (parsed.hostname or "").rstrip(".").lower()
        except ValueError as exc:
            raise URLPolicyError("invalid URL syntax") from exc
        if self.source_allowed_hosts is not None and host not in self.source_allowed_hosts:
            raise URLPolicyError("URL host is outside source allowlist")
        self.policy.validate(url)

    async def _read_bounded(self, response: httpx.Response, limit: int) -> bytes:
        chunks: list[bytes] = []
        total = 0
        async for chunk in response.aiter_bytes():
            total += len(chunk)
            if total > limit:
                raise _ResponseBudgetExceeded(total)
            chunks.append(chunk)
        return b"".join(chunks)

    async def get(
        self,
        url: str,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
        max_response_bytes: int | None = None,
        request_budget: int | None = None,
    ) -> FetchResult:
        started = time.monotonic()
        try:
            async with asyncio.timeout(self.total_timeout_seconds):
                result = await self._get(
                    url,
                    etag=etag,
                    last_modified=last_modified,
                    max_response_bytes=max_response_bytes,
                    request_budget=request_budget,
                )
        except asyncio.TimeoutError:
            result = FetchResult(
                url=url,
                status_code=None,
                content=b"",
                content_type=None,
                etag=None,
                last_modified=None,
                response_bytes=0,
                failure=FailureClass.TIMEOUT,
                error_detail="total request deadline exceeded",
            )
        self.metrics.seconds += time.monotonic() - started
        return result

    async def _get(
        self,
        url: str,
        *,
        etag: str | None,
        last_modified: str | None,
        max_response_bytes: int | None,
        request_budget: int | None,
    ) -> FetchResult:
        current_url = url
        redirect_chain: list[str] = []
        headers = {"User-Agent": "NOXH-PoC01/0.1 (experimental; contact unavailable)"}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified
        limit = min(self.max_response_bytes, max_response_bytes or self.max_response_bytes)
        request_count = 0

        try:
            self._validate_request_url(current_url)
        except URLPolicyError as exc:
            return FetchResult(
                url=current_url,
                status_code=None,
                content=b"",
                content_type=None,
                etag=None,
                last_modified=None,
                response_bytes=0,
                failure=_classify_policy_error(exc),
                error_detail=str(exc),
            )

        request_transport = BoundaryValidatingTransport(
            self.policy,
            inner=self._custom_transport,
        )
        async with httpx.AsyncClient(
            transport=request_transport,
            timeout=self.timeout,
            follow_redirects=False,
        ) as client:
            for _hop in range(self.max_redirects + 1):
                if request_budget is not None and request_count >= request_budget:
                    return FetchResult(
                        url=current_url,
                        status_code=None,
                        content=b"",
                        content_type=None,
                        etag=None,
                        last_modified=None,
                        response_bytes=0,
                        request_count=request_count,
                        redirect_chain=tuple(redirect_chain),
                        failure=FailureClass.BUDGET_EXCEEDED,
                        error_detail="collection request budget exhausted",
                    )
                await self.rate_limiter.wait()
                request_count += 1
                self.metrics.requests += 1
                try:
                    async with client.stream("GET", current_url, headers=headers) as response:
                        status_code = response.status_code
                        content_type = response.headers.get("content-type")
                        response_etag = response.headers.get("etag")
                        response_last_modified = response.headers.get("last-modified")
                        if status_code in {301, 302, 303, 307, 308}:
                            location = response.headers.get("location")
                            if not location:
                                return FetchResult(
                                    url=current_url,
                                    status_code=status_code,
                                    content=b"",
                                    content_type=content_type,
                                    etag=response_etag,
                                    last_modified=response_last_modified,
                                    response_bytes=0,
                                    request_count=request_count,
                                    redirect_chain=tuple(redirect_chain),
                                    failure=FailureClass.REDIRECT_REJECTED,
                                    error_detail="redirect response has no Location",
                                )
                            try:
                                next_url = urljoin(current_url, location)
                            except ValueError:
                                return FetchResult(
                                    url=current_url,
                                    status_code=status_code,
                                    content=b"",
                                    content_type=content_type,
                                    etag=response_etag,
                                    last_modified=response_last_modified,
                                    response_bytes=0,
                                    request_count=request_count,
                                    redirect_chain=tuple(redirect_chain + [redact_url(location)]),
                                    failure=FailureClass.REDIRECT_REJECTED,
                                    error_detail=f"{redact_url(location)}: invalid redirect location",
                                )
                            try:
                                self._validate_request_url(next_url)
                            except URLPolicyError as exc:
                                return FetchResult(
                                    url=current_url,
                                    status_code=status_code,
                                    content=b"",
                                    content_type=content_type,
                                    etag=response_etag,
                                    last_modified=response_last_modified,
                                    response_bytes=0,
                                    request_count=request_count,
                                    redirect_chain=tuple(redirect_chain + [next_url]),
                                    failure=FailureClass.REDIRECT_REJECTED,
                                    error_detail=f"{redact_url(next_url)}: {exc}",
                                )
                            redirect_chain.append(next_url)
                            current_url = next_url
                            headers = {"User-Agent": headers["User-Agent"]}
                            continue

                        if status_code == 304:
                            return FetchResult(
                                url=current_url,
                                status_code=status_code,
                                content=b"",
                                content_type=content_type,
                                etag=response_etag,
                                last_modified=response_last_modified,
                                response_bytes=0,
                                request_count=request_count,
                                redirect_chain=tuple(redirect_chain),
                            )

                        failure = _classify_status(status_code)
                        try:
                            body = await self._read_bounded(response, limit)
                        except _ResponseBudgetExceeded as exc:
                            return FetchResult(
                                url=current_url,
                                status_code=status_code,
                                content=b"",
                                content_type=content_type,
                                etag=response_etag,
                                last_modified=response_last_modified,
                                response_bytes=exc.size,
                                request_count=request_count,
                                redirect_chain=tuple(redirect_chain),
                                failure=FailureClass.RESPONSE_TOO_LARGE,
                                error_detail=f"response exceeded {limit} bytes",
                            )
                        self.metrics.response_bytes += len(body)
                        if failure != FailureClass.NONE:
                            return FetchResult(
                                url=current_url,
                                status_code=status_code,
                                content=b"",
                                content_type=content_type,
                                etag=response_etag,
                                last_modified=response_last_modified,
                                response_bytes=len(body),
                                request_count=request_count,
                                redirect_chain=tuple(redirect_chain),
                                failure=failure,
                                error_detail=f"HTTP {status_code}",
                            )
                        return FetchResult(
                            url=current_url,
                            status_code=status_code,
                            content=body,
                            content_type=content_type,
                            etag=response_etag,
                            last_modified=response_last_modified,
                            response_bytes=len(body),
                            request_count=request_count,
                            redirect_chain=tuple(redirect_chain),
                        )
                except httpx.TimeoutException as exc:
                    return FetchResult(
                        url=current_url,
                        status_code=None,
                        content=b"",
                        content_type=None,
                        etag=None,
                        last_modified=None,
                        response_bytes=0,
                        request_count=request_count,
                        redirect_chain=tuple(redirect_chain),
                        failure=FailureClass.TIMEOUT,
                        error_detail=type(exc).__name__,
                    )
                except URLPolicyError as exc:
                    return FetchResult(
                        url=current_url,
                        status_code=None,
                        content=b"",
                        content_type=None,
                        etag=None,
                        last_modified=None,
                        response_bytes=0,
                        request_count=request_count,
                        redirect_chain=tuple(redirect_chain),
                        failure=_classify_policy_error(exc),
                        error_detail=str(exc),
                    )
                except httpx.RemoteProtocolError as exc:
                    return FetchResult(
                        url=current_url,
                        status_code=None,
                        content=b"",
                        content_type=None,
                        etag=None,
                        last_modified=None,
                        response_bytes=0,
                        request_count=request_count,
                        redirect_chain=tuple(redirect_chain),
                        failure=FailureClass.PROTOCOL_ERROR,
                        error_detail=type(exc).__name__,
                    )
                except (httpx.ConnectError, httpx.NetworkError) as exc:
                    return FetchResult(
                        url=current_url,
                        status_code=None,
                        content=b"",
                        content_type=None,
                        etag=None,
                        last_modified=None,
                        response_bytes=0,
                        request_count=request_count,
                        redirect_chain=tuple(redirect_chain),
                        failure=FailureClass.DNS_ERROR,
                        error_detail=type(exc).__name__,
                    )

        return FetchResult(
            url=current_url,
            status_code=None,
            content=b"",
            content_type=None,
            etag=None,
            last_modified=None,
            response_bytes=0,
            request_count=request_count,
            redirect_chain=tuple(redirect_chain),
            failure=FailureClass.REDIRECT_REJECTED,
            error_detail=f"redirect limit {self.max_redirects} exceeded for {redact_url(url)}",
        )

    def reset_metrics(self) -> None:
        self.metrics = RequestMetrics()
