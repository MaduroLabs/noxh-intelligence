from __future__ import annotations

from hashlib import sha256
from urllib.parse import urlsplit

from .contracts import (
    CollectionMode,
    CollectionResult,
    FailureClass,
    FetchResult,
    ItemDisposition,
    ListingItem,
    ListingDiscovery,
    ParsedAttachment,
    SourceAdapter,
    SourceCapability,
    SourcePolicy,
)
from .fetcher import AsyncRateLimiter, HTTPFetcher
from .parser import ParseFailure, ParserIsolator


class AdapterFailure(RuntimeError):
    def __init__(
        self,
        failure: FailureClass,
        detail: str,
        *,
        response: FetchResult | None = None,
    ):
        super().__init__(detail)
        self.failure = failure
        self.detail = detail
        self.response = response


class GenericHTMLSourceAdapter(SourceAdapter):
    """Generic listing/detail/PDF adapter; source behavior lives in policy and fixtures."""

    def __init__(
        self,
        policy: SourcePolicy,
        capability: SourceCapability,
        *,
        fetcher: HTTPFetcher,
        parser: ParserIsolator | None = None,
    ):
        self.policy = policy
        self.capability = capability
        self.fetcher = fetcher
        # The fetcher enforces this allowlist again for every redirect hop,
        # before its URLSecurityPolicy performs DNS/socket validation.
        self.fetcher.source_allowed_hosts = frozenset(policy.allowed_hosts)
        self.parser = parser or ParserIsolator()
        if policy.request_interval_seconds > 0:
            self.fetcher.rate_limiter = AsyncRateLimiter(policy.request_interval_seconds)

    def validate_source_locator(self, locator: str) -> None:
        try:
            parsed = urlsplit(locator)
            host = (parsed.hostname or "").rstrip(".").lower()
        except ValueError as exc:
            raise AdapterFailure(
                FailureClass.INVALID_URL,
                "source locator has invalid URL syntax",
            ) from exc
        if host not in self.policy.allowed_hosts:
            raise AdapterFailure(
                FailureClass.SOURCE_POLICY_BLOCKED,
                f"URL host {host or '<missing>'} is outside source policy allowlist",
            )

    def authorize(self, mode: CollectionMode, operation: str) -> None:
        capability = {
            "listing": self.capability.listing,
            "detail": self.capability.detail,
            "pdf_attachment": self.capability.pdf_attachment,
            "manual": self.capability.manual_ingestion,
        }.get(operation)
        if not capability:
            raise AdapterFailure(
                FailureClass.SOURCE_POLICY_BLOCKED,
                f"source capability does not allow {operation}",
            )
        if mode == CollectionMode.MANUAL:
            if operation != "manual":
                raise AdapterFailure(
                    FailureClass.SOURCE_POLICY_BLOCKED,
                    "manual mode cannot use live collection operations",
                )
            return
        if (
            self.policy.permission_state == "synthetic_local_fixture"
            and self.policy.terms_state == "synthetic_local_fixture"
        ):
            if not self.fetcher.policy.allow_local_test:
                raise AdapterFailure(
                    FailureClass.SOURCE_POLICY_BLOCKED,
                    "synthetic source requires an explicitly local test transport",
                )
            return
        if not (
            self.policy.live_opt_in
            and self.capability.live_checked
            and self.policy.permission_state in {"approved", "verified"}
            and self.policy.terms_state in {"approved", "verified"}
        ):
            raise AdapterFailure(
                FailureClass.PERMISSION_LOST,
                "live source policy is not approved and verified",
            )

    async def discover_listing(
        self,
        listing_url: str,
        *,
        mode: CollectionMode = CollectionMode.BACKFILL,
        request_budget: int | None = None,
    ) -> ListingDiscovery:
        self.authorize(mode, "listing")
        self.validate_source_locator(listing_url)
        result = await self.fetcher.get(
            listing_url,
            max_response_bytes=self.policy.max_response_bytes,
            request_budget=request_budget,
        )
        if not result.ok:
            raise AdapterFailure(
                result.failure,
                result.error_detail or "listing fetch failed",
                response=result,
            )
        try:
            document = self.parser.parse(
                result.content,
                content_type=result.content_type,
                base_url=result.url,
            )
        except ParseFailure as exc:
            raise AdapterFailure(exc.failure, exc.detail, response=result) from exc
        if document.discovered_items:
            return ListingDiscovery(document.discovered_items, result, document)
        fallback: list[ListingItem] = []
        for locator in document.links:
            if locator.lower().split("?", 1)[0].endswith(".pdf"):
                continue
            stable = f"url:{locator}"
            fallback.append(ListingItem(stable_item_key=stable, locator=locator, detail_locator=locator))
        return ListingDiscovery(tuple(dict.fromkeys(fallback)), result, document)

    async def fetch_detail(
        self,
        item: ListingItem,
        *,
        mode: CollectionMode = CollectionMode.BACKFILL,
        etag: str | None = None,
        last_modified: str | None = None,
        request_budget: int | None = None,
    ) -> FetchResult:
        self.authorize(mode, "detail")
        locator = item.detail_locator or item.locator
        self.validate_source_locator(locator)
        return await self.fetcher.get(
            locator,
            etag=etag,
            last_modified=last_modified,
            max_response_bytes=self.policy.max_response_bytes,
            request_budget=request_budget,
        )

    async def discover_pdf_attachments(
        self,
        detail: FetchResult,
        detail_url: str,
        *,
        mode: CollectionMode = CollectionMode.BACKFILL,
    ) -> tuple[ParsedAttachment, ...]:
        self.authorize(mode, "pdf_attachment")
        if not detail.ok:
            return ()
        try:
            document = self.parser.parse(
                detail.content,
                content_type=detail.content_type,
                base_url=detail_url,
            )
        except ParseFailure as exc:
            raise AdapterFailure(exc.failure, exc.detail) from exc
        for attachment in document.attachments:
            self.validate_source_locator(attachment.url)
        return document.attachments

    async def ingest_manual(
        self,
        locator: str,
        payload: bytes,
        content_type: str,
        native_id: str | None = None,
    ) -> CollectionResult:
        self.authorize(CollectionMode.MANUAL, "manual")
        stable = f"manual:{native_id}" if native_id else f"manual:{sha256(locator.encode()).hexdigest()}"
        return CollectionResult(
            stable_item_key=stable,
            disposition=ItemDisposition.OBSERVED,
            error_detail="manual payload requires CollectionPipeline for persistence",
        )


def source_key_from_url(url: str) -> str:
    parsed = urlsplit(url)
    return parsed.hostname or "unknown"
