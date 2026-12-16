from __future__ import annotations

import asyncio
from dataclasses import replace
from uuid import UUID

from sqlalchemy import func, select

from poc03_persistence.schema import (
    content_version,
    evidence_anchor,
    normalized_data,
    observation,
    raw_evidence,
    source_item,
)
from poc03_persistence.service import create_collection_run

from poc01_collection.adapter import GenericHTMLSourceAdapter
from poc01_collection.contracts import (
    CollectionMode,
    FailureClass,
    ItemDisposition,
    ListingItem,
    SourceCapability,
    SourcePolicy,
)
from poc01_collection.fetcher import HTTPFetcher
from poc01_collection.ledger import collection_checkpoint, collection_item_ledger
from poc01_collection.pipeline import CollectionPipeline
from poc01_collection.parser import ParseFailure
from poc01_collection.raw_store import LocalFilesystemRawEvidenceStore, RawStoreError
from poc01_collection.security import URLSecurityPolicy
from poc01_collection.registry import HANOI_PORTAL


def make_adapter(base: str, policy: URLSecurityPolicy) -> GenericHTMLSourceAdapter:
    source_policy = replace(
        HANOI_PORTAL,
        source_key="GOV-HN-01-local-fixture",
        allowed_hosts=frozenset({"127.0.0.1"}),
        permission_state="synthetic_local_fixture",
        terms_state="synthetic_local_fixture",
        max_items=10,
    )
    return GenericHTMLSourceAdapter(
        source_policy,
        SourceCapability(listing=True, detail=True, pdf_attachment=True, manual_ingestion=True),
        fetcher=HTTPFetcher(policy, max_response_bytes=100_000),
    )


def test_vertical_slice_listing_detail_pdf_raw_normalize_and_provenance(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        results = asyncio.run(pipeline.collect_listing(f"{base}/listing"))
        assert [result.disposition for result in results] == [
            ItemDisposition.OBSERVED,
            ItemDisposition.OBSERVED,
        ]
        assert all(result.failure == FailureClass.NONE for result in results)
        assert len({result.stable_item_key for result in results}) == 2
        assert conn.scalar(select(func.count()).select_from(source_item)) == 3
        assert conn.scalar(select(func.count()).select_from(raw_evidence)) == 4
        assert conn.scalar(select(func.count()).select_from(content_version)) == 3
        assert conn.scalar(select(func.count()).select_from(normalized_data)) == 3
        assert conn.scalar(select(func.count()).select_from(evidence_anchor)) == 4
        checkpoint = conn.execute(select(collection_checkpoint)).one()._mapping
        assert checkpoint["coverage_state"] == "covered"
        assert checkpoint["unresolved_gap"] == "false"
        assert pipeline.raw_store.reconcile() == []


def test_fetch_failure_is_recorded_without_fake_source_item(engine, source_context, fixture_server, tmp_path):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="failed-before-identity",
        locator=f"{base}/status/403",
        detail_locator=f"{base}/status/403",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.INCREMENTAL,
        )
        result = asyncio.run(pipeline.collect_item(item))
        row = conn.execute(select(observation)).one()._mapping
        ledger = conn.execute(select(collection_item_ledger)).one()._mapping
        assert result.failure == FailureClass.PERMISSION_LOST
        assert row["source_item_id"] is None
        assert row["raw_evidence_id"] is None
        assert ledger["disposition"] == ItemDisposition.BLOCKED.value


def test_unapproved_official_source_is_fail_closed_before_any_outbound_request(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    adapter = GenericHTMLSourceAdapter(
        HANOI_PORTAL,
        SourceCapability(listing=True, detail=True, pdf_attachment=True),
        fetcher=HTTPFetcher(
            URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )
        ),
    )
    with engine.begin() as conn:
        results = asyncio.run(
            CollectionPipeline(
                conn,
                source_id=source_id,
                entry_point_id=entry_id,
                collection_run_id=run_id,
                adapter=adapter,
                raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
                mode=CollectionMode.BACKFILL,
            ).collect_listing(f"{base}/listing")
        )
        assert results[0].failure == FailureClass.PERMISSION_LOST
        assert state.request_paths == []
        ledger = conn.execute(select(collection_item_ledger)).one()._mapping
        assert ledger["error_code"] == FailureClass.PERMISSION_LOST.value


def test_scan_pdf_keeps_raw_evidence_and_failure_disposition(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="scan-item",
        locator=f"{base}/detail/scan",
        detail_locator=f"{base}/detail/scan",
        native_id="HN-SCAN",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        result = asyncio.run(pipeline.collect_item(item))
        assert result.disposition == ItemDisposition.OBSERVED
        failed_ledger = conn.execute(
            select(collection_item_ledger).where(
                collection_item_ledger.c.parent_stable_item_key == "scan-item",
                collection_item_ledger.c.item_kind == "attachment",
            )
        ).one()._mapping
        failed_observation = conn.execute(
            select(observation).where(observation.c.id == failed_ledger["observation_id"])
        ).one()._mapping
        assert failed_ledger["error_code"] == FailureClass.SCAN_DETECTED.value
        assert failed_observation["raw_evidence_id"] is not None
        raw_row = conn.execute(
            select(raw_evidence).where(raw_evidence.c.id == failed_observation["raw_evidence_id"])
        ).one()._mapping
        raw_path = pipeline.raw_store.root / raw_row["storage_key"].removeprefix("local://")
        assert raw_path.read_bytes().startswith(b"%PDF-")
        assert raw_row["availability_state"] == "available"
        assert raw_row["content_type"] == "application/pdf"
        assert conn.scalar(select(func.count()).select_from(source_item)) == 2
        assert conn.scalar(select(func.count()).select_from(raw_evidence)) == 2


def test_multiple_attachments_have_independent_identity_and_partial_coverage(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        results = asyncio.run(pipeline.collect_listing(f"{base}/listing-multi"))
        result = results[0]
        assert result.disposition == ItemDisposition.OBSERVED
        assert result.attachment_coverage == "partial"
        assert result.unresolved_gap is True
        assert len(result.attachment_results) == 2
        assert sum(not item.unresolved_gap for item in result.attachment_results) == 1
        assert sum(item.unresolved_gap for item in result.attachment_results) == 1
        assert len({item.stable_item_key for item in result.attachment_results}) == 2
        ledgers = conn.execute(
            select(collection_item_ledger).where(
                collection_item_ledger.c.item_kind == "attachment"
            )
        ).mappings().all()
        assert len(ledgers) == 2
        assert all(row["parent_stable_item_key"] == result.stable_item_key for row in ledgers)
        assert all(row["parent_observation_id"] == UUID(result.observation_id) for row in ledgers)
        checkpoint = conn.execute(select(collection_checkpoint)).one()._mapping
        assert checkpoint["coverage_state"] == "partial"
        assert checkpoint["unresolved_gap"] == "true"


def test_listing_item_budget_records_unresolved_gap_and_partial_checkpoint(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    adapter = make_adapter(base, URLSecurityPolicy(
        allowed_hosts=frozenset({"127.0.0.1"}),
        allow_local_test=True,
        allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
    ))
    adapter.policy = replace(adapter.policy, max_items=1)
    with engine.begin() as conn:
        results = asyncio.run(
            CollectionPipeline(
                conn,
                source_id=source_id,
                entry_point_id=entry_id,
                collection_run_id=run_id,
                adapter=adapter,
                raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
                mode=CollectionMode.BACKFILL,
            ).collect_listing(f"{base}/listing-budget")
        )
        assert len(results) == 1
        budget_rows = conn.execute(
            select(collection_item_ledger).where(
                collection_item_ledger.c.item_kind == "listing_item",
                collection_item_ledger.c.error_code == FailureClass.BUDGET_EXCEEDED.value,
            )
        ).mappings().all()
        assert len(budget_rows) == 1
        checkpoint = conn.execute(select(collection_checkpoint)).one()._mapping
        assert checkpoint["coverage_state"] == "partial"
        assert checkpoint["unresolved_gap"] == "true"


def test_collection_request_budget_stops_detail_requests_and_checkpoint_is_partial(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    adapter = make_adapter(
        base,
        URLSecurityPolicy(
            allowed_hosts=frozenset({"127.0.0.1"}),
            allow_local_test=True,
            allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
        ),
    )
    adapter.policy = replace(adapter.policy, max_requests=1)
    with engine.begin() as conn:
        results = asyncio.run(
            CollectionPipeline(
                conn,
                source_id=source_id,
                entry_point_id=entry_id,
                collection_run_id=run_id,
                adapter=adapter,
                raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
                mode=CollectionMode.BACKFILL,
            ).collect_listing(f"{base}/listing-budget")
        )
        assert len(results) == 2
        assert all(result.failure == FailureClass.BUDGET_EXCEEDED for result in results)
        assert state.request_paths == ["/listing-budget"]
        checkpoint = conn.execute(select(collection_checkpoint)).one()._mapping
        assert checkpoint["coverage_state"] == "partial"
        assert checkpoint["unresolved_gap"] == "true"


def test_new_successful_run_does_not_clear_unprocessed_prior_gap(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, first_run_id = source_context
    local_url_policy = URLSecurityPolicy(
        allowed_hosts=frozenset({"127.0.0.1"}),
        allow_local_test=True,
        allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
    )
    first_adapter = make_adapter(base, local_url_policy)
    first_adapter.policy = replace(first_adapter.policy, max_items=1)
    with engine.begin() as conn:
        first_pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=first_run_id,
            adapter=first_adapter,
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path / "first"),
            mode=CollectionMode.BACKFILL,
        )
        asyncio.run(first_pipeline.collect_listing(f"{base}/listing-budget"))
        prior_gap_rows = conn.execute(
            select(collection_item_ledger).where(
                collection_item_ledger.c.collection_run_id == first_run_id,
                collection_item_ledger.c.unresolved_gap == "true",
            )
        ).mappings().all()
        assert prior_gap_rows
        second_run_id = create_collection_run(
            conn, source_id=source_id, entry_point_id=entry_id, mode="backfill"
        )
        second_pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=second_run_id,
            adapter=make_adapter(base, local_url_policy),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path / "second"),
            mode=CollectionMode.BACKFILL,
        )
        asyncio.run(second_pipeline.collect_listing(f"{base}/listing"))
        checkpoint = conn.execute(select(collection_checkpoint)).one()._mapping
        assert checkpoint["coverage_state"] == "partial"
        assert checkpoint["unresolved_gap"] == "true"


def test_successful_replay_same_logical_execution_is_immutable_and_idempotent(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="replay-item",
        locator=f"{base}/detail/b",
        detail_locator=f"{base}/detail/b",
        native_id="HN-REPLAY",
    )
    with engine.begin() as conn:
        adapter = make_adapter(base, URLSecurityPolicy(
            allowed_hosts=frozenset({"127.0.0.1"}),
            allow_local_test=True,
            allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
        ))
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=adapter,
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        first = asyncio.run(pipeline.collect_item(item))
        second = asyncio.run(pipeline.collect_item(item))
        assert first.observation_id == second.observation_id
        assert first.content_version_id == second.content_version_id
        assert conn.scalar(select(func.count()).select_from(observation)) == 1
        assert conn.scalar(select(func.count()).select_from(content_version)) == 1
        assert conn.scalar(select(func.count()).select_from(evidence_anchor)) == 1
        observed_at = conn.execute(
            select(observation.c.observed_at).where(observation.c.id == first.observation_id)
        ).scalar_one()
        assert observed_at == pipeline.observed_at


def test_retry_after_fetch_failure_creates_failure_attempt_then_idempotent_success(
    engine, source_context, fixture_server, tmp_path
):
    base, _ = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="flaky-item",
        locator=f"{base}/detail/flaky",
        detail_locator=f"{base}/detail/flaky",
        native_id="HN-FLAKY",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        failed = asyncio.run(pipeline.collect_item(item))
        succeeded = asyncio.run(pipeline.collect_item(item))
        replayed = asyncio.run(pipeline.collect_item(item))
        assert failed.failure == FailureClass.SERVER_ERROR
        assert succeeded.disposition == ItemDisposition.OBSERVED
        assert replayed.observation_id == succeeded.observation_id
        assert conn.scalar(select(func.count()).select_from(observation)) == 2
        assert conn.scalar(select(func.count()).select_from(content_version)) == 1


def test_parser_failure_does_not_publish_validator_and_retry_fetches_200(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="conditional-parser",
        locator=f"{base}/detail/etag",
        detail_locator=f"{base}/detail/etag",
        native_id="HN-CONDITIONAL-PARSER",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        original_parse = pipeline.parser.parse
        failed_once = True

        def parse_once(*args, **kwargs):
            nonlocal failed_once
            if failed_once:
                failed_once = False
                raise ParseFailure(FailureClass.MALFORMED, "synthetic parser failure")
            return original_parse(*args, **kwargs)

        pipeline.parser.parse = parse_once
        first = asyncio.run(pipeline.collect_item(item))
        second = asyncio.run(pipeline.collect_item(item))
        assert first.failure == FailureClass.MALFORMED
        assert second.disposition == ItemDisposition.OBSERVED
        assert state.conditional_requests == [None, None]


def test_storage_failure_does_not_publish_validator_and_retry_fetches_200(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context

    class FailOnceStore(LocalFilesystemRawEvidenceStore):
        failed = False

        def put(self, *args, **kwargs):
            if not self.failed:
                self.failed = True
                raise RawStoreError("synthetic storage failure")
            return super().put(*args, **kwargs)

    item = ListingItem(
        stable_item_key="conditional-storage",
        locator=f"{base}/detail/etag",
        detail_locator=f"{base}/detail/etag",
        native_id="HN-CONDITIONAL-STORAGE",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=FailOnceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        first = asyncio.run(pipeline.collect_item(item))
        second = asyncio.run(pipeline.collect_item(item))
        assert first.failure == FailureClass.STORAGE_ERROR
        assert second.disposition == ItemDisposition.OBSERVED
        assert state.conditional_requests == [None, None]


def test_304_without_valid_previous_representation_triggers_unconditional_recovery(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="conditional-missing",
        locator=f"{base}/detail/etag",
        detail_locator=f"{base}/detail/etag",
        native_id="HN-CONDITIONAL-MISSING",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        pipeline.validators[item.detail_locator] = ('"v1"', None)
        result = asyncio.run(pipeline.collect_item(item))
        assert result.disposition == ItemDisposition.OBSERVED
        assert result.unresolved_gap is False
        assert state.conditional_requests == ['"v1"', None]


def test_304_with_corrupt_previous_representation_triggers_unconditional_recovery(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="conditional-corrupt",
        locator=f"{base}/detail/etag",
        detail_locator=f"{base}/detail/etag",
        native_id="HN-CONDITIONAL-CORRUPT",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        first = asyncio.run(pipeline.collect_item(item))
        blob_path = pipeline.raw_store.root / first.raw_references[0].removeprefix("local://")
        blob_path.write_bytes(b"corrupt representation")
        recovered = asyncio.run(pipeline.collect_item(item))
        assert recovered.failure == FailureClass.STORAGE_ERROR
        assert recovered.unresolved_gap is True
        assert state.conditional_requests == [None, '"v1"', None]


def test_attachment_gap_prevents_validator_and_304_shortcut(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    item = ListingItem(
        stable_item_key="conditional-attachment",
        locator=f"{base}/detail/multi-etag",
        detail_locator=f"{base}/detail/multi-etag",
        native_id="HN-CONDITIONAL-ATTACHMENT",
    )
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=make_adapter(base, URLSecurityPolicy(
                allowed_hosts=frozenset({"127.0.0.1"}),
                allow_local_test=True,
                allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
            )),
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        first = asyncio.run(pipeline.collect_item(item))
        second = asyncio.run(pipeline.collect_item(item))
        assert first.unresolved_gap is True
        assert second.unresolved_gap is True
        assert state.conditional_requests == [None, None]


def test_crawl_depth_one_does_not_fetch_pdf_attachment(
    engine, source_context, fixture_server, tmp_path
):
    base, state = fixture_server
    source_id, entry_id, run_id = source_context
    adapter = make_adapter(
        base,
        URLSecurityPolicy(
            allowed_hosts=frozenset({"127.0.0.1"}),
            allow_local_test=True,
            allowed_ports=frozenset({int(base.rsplit(":", 1)[1])}),
        ),
    )
    adapter.policy = replace(adapter.policy, max_depth=1)
    with engine.begin() as conn:
        pipeline = CollectionPipeline(
            conn,
            source_id=source_id,
            entry_point_id=entry_id,
            collection_run_id=run_id,
            adapter=adapter,
            raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
            mode=CollectionMode.BACKFILL,
        )
        result = asyncio.run(
            pipeline.collect_item(
                ListingItem(
                    stable_item_key="depth-one",
                    locator=f"{base}/detail/a",
                    detail_locator=f"{base}/detail/a",
                    native_id="HN-DEPTH",
                )
            )
        )
        assert result.disposition == ItemDisposition.OBSERVED
        assert "/documents/a.pdf" not in state.request_paths
        assert conn.scalar(select(func.count()).select_from(raw_evidence)) == 1


def test_manual_a_b_a_reuses_source_item_and_content_version(engine, source_context, tmp_path):
    source_id, entry_id, _ = source_context
    source_policy = replace(
        HANOI_PORTAL,
        source_key="GOV-HN-01-manual-fixture",
        permission_state="manual_fixture",
        terms_state="manual_fixture",
    )
    payload_a = "<html><body><p>Dự án A</p></body></html>".encode()
    payload_a_whitespace = "<html>\n <body><p> Dự án   A </p></body>\n</html>".encode()
    payload_b = "<html><body><p>Dự án B</p></body></html>".encode()
    for index, payload in enumerate((payload_a, payload_b, payload_a_whitespace)):
        with engine.begin() as conn:
            run_id = create_collection_run(
                conn, source_id=source_id, entry_point_id=entry_id, mode="manual"
            )
            adapter = GenericHTMLSourceAdapter(
                source_policy,
                SourceCapability(manual_ingestion=True),
                fetcher=HTTPFetcher(
                    URLSecurityPolicy(allowed_hosts=frozenset({"hanoi.gov.vn"}))
                ),
            )
            pipeline = CollectionPipeline(
                conn,
                source_id=source_id,
                entry_point_id=entry_id,
                collection_run_id=run_id,
                adapter=adapter,
                raw_store=LocalFilesystemRawEvidenceStore(tmp_path),
                mode=CollectionMode.MANUAL,
            )
            result = asyncio.run(
                pipeline.ingest_manual(
                    locator=f"manual://project-a/{index}",
                    payload=payload,
                    content_type="text/html",
                    native_id="native-project-a",
                )
            )
            assert result.disposition == ItemDisposition.OBSERVED
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(source_item)) == 1
        assert conn.scalar(select(func.count()).select_from(content_version)) == 2
        assert conn.scalar(select(func.count()).select_from(raw_evidence)) == 3
        assert conn.scalar(select(func.count()).select_from(observation)) == 3
        source_hashes = conn.execute(select(content_version.c.source_content_hash)).scalars().all()
        assert len(set(source_hashes)) == 2
