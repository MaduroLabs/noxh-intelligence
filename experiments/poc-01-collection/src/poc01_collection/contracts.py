from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol, Sequence


class CollectionMode(StrEnum):
    BACKFILL = "backfill"
    INCREMENTAL = "incremental"
    MANUAL = "manual"


class FailureClass(StrEnum):
    NONE = "none"
    BLOCKED = "blocked"
    PERMISSION_LOST = "permission_lost"
    RATE_LIMITED = "rate_limited"
    SERVER_ERROR = "server_error"
    TIMEOUT = "timeout"
    DNS_ERROR = "dns_error"
    REDIRECT_REJECTED = "redirect_rejected"
    RESPONSE_TOO_LARGE = "response_too_large"
    CONTENT_INVALID = "content_invalid"
    MALFORMED = "malformed"
    SCAN_DETECTED = "scan_detected"
    NOT_FOUND = "not_found"
    INVALID_URL = "invalid_url"
    PROTOCOL_ERROR = "protocol_error"
    NOT_MODIFIED_UNAVAILABLE = "not_modified_unavailable"
    BUDGET_EXCEEDED = "budget_exceeded"
    RESOURCE_LIMIT = "resource_limit"
    PARSER_CRASH = "parser_crash"
    SOURCE_POLICY_BLOCKED = "source_policy_blocked"
    STORAGE_ERROR = "storage_error"
    STORAGE_CORRUPT = "storage_corrupt"
    PERSISTENCE_ERROR = "persistence_error"
    UNKNOWN = "unknown"


class ItemDisposition(StrEnum):
    OBSERVED = "observed"
    NOT_MODIFIED = "not_modified"
    FAILED_RETRYABLE = "failed_retryable"
    BLOCKED = "blocked"
    NEEDS_REVIEW = "needs_review"
    NOT_FOUND = "not_found"


@dataclass(frozen=True)
class SourceCapability:
    listing: bool = False
    detail: bool = False
    pdf_attachment: bool = False
    manual_ingestion: bool = True
    conditional_get: bool = False
    live_checked: bool = False
    notes: str = ""


@dataclass(frozen=True)
class SourcePolicy:
    source_key: str
    display_name: str
    homepage: str
    allowed_hosts: frozenset[str]
    permission_state: str
    terms_state: str
    live_opt_in: bool = False
    max_depth: int = 2
    max_items: int = 50
    max_response_bytes: int = 5 * 1024 * 1024
    max_attachment_bytes: int = 10 * 1024 * 1024
    max_requests: int = 100
    max_attachments: int = 100
    request_interval_seconds: float = 0.0


@dataclass(frozen=True)
class ListingItem:
    stable_item_key: str
    locator: str
    title: str | None = None
    native_id: str | None = None
    detail_locator: str | None = None
    published_at: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProvenanceMetadata:
    source_key: str
    source_url: str
    observed_at: str
    collection_mode: CollectionMode
    run_id: str | None = None
    entry_point: str | None = None
    http_status: int | None = None
    etag: str | None = None
    last_modified: str | None = None
    response_content_type: str | None = None


@dataclass(frozen=True)
class FetchResult:
    url: str
    status_code: int | None
    content: bytes
    content_type: str | None
    etag: str | None
    last_modified: str | None
    response_bytes: int
    request_count: int = 0
    redirect_chain: tuple[str, ...] = ()
    failure: FailureClass = FailureClass.NONE
    error_detail: str | None = None

    @property
    def ok(self) -> bool:
        return self.failure == FailureClass.NONE and self.status_code in {200, 203}


@dataclass(frozen=True)
class ParsedAttachment:
    url: str
    label: str | None = None


@dataclass(frozen=True)
class ParsedPage:
    page_number: int
    text: str
    char_start: int
    char_end: int


@dataclass(frozen=True)
class ParsedDocument:
    document_kind: str
    title: str | None
    text: str
    normalized_text: str
    links: tuple[str, ...]
    attachments: tuple[ParsedAttachment, ...]
    metadata: dict[str, str]
    pages: tuple[ParsedPage, ...]
    parser_version: str
    source_content_hash: str
    normalized_hash: str
    scan_detected: bool = False
    discovered_items: tuple[ListingItem, ...] = ()


@dataclass(frozen=True)
class ListingDiscovery:
    items: tuple[ListingItem, ...]
    fetch: FetchResult
    document: ParsedDocument


@dataclass(frozen=True)
class AttachmentResult:
    stable_item_key: str
    disposition: ItemDisposition
    failure: FailureClass = FailureClass.NONE
    observation_id: str | None = None
    raw_reference: str | None = None
    unresolved_gap: bool = False
    error_detail: str | None = None


@dataclass(frozen=True)
class CollectionResult:
    stable_item_key: str
    disposition: ItemDisposition
    failure: FailureClass = FailureClass.NONE
    source_item_id: str | None = None
    content_version_id: str | None = None
    observation_id: str | None = None
    raw_references: tuple[str, ...] = ()
    requests: int = 0
    response_bytes: int = 0
    fetch_seconds: float = 0.0
    parse_seconds: float = 0.0
    normalize_seconds: float = 0.0
    error_detail: str | None = None
    attachment_coverage: str = "not_applicable"
    attachment_results: tuple[AttachmentResult, ...] = ()
    unresolved_gap: bool = False
    coverage_state: str | None = None
    budget_exhausted: bool = False


class SourceAdapter(Protocol):
    policy: SourcePolicy
    capability: SourceCapability

    async def discover_listing(
        self, listing_url: str, *, mode: CollectionMode, request_budget: int | None = None
    ) -> ListingDiscovery: ...

    async def fetch_detail(
        self,
        item: ListingItem,
        *,
        mode: CollectionMode,
        etag: str | None = None,
        last_modified: str | None = None,
        request_budget: int | None = None,
    ) -> FetchResult: ...

    async def discover_pdf_attachments(
        self, detail: FetchResult, detail_url: str
    ) -> Sequence[ParsedAttachment]: ...

    async def ingest_manual(
        self,
        locator: str,
        payload: bytes,
        content_type: str,
        native_id: str | None = None,
    ) -> CollectionResult: ...
