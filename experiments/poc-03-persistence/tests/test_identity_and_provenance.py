from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import IntegrityError

from poc03_persistence.db import make_engine
from poc03_persistence.schema import (
    audit_log,
    content_version,
    evidence_anchor,
    normalized_data,
    observation,
    observation_content_link,
    raw_evidence,
    source_item,
)
from poc03_persistence.service import (
    ObservationInput,
    create_collection_run,
    create_entry_point,
    create_evidence_anchor,
    create_normalized_data,
    create_raw_evidence,
    create_source,
    digest,
    get_or_create_content_version,
    get_or_create_observation,
    get_or_create_source_item,
    link_observation_content,
    link_observation_source_item,
    mark_raw_availability,
    now_utc,
)


def context(conn):
    source_id = create_source(conn, business_key="hanoi-test", name="Synthetic Hà Nội")
    entry_id = create_entry_point(
        conn, source_id=source_id, locator="https://example.invalid/hanoi"
    )
    run_id = create_collection_run(
        conn, source_id=source_id, entry_point_id=entry_id, mode="backfill"
    )
    return source_id, entry_id, run_id


def observation_input(source_id, entry_id, run_id, key, *, item_id=None, raw_id=None):
    return ObservationInput(
        observation_key=key,
        source_id=source_id,
        entry_point_id=entry_id,
        collection_run_id=run_id,
        locator=f"https://example.invalid/item/{key}",
        source_item_id=item_id,
        raw_evidence_id=raw_id,
        observed_at=now_utc(),
    )


def test_multiple_observations_of_a_create_one_content_version(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        item_id = get_or_create_source_item(
            conn,
            source_id=source_id,
            native_id="native-a",
            canonical_url="https://example.invalid/a",
        )
        version_id = get_or_create_content_version(
            conn, source_item_id=item_id, source_content_hash=digest("A")
        )
        for key in ("obs-a-1", "obs-a-2"):
            obs_id = get_or_create_observation(
                conn, observation_input(source_id, entry_id, run_id, key, item_id=item_id)
            )
            link_observation_content(
                conn, observation_id=obs_id, content_version_id=version_id
            )
        assert conn.scalar(select(func.count()).select_from(content_version)) == 1
        assert conn.scalar(select(func.count()).select_from(observation)) == 2
        assert conn.scalar(select(func.count()).select_from(observation_content_link)) == 2


def test_a_b_a_creates_two_versions_and_three_observations(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        item_id = get_or_create_source_item(
            conn, source_id=source_id, native_id="native-a", canonical_url=None
        )
        versions = {}
        for key, content in (("a1", "A"), ("b", "B"), ("a2", "A")):
            obs_id = get_or_create_observation(
                conn, observation_input(source_id, entry_id, run_id, key, item_id=item_id)
            )
            version_id = get_or_create_content_version(
                conn, source_item_id=item_id, source_content_hash=digest(content)
            )
            versions.setdefault(content, version_id)
            link_observation_content(
                conn, observation_id=obs_id, content_version_id=version_id
            )
        assert len(versions) == 2
        assert conn.scalar(select(func.count()).select_from(content_version)) == 2
        assert conn.scalar(select(func.count()).select_from(observation)) == 3


def test_retry_same_observation_key_is_idempotent(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        data = observation_input(source_id, entry_id, run_id, "retry-1")
        first = get_or_create_observation(conn, data)
        second = get_or_create_observation(conn, data)
        assert first == second
        with pytest.raises(ValueError, match="different observation payload"):
            get_or_create_observation(
                conn,
                data.model_copy(update={"locator": "https://example.invalid/changed"}),
            )
        assert conn.scalar(select(func.count()).select_from(observation)) == 1


def test_native_id_keeps_identity_when_url_changes(engine):
    with engine.begin() as conn:
        source_id, _, _ = context(conn)
        first = get_or_create_source_item(
            conn,
            source_id=source_id,
            native_id="post-123",
            canonical_url="https://example.invalid/old-url",
        )
        second = get_or_create_source_item(
            conn,
            source_id=source_id,
            native_id="post-123",
            canonical_url="https://example.invalid/new-url",
        )
        assert first == second
        row = conn.execute(select(source_item)).one()._mapping
        assert row["canonical_url"] == "https://example.invalid/old-url"


def test_same_content_on_two_sources_does_not_share_source_item_identity(engine):
    with engine.begin() as conn:
        source_a = create_source(conn, business_key="source-a", name="Source A")
        source_b = create_source(conn, business_key="source-b", name="Source B")
        item_a = get_or_create_source_item(
            conn, source_id=source_a, native_id="same-native", canonical_url=None
        )
        item_b = get_or_create_source_item(
            conn, source_id=source_b, native_id="same-native", canonical_url=None
        )
        assert item_a != item_b
        assert conn.scalar(select(func.count()).select_from(source_item)) == 2


def test_raw_hash_difference_and_normalized_equivalence_are_separate_layers(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        item_id = get_or_create_source_item(
            conn, source_id=source_id, native_id="same-item", canonical_url=None
        )
        raw_payloads = (
            ("raw-a", "<html>Dự án Hà Nội</html>".encode("utf-8"), "source-signature-a"),
            ("raw-b", "<html>Dự án Hà Nội </html>".encode("utf-8"), "source-signature-b"),
        )
        raw_ids = {}
        for key, raw_payload, source_signature in raw_payloads:
            raw_id = create_raw_evidence(
                conn,
                source_id=source_id,
                payload=raw_payload,
                storage_key=key,
            )
            raw_ids[key] = raw_id
            obs_id = get_or_create_observation(
                conn,
                observation_input(
                    source_id,
                    entry_id,
                    run_id,
                    key,
                    item_id=item_id,
                    raw_id=raw_id,
                ),
            )
            cv_id = get_or_create_content_version(
                conn,
                source_item_id=item_id,
                source_content_hash=digest(source_signature),
            )
            link_observation_content(
                conn,
                observation_id=obs_id,
                content_version_id=cv_id,
                link_kind="observed",
            )
            create_normalized_data(
                conn,
                observation_id=obs_id,
                content_version_id=cv_id,
                normalizer_version="n1",
                normalized_text="Dự án Hà Nội",
            )
        assert conn.scalar(select(func.count()).select_from(content_version)) == 2
        assert conn.scalar(select(func.count()).select_from(normalized_data)) == 2
        hashes = conn.execute(select(normalized_data.c.normalized_hash)).scalars().all()
        assert len(set(hashes)) == 1
        raw_hashes = conn.execute(
            select(raw_evidence.c.raw_hash).order_by(raw_evidence.c.storage_key)
        ).scalars().all()
        assert len(set(raw_hashes)) == 2
        source_hashes = conn.execute(
            select(content_version.c.source_content_hash).order_by(content_version.c.created_at)
        ).scalars().all()
        assert len(set(source_hashes)) == 2
        assert raw_ids["raw-a"] != raw_ids["raw-b"]


def test_parser_or_normalizer_change_does_not_change_content_version_identity(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        item_id = get_or_create_source_item(
            conn, source_id=source_id, native_id="stable", canonical_url=None
        )
        obs_id = get_or_create_observation(
            conn, observation_input(source_id, entry_id, run_id, "reprocess", item_id=item_id)
        )
        version_id = get_or_create_content_version(
            conn, source_item_id=item_id, source_content_hash=digest("source-A")
        )
        link_observation_content(
            conn, observation_id=obs_id, content_version_id=version_id, link_kind="observed"
        )
        first_normalized_id = create_normalized_data(
            conn,
            observation_id=obs_id,
            content_version_id=version_id,
            normalizer_version="parser-1-normalizer-1",
            normalized_text="first representation",
        )
        assert create_normalized_data(
            conn,
            observation_id=obs_id,
            content_version_id=version_id,
            normalizer_version="parser-1-normalizer-1",
            normalized_text="first representation",
        ) == first_normalized_id
        with pytest.raises(ValueError, match="different normalized payload"):
            create_normalized_data(
                conn,
                observation_id=obs_id,
                content_version_id=version_id,
                normalizer_version="parser-1-normalizer-1",
                normalized_text="incompatible representation",
            )
        other_version_id = get_or_create_content_version(
            conn, source_item_id=item_id, source_content_hash=digest("source-B")
        )
        with pytest.raises(ValueError, match="different normalized payload"):
            create_normalized_data(
                conn,
                observation_id=obs_id,
                content_version_id=other_version_id,
                normalizer_version="parser-1-normalizer-1",
                normalized_text="representation from another content version",
            )
        assert conn.scalar(
            select(func.count()).select_from(observation_content_link).where(
                observation_content_link.c.content_version_id == other_version_id
            )
        ) == 0
        assert conn.scalar(select(func.count()).select_from(content_version)) == 2
        create_normalized_data(
            conn,
            observation_id=obs_id,
            content_version_id=version_id,
            normalizer_version="parser-2-normalizer-2",
            normalized_text="second representation",
        )
        assert conn.scalar(select(func.count()).select_from(content_version)) == 2
        assert conn.scalar(select(func.count()).select_from(normalized_data)) == 2


def test_fetch_failure_retains_source_entry_point_run_and_locator_without_item_or_raw(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        obs_id = get_or_create_observation(
            conn,
            ObservationInput(
                observation_key="fetch-failed",
                source_id=source_id,
                entry_point_id=entry_id,
                collection_run_id=run_id,
                locator="https://example.invalid/blocked",
                observation_state="failed",
                observed_at=now_utc(),
                failure_reason="permission denied",
            ),
        )
        row = conn.execute(select(observation).where(observation.c.id == obs_id)).one()._mapping
        assert row["source_id"] == source_id
        assert row["entry_point_id"] == entry_id
        assert row["collection_run_id"] == run_id
        assert row["source_item_id"] is None
        assert row["raw_evidence_id"] is None
        assert row["locator"].endswith("blocked")


def test_delayed_source_item_and_content_link_are_audited_without_rewriting_observation_history(
    engine,
):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        original_input = observation_input(
            source_id, entry_id, run_id, "delayed-link"
        )
        obs_id = get_or_create_observation(
            conn, original_input
        )
        before = conn.execute(
            select(observation.c.observed_at, observation.c.source_item_id).where(
                observation.c.id == obs_id
            )
        ).one()
        item_id = get_or_create_source_item(
            conn, source_id=source_id, native_id="parsed-later", canonical_url=None
        )
        version_id = get_or_create_content_version(
            conn, source_item_id=item_id, source_content_hash=digest("A")
        )
        link_observation_source_item(
            conn, observation_id=obs_id, source_item_id=item_id, reason="parser resolved ID"
        )
        link_observation_content(
            conn,
            observation_id=obs_id,
            content_version_id=version_id,
            link_kind="relinked",
            link_reason="delayed identity resolution",
        )
        assert get_or_create_observation(conn, original_input) == obs_id
        after = conn.execute(
            select(observation.c.observed_at, observation.c.source_item_id).where(
                observation.c.id == obs_id
            )
        ).one()
        assert before.observed_at == after.observed_at
        assert before.source_item_id is None
        assert after.source_item_id == item_id
        assert conn.scalar(select(func.count()).select_from(audit_log)) == 1
        assert conn.scalar(select(func.count()).select_from(observation_content_link)) == 1


def test_concurrent_source_item_insert_keeps_one_business_identity(engine):
    with engine.begin() as conn:
        source_id, _, _ = context(conn)
    barrier = Barrier(2)

    def insert_in_worker():
        worker_engine = make_engine()
        try:
            with worker_engine.begin() as conn:
                barrier.wait(timeout=10)
                return get_or_create_source_item(
                    conn,
                    source_id=source_id,
                    native_id="concurrent-native",
                    canonical_url=None,
                )
        finally:
            worker_engine.dispose()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: insert_in_worker(), (1, 2)))
    assert results[0] == results[1]
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(source_item)) == 1


def test_evidence_anchor_rejects_cross_source_provenance(engine):
    with engine.begin() as conn:
        source_a, entry_a, run_a = context(conn)
        source_b = create_source(conn, business_key="source-b", name="Source B")
        entry_b = create_entry_point(
            conn, source_id=source_b, locator="https://example.invalid/b"
        )
        run_b = create_collection_run(
            conn, source_id=source_b, entry_point_id=entry_b, mode="manual"
        )
        entry_a_2 = create_entry_point(
            conn, source_id=source_a, locator="https://example.invalid/a-2"
        )
        item_a = get_or_create_source_item(
            conn, source_id=source_a, native_id="a", canonical_url=None
        )
        item_b = get_or_create_source_item(
            conn, source_id=source_b, native_id="b", canonical_url=None
        )
        cv_a = get_or_create_content_version(
            conn, source_item_id=item_a, source_content_hash=digest("a")
        )
        cv_b = get_or_create_content_version(
            conn, source_item_id=item_b, source_content_hash=digest("b")
        )
        obs_a = get_or_create_observation(
            conn, observation_input(source_a, entry_a, run_a, "obs-a", item_id=item_a)
        )
        raw_b = create_raw_evidence(conn, source_id=source_b, payload=b"b", storage_key="b")
        raw_a_2 = create_raw_evidence(
            conn, source_id=source_a, payload=b"a-2", storage_key="a-2"
        )
        with pytest.raises(ValueError, match="outside observation provenance chain"):
            create_evidence_anchor(
                conn, observation_id=obs_a, raw_evidence_id=raw_b, locator="raw:b"
            )
        obs_other = get_or_create_observation(
            conn,
            observation_input(
                source_a,
                entry_a,
                run_a,
                "obs-other",
                item_id=item_a,
                raw_id=raw_a_2,
            ),
        )
        assert obs_other != obs_a
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(observation).values(
                        id=uuid4(),
                        observation_key="cross-source-entry-db-check",
                        source_id=source_a,
                        entry_point_id=entry_b,
                        collection_run_id=run_a,
                        locator="https://example.invalid/cross-source",
                        observation_state="failed",
                        observed_at=now_utc(),
                        failure_reason="database constraint test",
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(observation).values(
                        id=uuid4(),
                        observation_key="cross-run-entry-db-check",
                        source_id=source_a,
                        entry_point_id=entry_a_2,
                        collection_run_id=run_a,
                        locator="https://example.invalid/cross-run-entry",
                        observation_state="failed",
                        observed_at=now_utc(),
                        failure_reason="collection run entry point mismatch",
                    )
                )
        link_a = link_observation_content(
            conn, observation_id=obs_a, content_version_id=cv_a
        )
        cv_a_2 = get_or_create_content_version(
            conn, source_item_id=item_a, source_content_hash=digest("a-2")
        )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(observation_content_link).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_a_2,
                        source_item_id=item_a,
                        link_kind="observed",
                        linked_at=now_utc(),
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(observation_content_link).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_b,
                        source_item_id=item_a,
                        link_kind="derived",
                        link_reason="cross-source negative",
                        linked_at=now_utc(),
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(observation_content_link).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_a,
                        source_item_id=item_a,
                        link_kind="derived",
                        linked_at=now_utc(),
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(normalized_data).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_a_2,
                        observation_content_link_id=link_a,
                        normalizer_version="negative-cross-content",
                        normalized_hash=digest("negative"),
                        normalized_text="negative",
                        created_at=now_utc(),
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(evidence_anchor).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        raw_evidence_id=raw_a_2,
                        evidence_kind="raw",
                        locator="raw:a-2",
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(evidence_anchor).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_b,
                        evidence_kind="content",
                        locator="content:b-unlinked",
                    )
                )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(evidence_anchor).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        content_version_id=cv_a_2,
                        evidence_kind="content",
                        locator="content:a-unlinked",
                    )
                )
        link_other = link_observation_content(
            conn, observation_id=obs_other, content_version_id=cv_a, link_kind="observed"
        )
        normalized_other = create_normalized_data(
            conn,
            observation_id=obs_other,
            content_version_id=cv_a,
            observation_content_link_id=link_other,
            normalizer_version="other-normalizer",
            normalized_text="other observation",
        )
        with pytest.raises(IntegrityError):
            with conn.begin_nested():
                conn.execute(
                    insert(evidence_anchor).values(
                        id=uuid4(),
                        observation_id=obs_a,
                        normalized_data_id=normalized_other,
                        observation_content_link_id=link_a,
                        evidence_kind="normalized",
                        locator="normalized:other-observation",
                    )
                )
        with pytest.raises(ValueError, match="outside observation provenance chain"):
            create_evidence_anchor(
                conn,
                observation_id=obs_a,
                content_version_id=cv_b,
                locator="content:b",
            )
        anchor_id = create_evidence_anchor(
            conn, observation_id=obs_a, content_version_id=cv_a, locator="content:a"
        )
        assert anchor_id is not None
        assert run_b != run_a


def test_evidence_anchor_uses_normalized_link_when_observed_and_derived_coexist(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        item_id = get_or_create_source_item(
            conn, source_id=source_id, native_id="anchor-item", canonical_url=None
        )
        raw_id = create_raw_evidence(
            conn, source_id=source_id, payload=b"raw anchor", storage_key="anchor-raw"
        )
        obs_id = get_or_create_observation(
            conn,
            observation_input(
                source_id,
                entry_id,
                run_id,
                "anchor-all-artifacts",
                item_id=item_id,
                raw_id=raw_id,
            ),
        )
        content_id = get_or_create_content_version(
            conn, source_item_id=item_id, source_content_hash=digest("anchor-content")
        )
        observed_link_id = link_observation_content(
            conn, observation_id=obs_id, content_version_id=content_id, link_kind="observed"
        )
        derived_link_id = link_observation_content(
            conn,
            observation_id=obs_id,
            content_version_id=content_id,
            link_kind="derived",
            link_reason="explicit parser correction",
        )
        normalized_id = create_normalized_data(
            conn,
            observation_id=obs_id,
            content_version_id=content_id,
            observation_content_link_id=derived_link_id,
            normalizer_version="anchor-normalizer-1",
            normalized_text="normalized anchor",
        )
        with pytest.raises(ValueError, match="ambiguous"):
            create_evidence_anchor(
                conn,
                observation_id=obs_id,
                content_version_id=content_id,
                locator="content:ambiguous",
            )
        anchor_id = create_evidence_anchor(
            conn,
            observation_id=obs_id,
            raw_evidence_id=raw_id,
            content_version_id=content_id,
            normalized_data_id=normalized_id,
            locator="page:1",
        )
        anchor = conn.execute(
            select(evidence_anchor).where(evidence_anchor.c.id == anchor_id)
        ).one()._mapping
        assert anchor["raw_evidence_id"] == raw_id
        assert anchor["content_version_id"] == content_id
        assert anchor["normalized_data_id"] == normalized_id
        assert anchor["observation_content_link_id"] == derived_link_id
        assert anchor["observation_content_link_id"] != observed_link_id


def test_purged_raw_remains_explicitly_unavailable_without_fake_provenance(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
        raw_id = create_raw_evidence(
            conn, source_id=source_id, payload=b"raw", storage_key="raw-1"
        )
        obs_id = get_or_create_observation(
            conn,
            observation_input(source_id, entry_id, run_id, "raw-purge", raw_id=raw_id),
        )
        mark_raw_availability(conn, raw_evidence_id=raw_id, state="purged")
        anchor_id = create_evidence_anchor(
            conn, observation_id=obs_id, raw_evidence_id=raw_id, locator="raw:purged"
        )
        raw_state = conn.execute(
            select(raw_evidence.c.availability_state, raw_evidence.c.purged_at).where(
                raw_evidence.c.id == raw_id
            )
        ).one()
        assert raw_state.availability_state == "purged"
        assert raw_state.purged_at is not None
        purged_at = raw_state.purged_at
        assert conn.scalar(select(func.count()).select_from(evidence_anchor)) == 1
        assert conn.scalar(
            select(func.count()).select_from(audit_log).where(
                audit_log.c.aggregate_type == "RawEvidence",
                audit_log.c.aggregate_id == str(raw_id),
            )
        ) == 1
        mark_raw_availability(conn, raw_evidence_id=raw_id, state="purged")
        unchanged = conn.execute(
            select(raw_evidence.c.purged_at).where(raw_evidence.c.id == raw_id)
        ).scalar_one()
        assert unchanged == purged_at
        assert conn.scalar(
            select(func.count()).select_from(audit_log).where(
                audit_log.c.aggregate_type == "RawEvidence",
                audit_log.c.aggregate_id == str(raw_id),
            )
        ) == 1
        with pytest.raises(ValueError, match="not allowed"):
            mark_raw_availability(conn, raw_evidence_id=raw_id, state="available")
        assert anchor_id is not None


def test_raw_unavailable_missing_and_concurrent_purge_are_idempotent(engine):
    with engine.begin() as conn:
        source_id, _, _ = context(conn)
        raw_id = create_raw_evidence(
            conn, source_id=source_id, payload=b"lifecycle", storage_key="lifecycle"
        )
        mark_raw_availability(conn, raw_evidence_id=raw_id, state="unavailable")
        mark_raw_availability(conn, raw_evidence_id=raw_id, state="unavailable")
        mark_raw_availability(conn, raw_evidence_id=raw_id, state="missing")

    barrier = Barrier(2)

    def purge_in_worker():
        worker_engine = make_engine()
        try:
            with worker_engine.begin() as conn:
                barrier.wait(timeout=10)
                mark_raw_availability(conn, raw_evidence_id=raw_id, state="purged")
        finally:
            worker_engine.dispose()

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: purge_in_worker(), (1, 2)))

    with engine.connect() as conn:
        state = conn.execute(
            select(raw_evidence.c.availability_state, raw_evidence.c.purged_at).where(
                raw_evidence.c.id == raw_id
            )
        ).one()
        assert state.availability_state == "purged"
        assert state.purged_at is not None
        assert conn.scalar(
            select(func.count()).select_from(audit_log).where(
                audit_log.c.aggregate_type == "RawEvidence",
                audit_log.c.aggregate_id == str(raw_id),
            )
        ) == 3


def test_rollback_does_not_leave_partial_structured_metadata(engine):
    with engine.begin() as conn:
        source_id, entry_id, run_id = context(conn)
    with pytest.raises(RuntimeError, match="injected crash"):
        with engine.begin() as conn:
            item_id = get_or_create_source_item(
                conn, source_id=source_id, native_id="rolled-back", canonical_url=None
            )
            version_id = get_or_create_content_version(
                conn, source_item_id=item_id, source_content_hash=digest("rollback")
            )
            obs_id = get_or_create_observation(
                conn, observation_input(source_id, entry_id, run_id, "rollback-obs")
            )
            link_observation_source_item(
                conn,
                observation_id=obs_id,
                source_item_id=item_id,
                reason="rollback test",
            )
            link_id = link_observation_content(
                conn, observation_id=obs_id, content_version_id=version_id
            )
            assert link_id is not None
            normalized_id = create_normalized_data(
                conn,
                observation_id=obs_id,
                content_version_id=version_id,
                normalizer_version="rollback-normalizer",
                normalized_text="rollback",
            )
            assert normalized_id is not None
            raise RuntimeError("injected crash")
    with engine.connect() as conn:
        assert conn.scalar(select(func.count()).select_from(source_item)) == 0
        assert conn.scalar(select(func.count()).select_from(content_version)) == 0
        assert conn.scalar(select(func.count()).select_from(observation)) == 0
        assert conn.scalar(select(func.count()).select_from(observation_content_link)) == 0
        assert conn.scalar(select(func.count()).select_from(normalized_data)) == 0
        assert conn.scalar(select(func.count()).select_from(audit_log)) == 0

