from __future__ import annotations

import json
import time
from dataclasses import dataclass
from hashlib import sha256
from typing import Iterable
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.engine import Connection

from poc03_persistence.schema import collection_run, content_version, evidence_anchor, observation, raw_evidence
from poc03_persistence.service import (
    ObservationInput,
    create_evidence_anchor,
    create_normalized_data,
    create_raw_evidence,
    digest,
    get_or_create_content_version,
    get_or_create_observation,
    get_or_create_source_item,
    link_observation_content,
    now_utc,
)

from .adapter import AdapterFailure, GenericHTMLSourceAdapter
from .contracts import (
    AttachmentResult,
    CollectionMode,
    CollectionResult,
    FailureClass,
    FetchResult,
    ItemDisposition,
    ListingDiscovery,
    ListingItem,
    ParsedDocument,
)
from .ledger import collection_item_ledger, record_item, set_checkpoint
from .parser import ParseFailure, ParserIsolator
from .raw_store import LocalFilesystemRawEvidenceStore, RawArtifact, RawStoreError


@dataclass(frozen=True)
class _CachedRepresentation:
    stable_item_key: str
    resource_locator: str
    payload: bytes
    content_type: str
    etag: str | None
    last_modified: str | None
    source_item_id: UUID
    observation_id: UUID
    representation_observation_id: UUID
    raw_evidence_id: UUID
    content_version_id: UUID
    raw_reference: str


class CollectionPipeline:
    def __init__(
        self,
        conn: Connection,
        *,
        source_id: UUID,
        entry_point_id: UUID,
        collection_run_id: UUID,
        adapter: GenericHTMLSourceAdapter,
        raw_store: LocalFilesystemRawEvidenceStore,
        mode: CollectionMode,
        parser: ParserIsolator | None = None,
    ):
        self.conn = conn
        self.source_id = source_id
        self.entry_point_id = entry_point_id
        self.collection_run_id = collection_run_id
        self.adapter = adapter
        self.raw_store = raw_store
        self.mode = mode
        self.parser = parser or ParserIsolator()
        # Cache identity is the source-scoped stable item, not the locator.
        # Different items may legitimately share a locator during a run.
        self.validators: dict[str, tuple[str | None, str | None]] = {}
        self._validator_locators: dict[str, str] = {}
        self._representations: dict[str, _CachedRepresentation] = {}
        self._requests_used = 0
        self._attachments_used = 0
        self._processed_keys: set[str] = set()
        self._resolved_keys: set[str] = set()
        self.observed_at = conn.execute(
            select(collection_run.c.started_at).where(collection_run.c.id == collection_run_id)
        ).scalar_one()
        self._restore_cached_representations()

    def _restore_cached_representations(self) -> None:
        """Restore completed representations so conditional GET survives a new run.

        Validators are only safe to publish after the parent item and all of its
        attachments are complete. The ledger records that state, while the raw
        store remains the source of truth for verifying the representation bytes.
        If an older raw reference is unavailable, try an older completed row
        rather than publishing an unverifiable validator.
        """
        rows = self.conn.execute(
            select(
                collection_item_ledger.c.stable_item_key,
                collection_item_ledger.c.collection_run_id,
                collection_item_ledger.c.locator,
                collection_item_ledger.c.disposition,
                collection_item_ledger.c.unresolved_gap,
                collection_item_ledger.c.error_code,
                collection_item_ledger.c.etag,
                collection_item_ledger.c.last_modified,
                collection_item_ledger.c.source_item_id,
                collection_item_ledger.c.observation_id,
                collection_item_ledger.c.content_version_id,
                observation.c.locator.label("resource_locator"),
                observation.c.raw_evidence_id,
                raw_evidence.c.storage_key,
                raw_evidence.c.raw_hash,
                raw_evidence.c.size_bytes,
                raw_evidence.c.content_type,
                raw_evidence.c.availability_state,
            )
            .select_from(
                collection_item_ledger
                .join(collection_run, collection_item_ledger.c.collection_run_id == collection_run.c.id)
                .outerjoin(observation, collection_item_ledger.c.observation_id == observation.c.id)
                .outerjoin(raw_evidence, observation.c.raw_evidence_id == raw_evidence.c.id)
            )
            .where(
                collection_item_ledger.c.source_id == self.source_id,
                collection_run.c.entry_point_id == self.entry_point_id,
                collection_run.c.run_mode == self.mode.value,
                collection_item_ledger.c.item_kind == "content",
            )
            .order_by(
                collection_item_ledger.c.updated_at.desc(),
                collection_run.c.started_at.desc(),
                collection_item_ledger.c.id.desc(),
            )
        ).mappings()

        # A newer failure/unresolved row is authoritative. Never resurrect an
        # older representation merely because it has a usable validator.
        latest_by_item: dict[str, dict] = {}
        for row in rows:
            latest_by_item.setdefault(row["stable_item_key"], row)

        for row in latest_by_item.values():
            stable_item_key = row["stable_item_key"]
            if (
                row["unresolved_gap"] != "false"
                or row["disposition"] not in {
                    ItemDisposition.OBSERVED.value,
                    ItemDisposition.NOT_MODIFIED.value,
                }
                or row["error_code"] is not None
            ):
                continue
            if not all(
                row[key] is not None
                for key in (
                    "source_item_id",
                    "observation_id",
                    "content_version_id",
                    "storage_key",
                    "raw_hash",
                    "size_bytes",
                )
            ):
                continue
            if row["etag"] is None and row["last_modified"] is None:
                continue
            payload = self._read_verified_raw(row)
            if payload is None or not self._attachments_are_complete(
                parent_observation_id=self._representation_observation_id(row),
                parent_stable_item_key=stable_item_key,
            ):
                continue
            representation_observation_id = self._representation_observation_id(row)
            cached = _CachedRepresentation(
                stable_item_key=stable_item_key,
                resource_locator=row["resource_locator"] or row["locator"],
                payload=payload,
                content_type=row["content_type"] or "application/octet-stream",
                etag=row["etag"],
                last_modified=row["last_modified"],
                source_item_id=row["source_item_id"],
                observation_id=row["observation_id"],
                representation_observation_id=representation_observation_id,
                raw_evidence_id=row["raw_evidence_id"],
                content_version_id=row["content_version_id"],
                raw_reference=row["storage_key"],
            )
            self._representations[stable_item_key] = cached
            self.validators[stable_item_key] = (cached.etag, cached.last_modified)
            self._validator_locators[stable_item_key] = cached.resource_locator

    def _representation_observation_id(self, row) -> UUID:
        """Return the original completed observation behind a 304 ledger row.

        A 304 check has its own observation for the current collection run, but
        attachment coverage belongs to the original representation observation.
        The lookup is deliberately constrained to the same immutable content
        version so a newer representation cannot inherit an older attachment
        set.
        """
        if row["disposition"] != ItemDisposition.NOT_MODIFIED.value:
            return row["observation_id"]
        original = self.conn.execute(
            select(collection_item_ledger.c.observation_id)
            .where(
                collection_item_ledger.c.source_id == self.source_id,
                collection_item_ledger.c.stable_item_key == row["stable_item_key"],
                collection_item_ledger.c.item_kind == "content",
                collection_item_ledger.c.disposition == ItemDisposition.OBSERVED.value,
                collection_item_ledger.c.unresolved_gap == "false",
                collection_item_ledger.c.content_version_id == row["content_version_id"],
                collection_item_ledger.c.observation_id.is_not(None),
            )
            .order_by(collection_item_ledger.c.updated_at.desc(), collection_item_ledger.c.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        return original or row["observation_id"]

    def _read_verified_raw(self, row) -> bytes | None:
        if row["availability_state"] != "available":
            return None
        try:
            payload = self.raw_store.read_storage_key(row["storage_key"])
        except RawStoreError:
            return None
        if len(payload) != row["size_bytes"] or digest(payload) != row["raw_hash"]:
            return None
        return payload

    def _attachments_are_complete(
        self, *, parent_observation_id: UUID, parent_stable_item_key: str
    ) -> bool:
        rows = self.conn.execute(
            select(
                collection_item_ledger.c.disposition,
                collection_item_ledger.c.unresolved_gap,
                observation.c.raw_evidence_id,
                raw_evidence.c.storage_key,
                raw_evidence.c.raw_hash,
                raw_evidence.c.size_bytes,
                raw_evidence.c.availability_state,
            )
            .select_from(
                collection_item_ledger
                .outerjoin(observation, collection_item_ledger.c.observation_id == observation.c.id)
                .outerjoin(raw_evidence, observation.c.raw_evidence_id == raw_evidence.c.id)
            )
            .where(
                collection_item_ledger.c.source_id == self.source_id,
                collection_item_ledger.c.item_kind == "attachment",
                collection_item_ledger.c.parent_stable_item_key == parent_stable_item_key,
                collection_item_ledger.c.parent_observation_id == parent_observation_id,
            )
        ).mappings()
        for row in rows:
            if (
                row["disposition"] != ItemDisposition.OBSERVED.value
                or row["unresolved_gap"] != "false"
                or row["raw_evidence_id"] is None
                or row["storage_key"] is None
                or row["raw_hash"] is None
                or row["size_bytes"] is None
                or self._read_verified_raw(row) is None
            ):
                return False
        return True

    def _invalidate_cached_representation(self, item: ListingItem) -> None:
        self.validators.pop(item.stable_item_key, None)
        self._validator_locators.pop(item.stable_item_key, None)
        self._representations.pop(item.stable_item_key, None)

    @staticmethod
    def _stable_raw_key(source_key: str, stable_item_key: str, kind: str, payload: bytes) -> str:
        return f"{source_key}:{stable_item_key}:{kind}:{digest(payload)}"

    @staticmethod
    def _attachment_key(source_key: str, parent_key: str, locator: str) -> str:
        identity = f"{source_key}\0{parent_key}\0{locator}"
        return f"attachment:{sha256(identity.encode('utf-8')).hexdigest()}"

    def _remaining_requests(self) -> int:
        return max(0, self.adapter.policy.max_requests - self._requests_used)

    def _consume_fetch(self, response: FetchResult | None) -> None:
        if response is None:
            return
        consumed = response.request_count
        if consumed == 0 and (response.status_code is not None or response.failure != FailureClass.NONE):
            consumed = 1
        self._requests_used += consumed

    def _mark_processed(self, stable_item_key: str, *, resolved: bool) -> None:
        self._processed_keys.add(stable_item_key)
        if resolved:
            self._resolved_keys.add(stable_item_key)
        else:
            self._resolved_keys.discard(stable_item_key)

    def _raw_metadata_id(
        self,
        artifact: RawArtifact,
        payload: bytes,
        content_type: str,
    ) -> UUID:
        existing = self.conn.execute(
            select(raw_evidence.c.id).where(
                raw_evidence.c.storage_key == artifact.storage_key,
                raw_evidence.c.raw_hash == artifact.raw_hash,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing
        return create_raw_evidence(
            self.conn,
            source_id=self.source_id,
            payload=payload,
            storage_key=artifact.storage_key,
            content_type=content_type,
            availability_state="available",
        )

    def _source_item_id(self, item: ListingItem) -> UUID:
        return get_or_create_source_item(
            self.conn,
            source_id=self.source_id,
            native_id=item.native_id,
            canonical_url=item.detail_locator or item.locator,
        )

    def _observation(
        self,
        *,
        item: ListingItem,
        locator: str,
        raw_id: UUID | None,
        source_item_id: UUID | None,
        state: str,
        failure_reason: str | None,
        logical_identity: str,
    ) -> UUID:
        identity_payload = json.dumps(
            {
                "namespace": "poc01:logical-observation:v2",
                "source_id": str(self.source_id),
                "collection_run_id": str(self.collection_run_id),
                "stable_item_key": item.stable_item_key,
                "logical_identity": logical_identity,
            },
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        observation_key = f"poc01:observation:v2:{digest(identity_payload)}"
        return get_or_create_observation(
            self.conn,
            ObservationInput(
                observation_key=observation_key,
                source_id=self.source_id,
                entry_point_id=self.entry_point_id,
                collection_run_id=self.collection_run_id,
                locator=locator,
                observation_state=state,
                observed_at=self.observed_at,
                source_item_id=source_item_id,
                raw_evidence_id=raw_id,
                failure_reason=failure_reason,
            ),
        )

    def _persist_document(
        self,
        *,
        item: ListingItem,
        locator: str,
        payload: bytes,
        content_type: str,
        document: ParsedDocument,
        kind: str,
        raw_artifact: RawArtifact | None = None,
        raw_id: UUID | None = None,
    ) -> tuple[UUID, UUID, UUID, UUID, RawArtifact]:
        if raw_artifact is None:
            raw_key = self._stable_raw_key(
                self.adapter.policy.source_key, item.stable_item_key, kind, payload
            )
            artifact = self.raw_store.put(
                raw_key,
                payload,
                content_type=content_type,
                source_url=locator,
            )
        else:
            artifact = raw_artifact
        raw_id = raw_id or self._raw_metadata_id(artifact, payload, content_type)
        source_item_id = self._source_item_id(item)
        observation_id = self._observation(
            item=item,
            locator=locator,
            raw_id=raw_id,
            source_item_id=source_item_id,
            state="succeeded",
            failure_reason=None,
            logical_identity=f"{kind}:success:{artifact.raw_hash}",
        )
        content_id = get_or_create_content_version(
            self.conn,
            source_item_id=source_item_id,
            source_content_hash=document.source_content_hash,
        )
        link_id = link_observation_content(
            self.conn,
            observation_id=observation_id,
            content_version_id=content_id,
            link_kind="observed",
        )
        normalized_id = create_normalized_data(
            self.conn,
            observation_id=observation_id,
            content_version_id=content_id,
            observation_content_link_id=link_id,
            normalizer_version="poc01-normalizer-v1",
            normalized_text=document.normalized_text,
        )
        if document.pages:
            for page in document.pages:
                if document.normalized_text[page.char_start : page.char_end] != page.text:
                    raise ValueError("PDF page provenance does not match normalized text")
                create_evidence_anchor(
                    self.conn,
                    observation_id=observation_id,
                    raw_evidence_id=raw_id,
                    content_version_id=content_id,
                    normalized_data_id=normalized_id,
                    observation_content_link_id=link_id,
                    locator=f"page:{page.page_number}",
                    evidence_kind="pdf_text",
                    page_number=page.page_number,
                    char_start=page.char_start,
                    char_end=page.char_end,
                    quote_hash=digest(page.text),
                )
        else:
            create_evidence_anchor(
                self.conn,
                observation_id=observation_id,
                raw_evidence_id=raw_id,
                content_version_id=content_id,
                normalized_data_id=normalized_id,
                observation_content_link_id=link_id,
                locator="document",
                evidence_kind="document_text",
                quote_hash=document.normalized_hash,
            )
        return source_item_id, observation_id, content_id, normalized_id, artifact

    def _record_failure(
        self,
        *,
        item: ListingItem,
        locator: str,
        failure: FailureClass,
        detail: str,
        response: FetchResult | None = None,
        source_item_id: UUID | None = None,
        raw_id: UUID | None = None,
        raw_reference: str | None = None,
        suffix: str = "detail",
        item_kind: str = "content",
        parent_stable_item_key: str | None = None,
        parent_observation_id: UUID | None = None,
    ) -> CollectionResult:
        state = "access_limited" if failure in {FailureClass.BLOCKED, FailureClass.PERMISSION_LOST, FailureClass.SOURCE_POLICY_BLOCKED} else (
            "partial" if failure in {FailureClass.SCAN_DETECTED, FailureClass.RESOURCE_LIMIT} else "failed"
        )
        logical_phase = "processing" if raw_id is not None else "fetch"
        logical_identity = f"{suffix}:{logical_phase}:{failure.value}:{raw_id or locator}"
        observation_id = self._observation(
            item=item,
            locator=locator,
            raw_id=raw_id,
            source_item_id=source_item_id,
            state=state,
            failure_reason=f"{failure.value}: {detail}",
            logical_identity=logical_identity,
        )
        disposition = (
            ItemDisposition.BLOCKED.value
            if failure in {FailureClass.BLOCKED, FailureClass.PERMISSION_LOST, FailureClass.SOURCE_POLICY_BLOCKED}
            else ItemDisposition.NEEDS_REVIEW.value
            if failure in {FailureClass.SCAN_DETECTED, FailureClass.RESOURCE_LIMIT, FailureClass.STORAGE_CORRUPT}
            else ItemDisposition.FAILED_RETRYABLE.value
        )
        record_item(
            self.conn,
            source_id=self.source_id,
            collection_run_id=self.collection_run_id,
            stable_item_key=item.stable_item_key,
            item_kind=item_kind,
            parent_stable_item_key=parent_stable_item_key,
            parent_observation_id=parent_observation_id,
            locator=locator,
            disposition=disposition,
            error_code=failure.value,
            error_detail=detail,
            source_item_id=source_item_id,
            observation_id=observation_id,
            response_status=response.status_code if response else None,
            response_bytes=response.response_bytes if response else None,
            unresolved_gap=True,
        )
        self._mark_processed(item.stable_item_key, resolved=False)
        requests = response.request_count if response and response.request_count else 0
        return CollectionResult(
            stable_item_key=item.stable_item_key,
            disposition=ItemDisposition(disposition),
            failure=failure,
            source_item_id=str(source_item_id) if source_item_id else None,
            observation_id=str(observation_id),
            raw_references=(raw_reference,) if raw_reference else (),
            requests=requests,
            response_bytes=response.response_bytes if response else 0,
            unresolved_gap=True,
            attachment_coverage="unresolved" if item_kind == "attachment" else "not_applicable",
            error_detail=detail,
        )

    def _record_listing_evidence(
        self,
        listing_url: str,
        response: FetchResult,
        *,
        document: ParsedDocument | None,
        failure: FailureClass = FailureClass.NONE,
        detail: str | None = None,
    ) -> None:
        listing_key = f"listing:{digest(listing_url)}"
        listing_item = ListingItem(stable_item_key=listing_key, locator=listing_url, detail_locator=listing_url)
        raw_id: UUID | None = None
        raw_reference: str | None = None
        if response.content:
            try:
                artifact = self.raw_store.put(
                    self._stable_raw_key(self.adapter.policy.source_key, listing_key, "listing", response.content),
                    response.content,
                    content_type=response.content_type or "text/html",
                    source_url=listing_url,
                )
                raw_id = self._raw_metadata_id(artifact, response.content, response.content_type or "text/html")
                raw_reference = artifact.storage_key
            except RawStoreError as exc:
                failure = FailureClass.STORAGE_ERROR
                detail = str(exc)
        if failure == FailureClass.NONE and document is not None:
            observation_id = self._observation(
                item=listing_item,
                locator=listing_url,
                raw_id=raw_id,
                source_item_id=None,
                state="succeeded",
                failure_reason=None,
                logical_identity=f"listing:success:{digest(response.content)}",
            )
            record_item(
                self.conn,
                source_id=self.source_id,
                collection_run_id=self.collection_run_id,
                stable_item_key=listing_key,
                item_kind="listing",
                locator=listing_url,
                disposition=ItemDisposition.OBSERVED.value,
                observation_id=observation_id,
                response_status=response.status_code,
                response_bytes=response.response_bytes,
                unresolved_gap=False,
            )
            self._mark_processed(listing_key, resolved=True)
            return
        self._record_failure(
            item=listing_item,
            locator=listing_url,
            failure=failure or FailureClass.UNKNOWN,
            detail=detail or "listing processing failed",
            response=response,
            raw_id=raw_id,
            raw_reference=raw_reference,
            suffix="listing",
            item_kind="listing",
        )

    async def _collect_attachment(
        self,
        *,
        parent: ListingItem,
        parent_observation_id: UUID,
        attachment_url: str,
        label: str | None,
    ) -> AttachmentResult:
        stable_item_key = self._attachment_key(
            self.adapter.policy.source_key,
            parent.stable_item_key,
            attachment_url,
        )
        pdf_item = ListingItem(
            stable_item_key=stable_item_key,
            locator=attachment_url,
            detail_locator=attachment_url,
            native_id=stable_item_key,
            title=label,
        )
        base_failure_kwargs = {
            "item": pdf_item,
            "locator": attachment_url,
            "suffix": "attachment",
            "item_kind": "attachment",
            "parent_stable_item_key": parent.stable_item_key,
            "parent_observation_id": parent_observation_id,
        }
        if self.adapter.policy.max_depth < 2:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=FailureClass.BUDGET_EXCEEDED,
                detail="attachment exceeds configured crawl depth",
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        try:
            self.adapter.authorize(self.mode, "pdf_attachment")
            self.adapter.validate_source_locator(attachment_url)
        except AdapterFailure as exc:
            result = self._record_failure(**base_failure_kwargs, failure=exc.failure, detail=exc.detail)
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        if self._attachments_used >= self.adapter.policy.max_attachments:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=FailureClass.BUDGET_EXCEEDED,
                detail="collection attachment budget exhausted",
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        if self._remaining_requests() <= 0:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=FailureClass.BUDGET_EXCEEDED,
                detail="collection request budget exhausted",
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        self._attachments_used += 1
        pdf = await self.adapter.fetcher.get(
            attachment_url,
            max_response_bytes=self.adapter.policy.max_attachment_bytes,
            request_budget=self._remaining_requests(),
        )
        self._consume_fetch(pdf)
        if not pdf.ok:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=pdf.failure,
                detail=pdf.error_detail or "attachment fetch failed",
                response=pdf,
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        pdf_raw_id: UUID | None = None
        pdf_raw_reference: str | None = None
        try:
            pdf_raw_artifact = self.raw_store.put(
                self._stable_raw_key(self.adapter.policy.source_key, stable_item_key, "pdf", pdf.content),
                pdf.content,
                content_type=pdf.content_type or "application/pdf",
                source_url=pdf.url,
            )
            pdf_raw_id = self._raw_metadata_id(pdf_raw_artifact, pdf.content, pdf.content_type or "application/pdf")
            pdf_raw_reference = pdf_raw_artifact.storage_key
        except RawStoreError as exc:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=FailureClass.STORAGE_ERROR,
                detail=str(exc),
                response=pdf,
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, unresolved_gap=True, error_detail=result.error_detail)
        try:
            pdf_document = self.parser.parse(
                pdf.content,
                content_type=pdf.content_type,
                base_url=pdf.url,
            )
        except ParseFailure as exc:
            result = self._record_failure(
                **base_failure_kwargs,
                failure=exc.failure,
                detail=exc.detail,
                response=pdf,
                source_item_id=self._source_item_id(pdf_item),
                raw_id=pdf_raw_id,
                raw_reference=pdf_raw_reference,
            )
            return AttachmentResult(stable_item_key, result.disposition, result.failure, result.observation_id, pdf_raw_reference, unresolved_gap=True, error_detail=result.error_detail)
        source_item_id, observation_id, content_id, _, artifact = self._persist_document(
            item=pdf_item,
            locator=pdf.url,
            payload=pdf.content,
            content_type=pdf.content_type or "application/pdf",
            document=pdf_document,
            kind="pdf",
            raw_artifact=pdf_raw_artifact,
            raw_id=pdf_raw_id,
        )
        record_item(
            self.conn,
            source_id=self.source_id,
            collection_run_id=self.collection_run_id,
            stable_item_key=stable_item_key,
            item_kind="attachment",
            parent_stable_item_key=parent.stable_item_key,
            parent_observation_id=parent_observation_id,
            locator=attachment_url,
            disposition=ItemDisposition.OBSERVED.value,
            source_item_id=source_item_id,
            observation_id=observation_id,
            content_version_id=content_id,
            response_status=pdf.status_code,
            response_bytes=pdf.response_bytes,
            unresolved_gap=False,
        )
        self._mark_processed(stable_item_key, resolved=True)
        return AttachmentResult(
            stable_item_key=stable_item_key,
            disposition=ItemDisposition.OBSERVED,
            observation_id=str(observation_id),
            raw_reference=artifact.storage_key,
            unresolved_gap=False,
        )

    async def collect_item(self, item: ListingItem) -> CollectionResult:
        started = time.monotonic()
        request_start = self._requests_used
        locator = item.detail_locator or item.locator
        if self.adapter.policy.max_depth < 1:
            result = self._record_failure(
                item=item,
                locator=locator,
                failure=FailureClass.BUDGET_EXCEEDED,
                detail="detail fetch exceeds configured crawl depth",
            )
            return result
        try:
            self.adapter.authorize(self.mode, "detail")
        except AdapterFailure as exc:
            return self._record_failure(item=item, locator=locator, failure=exc.failure, detail=exc.detail)
        cached_for_item = self._representations.get(item.stable_item_key)
        if cached_for_item is not None and cached_for_item.resource_locator != locator:
            # A native ID can legitimately move to a different resource. Never
            # send a validator or reuse bytes from the old representation by
            # stable item identity alone.
            self._invalidate_cached_representation(item)
            cached_for_item = None
        if self._validator_locators.get(item.stable_item_key) == locator:
            etag, last_modified = self.validators.get(item.stable_item_key, (None, None))
        else:
            etag, last_modified = (None, None)
        try:
            detail = await self.adapter.fetch_detail(
                item,
                mode=self.mode,
                etag=etag,
                last_modified=last_modified,
                request_budget=self._remaining_requests(),
            )
        except AdapterFailure as exc:
            self._invalidate_cached_representation(item)
            return self._record_failure(
                item=item,
                locator=locator,
                failure=exc.failure,
                detail=exc.detail,
                response=exc.response,
            )
        self._consume_fetch(detail)
        if detail.status_code == 304:
            cached = self._representations.get(item.stable_item_key)
            cached_payload: bytes | None = None
            if cached is not None:
                try:
                    cached_payload = self.raw_store.read_storage_key(cached.raw_reference)
                except RawStoreError:
                    cached_payload = None
            cache_is_valid = (
                cached is not None
                and cached_payload == cached.payload
                and self._attachments_are_complete(
                    parent_observation_id=cached.representation_observation_id,
                    parent_stable_item_key=item.stable_item_key,
                )
            )
            if not cache_is_valid:
                self._invalidate_cached_representation(item)
                # A validator is not evidence of completed processing.  If the
                # previous representation is missing/corrupt, recover with an
                # unconditional fetch; a second 304 remains unresolved.
                detail = await self.adapter.fetch_detail(
                    item,
                    mode=self.mode,
                    etag=None,
                    last_modified=None,
                    request_budget=self._remaining_requests(),
                )
                self._consume_fetch(detail)
                if detail.status_code == 304:
                    return self._record_failure(
                        item=item,
                        locator=locator,
                        failure=FailureClass.NOT_MODIFIED_UNAVAILABLE,
                        detail="HTTP 304 recovery fetch still has no valid representation",
                        response=detail,
                    )
                if not detail.ok:
                    return self._record_failure(
                        item=item,
                        locator=locator,
                        failure=detail.failure,
                        detail=detail.error_detail or "304 recovery fetch failed",
                        response=detail,
                    )
            else:
                check_observation_id = self._observation(
                    item=item,
                    locator=cached.resource_locator,
                    raw_id=cached.raw_evidence_id,
                    source_item_id=cached.source_item_id,
                    state="succeeded",
                    failure_reason=None,
                    logical_identity=(
                        f"html:not-modified:{cached.raw_evidence_id}:"
                        f"{cached.content_version_id}"
                    ),
                )
                link_observation_content(
                    self.conn,
                    observation_id=check_observation_id,
                    content_version_id=cached.content_version_id,
                    link_kind="observed",
                )
                record_item(
                    self.conn,
                    source_id=self.source_id,
                    collection_run_id=self.collection_run_id,
                    stable_item_key=item.stable_item_key,
                    item_kind="content",
                    locator=locator,
                    disposition=ItemDisposition.NOT_MODIFIED.value,
                    source_item_id=cached.source_item_id,
                    observation_id=check_observation_id,
                    content_version_id=cached.content_version_id,
                    etag=detail.etag or cached.etag,
                    last_modified=detail.last_modified or cached.last_modified,
                    response_status=detail.status_code,
                    response_bytes=0,
                    unresolved_gap=False,
                )
                self._mark_processed(item.stable_item_key, resolved=True)
                self._representations[item.stable_item_key] = _CachedRepresentation(
                    stable_item_key=cached.stable_item_key,
                    resource_locator=cached.resource_locator,
                    payload=cached.payload,
                    content_type=cached.content_type,
                    etag=detail.etag or cached.etag,
                    last_modified=detail.last_modified or cached.last_modified,
                    source_item_id=cached.source_item_id,
                    observation_id=check_observation_id,
                    representation_observation_id=cached.representation_observation_id,
                    raw_evidence_id=cached.raw_evidence_id,
                    content_version_id=cached.content_version_id,
                    raw_reference=cached.raw_reference,
                )
                return CollectionResult(
                    stable_item_key=item.stable_item_key,
                    disposition=ItemDisposition.NOT_MODIFIED,
                    source_item_id=str(cached.source_item_id),
                    observation_id=str(check_observation_id),
                    content_version_id=str(cached.content_version_id),
                    requests=self._requests_used - request_start,
                    fetch_seconds=time.monotonic() - started,
                    attachment_coverage="complete",
                    coverage_state="covered",
                    raw_references=(cached.raw_reference,),
                )
        if not detail.ok:
            self._invalidate_cached_representation(item)
            return self._record_failure(
                item=item,
                locator=locator,
                failure=detail.failure,
                detail=detail.error_detail or "detail fetch failed",
                response=detail,
            )
        parse_started = time.monotonic()
        source_item_id = self._source_item_id(item)
        raw_id: UUID | None = None
        raw_reference: str | None = None
        try:
            raw_artifact = self.raw_store.put(
                self._stable_raw_key(self.adapter.policy.source_key, item.stable_item_key, "html", detail.content),
                detail.content,
                content_type=detail.content_type or "application/octet-stream",
                source_url=detail.url,
            )
            raw_id = self._raw_metadata_id(raw_artifact, detail.content, detail.content_type or "application/octet-stream")
            raw_reference = raw_artifact.storage_key
        except RawStoreError as exc:
            self._invalidate_cached_representation(item)
            return self._record_failure(
                item=item,
                locator=detail.url,
                failure=FailureClass.STORAGE_ERROR,
                detail=str(exc),
                response=detail,
                source_item_id=source_item_id,
            )
        try:
            document = self.parser.parse(
                detail.content,
                content_type=detail.content_type,
                base_url=detail.url,
            )
        except ParseFailure as exc:
            self._invalidate_cached_representation(item)
            return self._record_failure(
                item=item,
                locator=detail.url,
                failure=exc.failure,
                detail=exc.detail,
                response=detail,
                source_item_id=source_item_id,
                raw_id=raw_id,
                raw_reference=raw_reference,
            )
        source_item_id, observation_id, content_id, _, artifact = self._persist_document(
            item=item,
            locator=detail.url,
            payload=detail.content,
            content_type=detail.content_type or "application/octet-stream",
            document=document,
            kind="html",
            raw_artifact=raw_artifact,
            raw_id=raw_id,
        )
        attachment_results: list[AttachmentResult] = []
        for attachment in document.attachments:
            attachment_results.append(
                await self._collect_attachment(
                    parent=item,
                    parent_observation_id=observation_id,
                    attachment_url=attachment.url,
                    label=attachment.label,
                )
            )
        unresolved_attachments = any(result.unresolved_gap for result in attachment_results)
        attachment_coverage = "complete" if not unresolved_attachments else "partial"
        if unresolved_attachments:
            self._invalidate_cached_representation(item)
        parent_error = None if not unresolved_attachments else "attachment_unresolved"
        parent_error_detail = None if not unresolved_attachments else "; ".join(
            f"{result.stable_item_key}: {result.failure.value}" for result in attachment_results if result.unresolved_gap
        )
        record_item(
            self.conn,
            source_id=self.source_id,
            collection_run_id=self.collection_run_id,
            stable_item_key=item.stable_item_key,
            item_kind="content",
            locator=locator,
            disposition=ItemDisposition.OBSERVED.value,
            error_code=parent_error,
            error_detail=parent_error_detail,
            source_item_id=source_item_id,
            observation_id=observation_id,
            content_version_id=content_id,
            etag=detail.etag,
            last_modified=detail.last_modified,
            response_status=detail.status_code,
            response_bytes=detail.response_bytes,
            unresolved_gap=unresolved_attachments,
        )
        self._mark_processed(item.stable_item_key, resolved=not unresolved_attachments)
        if not unresolved_attachments:
            self.validators[item.stable_item_key] = (detail.etag, detail.last_modified)
            self._validator_locators[item.stable_item_key] = detail.url
            self._representations[item.stable_item_key] = _CachedRepresentation(
                stable_item_key=item.stable_item_key,
                resource_locator=detail.url,
                payload=detail.content,
                content_type=detail.content_type or "application/octet-stream",
                etag=detail.etag,
                last_modified=detail.last_modified,
                source_item_id=source_item_id,
                observation_id=observation_id,
                representation_observation_id=observation_id,
                raw_evidence_id=raw_id,
                content_version_id=content_id,
                raw_reference=artifact.storage_key,
            )
        return CollectionResult(
            stable_item_key=item.stable_item_key,
            disposition=ItemDisposition.OBSERVED,
            source_item_id=str(source_item_id),
            observation_id=str(observation_id),
            content_version_id=str(content_id),
            raw_references=tuple(
                [artifact.storage_key]
                + [result.raw_reference for result in attachment_results if result.raw_reference]
            ),
            requests=self._requests_used - request_start,
            response_bytes=detail.response_bytes,
            fetch_seconds=time.monotonic() - started,
            parse_seconds=time.monotonic() - parse_started,
            attachment_coverage=attachment_coverage,
            attachment_results=tuple(attachment_results),
            unresolved_gap=unresolved_attachments,
            coverage_state="partial" if unresolved_attachments else "covered",
        )

    async def collect_listing(self, listing_url: str) -> tuple[CollectionResult, ...]:
        try:
            discovery = await self.adapter.discover_listing(
                listing_url,
                mode=self.mode,
                request_budget=self._remaining_requests(),
            )
            self._consume_fetch(discovery.fetch)
            self._record_listing_evidence(listing_url, discovery.fetch, document=discovery.document)
        except AdapterFailure as exc:
            self._consume_fetch(exc.response)
            if exc.response is not None and exc.response.content:
                self._record_listing_evidence(
                    listing_url,
                    exc.response,
                    document=None,
                    failure=exc.failure,
                    detail=exc.detail,
                )
            else:
                listing_item = ListingItem(stable_item_key=f"listing:{digest(listing_url)}", locator=listing_url)
                self._record_failure(
                    item=listing_item,
                    locator=listing_url,
                    failure=exc.failure,
                    detail=exc.detail,
                    response=exc.response,
                    suffix="listing",
                    item_kind="listing",
                )
            set_checkpoint(
                self.conn,
                source_id=self.source_id,
                entry_point_id=self.entry_point_id,
                mode=self.mode.value,
                cursor=None,
                last_stable_item_key=None,
                coverage_state="blocked" if exc.failure in {FailureClass.BLOCKED, FailureClass.PERMISSION_LOST, FailureClass.SOURCE_POLICY_BLOCKED} else "partial",
                unresolved_gap=True,
                resolved_stable_item_keys=self._resolved_keys,
            )
            return (
                CollectionResult(
                    stable_item_key=f"listing:{listing_url}",
                    disposition=ItemDisposition.FAILED_RETRYABLE,
                    failure=exc.failure,
                    unresolved_gap=True,
                    coverage_state="partial",
                    error_detail=exc.detail,
                ),
            )

        discovered = discovery.items
        unique: list[ListingItem] = []
        seen: set[str] = set()
        for item in discovered:
            if item.stable_item_key not in seen:
                seen.add(item.stable_item_key)
                unique.append(item)
        truncated = len(unique) > self.adapter.policy.max_items
        selected = unique[: self.adapter.policy.max_items]
        for skipped in unique[self.adapter.policy.max_items :]:
            self._record_failure(
                item=skipped,
                locator=skipped.detail_locator or skipped.locator,
                failure=FailureClass.BUDGET_EXCEEDED,
                detail="listing item budget exhausted before detail fetch",
                suffix="listing-item",
                item_kind="listing_item",
            )
        results = [await self.collect_item(item) for item in selected]
        unresolved = truncated or any(result.unresolved_gap for result in results)
        coverage_state = "partial" if unresolved else "covered"
        set_checkpoint(
            self.conn,
            source_id=self.source_id,
            entry_point_id=self.entry_point_id,
            mode=self.mode.value,
            cursor=selected[-1].stable_item_key if selected else None,
            last_stable_item_key=selected[-1].stable_item_key if selected else None,
            coverage_state=coverage_state,
            unresolved_gap=unresolved,
            resolved_stable_item_keys=self._resolved_keys,
        )
        return tuple(results)

    async def ingest_manual(
        self,
        *,
        locator: str,
        payload: bytes,
        content_type: str,
        native_id: str | None = None,
    ) -> CollectionResult:
        self.adapter.authorize(CollectionMode.MANUAL, "manual")
        item = ListingItem(
            stable_item_key=f"manual:{native_id or sha256(locator.encode()).hexdigest()}",
            locator=locator,
            detail_locator=locator,
            native_id=native_id,
        )
        started = time.monotonic()
        raw_id: UUID | None = None
        raw_reference: str | None = None
        try:
            raw_artifact = self.raw_store.put(
                self._stable_raw_key(self.adapter.policy.source_key, item.stable_item_key, "manual", payload),
                payload,
                content_type=content_type,
                source_url=locator,
            )
            raw_id = self._raw_metadata_id(raw_artifact, payload, content_type)
            raw_reference = raw_artifact.storage_key
        except RawStoreError as exc:
            return self._record_failure(item=item, locator=locator, failure=FailureClass.STORAGE_ERROR, detail=str(exc))
        try:
            document = self.parser.parse(payload, content_type=content_type, base_url=locator)
            source_item_id, observation_id, content_id, _, artifact = self._persist_document(
                item=item,
                locator=locator,
                payload=payload,
                content_type=content_type,
                document=document,
                kind="manual",
                raw_artifact=raw_artifact,
                raw_id=raw_id,
            )
        except ParseFailure as exc:
            return self._record_failure(
                item=item,
                locator=locator,
                failure=exc.failure,
                detail=exc.detail,
                source_item_id=self._source_item_id(item),
                raw_id=raw_id,
                raw_reference=raw_reference,
            )
        record_item(
            self.conn,
            source_id=self.source_id,
            collection_run_id=self.collection_run_id,
            stable_item_key=item.stable_item_key,
            item_kind="manual",
            locator=locator,
            disposition=ItemDisposition.OBSERVED.value,
            source_item_id=source_item_id,
            observation_id=observation_id,
            content_version_id=content_id,
            response_status=200,
            response_bytes=len(payload),
            unresolved_gap=False,
        )
        self._mark_processed(item.stable_item_key, resolved=True)
        return CollectionResult(
            stable_item_key=item.stable_item_key,
            disposition=ItemDisposition.OBSERVED,
            source_item_id=str(source_item_id),
            observation_id=str(observation_id),
            content_version_id=str(content_id),
            raw_references=(artifact.storage_key,),
            requests=0,
            response_bytes=len(payload),
            fetch_seconds=0.0,
            parse_seconds=time.monotonic() - started,
            attachment_coverage="complete",
            coverage_state="covered",
        )
