from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from poc01_collection.raw_store import (
    ArtifactConflictError,
    ArtifactMissingError,
    ArtifactPurgedError,
    LocalFilesystemRawEvidenceStore,
    RawStoreError,
)


def test_raw_store_preserves_bytes_idempotently_and_has_stable_reference(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)
    payload = b"raw bytes\x00\xff"
    first = store.put(
        "source/item/attempt-1",
        payload,
        content_type="application/octet-stream",
        source_url="https://example.invalid/a",
    )
    second = store.put(
        "source/item/attempt-1",
        payload,
        content_type="application/octet-stream",
        source_url="https://example.invalid/a",
    )
    assert first.storage_key == second.storage_key
    assert store.read("source/item/attempt-1") == payload
    assert store.reconcile() == []


def test_raw_store_rejects_incompatible_overwrite_and_path_traversal(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)
    store.put(
        "../../outside/attempt",
        b"one",
        content_type="text/plain",
        source_url="manual://outside",
    )
    with pytest.raises(ArtifactConflictError):
        store.put(
            "../../outside/attempt",
            b"two",
            content_type="text/plain",
            source_url="manual://outside",
        )
    assert list(tmp_path.parent.glob("outside")) == []


def test_raw_store_quota_and_purge_do_not_fake_bytes(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path, quota_bytes=4)
    store.put("one", b"1234", content_type="text/plain", source_url="manual://one")
    with pytest.raises(RawStoreError, match="quota"):
        store.put("two", b"5", content_type="text/plain", source_url="manual://two")
    purged = store.purge("one")
    assert purged.state == "purged"
    with pytest.raises(ArtifactPurgedError):
        store.read("one")
    with pytest.raises(ArtifactPurgedError):
        store.put("one", b"1234", content_type="text/plain", source_url="manual://one")
    assert store.head("one").state == "purged"
    assert store.reconcile() == []


def test_raw_store_reconciliation_detects_missing_and_orphan(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)
    artifact = store.put("one", b"123", content_type="text/plain", source_url="manual://one")
    blob_path = tmp_path / artifact.storage_key.removeprefix("local://")
    blob_path.unlink()
    assert store.reconcile()[0]["kind"] == "missing_blob"

    orphan = tmp_path / "orphan.blob"
    orphan.write_bytes(b"orphan")
    assert {finding["kind"] for finding in store.reconcile()} == {"missing_blob", "orphan_blob"}


def test_raw_store_serializes_concurrent_identical_and_incompatible_writes(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)

    def write(payload: bytes):
        return store.put(
            "concurrent",
            payload,
            content_type="application/octet-stream",
            source_url="manual://concurrent",
        )

    with ThreadPoolExecutor(max_workers=4) as executor:
        identical = list(executor.map(lambda _index: write(b"same"), range(4)))
    assert len({artifact.storage_key for artifact in identical}) == 1
    assert store.read("concurrent") == b"same"

    def safe_write(payload: bytes):
        try:
            return write(payload)
        except Exception as exc:  # assert the typed failure below
            return exc

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(safe_write, (b"same", b"different")))
    assert sum(isinstance(outcome, ArtifactConflictError) for outcome in outcomes) == 1
    assert sum(not isinstance(outcome, Exception) for outcome in outcomes) == 1
    assert store.reconcile() == []


def test_raw_store_detects_corrupt_blob_before_retry(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)
    artifact = store.put(
        "corrupt",
        b"original",
        content_type="text/plain",
        source_url="manual://corrupt",
    )
    blob_path = Path(tmp_path) / artifact.storage_key.removeprefix("local://")
    blob_path.write_bytes(b"tampered")
    with pytest.raises(ArtifactConflictError):
        store.put(
            "corrupt",
            b"original",
            content_type="text/plain",
            source_url="manual://corrupt",
        )
    assert store.reconcile() == [{"kind": "corrupt_blob", "storage_key": artifact.storage_key}]


def test_raw_store_missing_blob_is_typed_on_read(tmp_path):
    store = LocalFilesystemRawEvidenceStore(tmp_path)
    artifact = store.put(
        "missing",
        b"payload",
        content_type="text/plain",
        source_url="manual://missing",
    )
    blob_path = Path(tmp_path) / artifact.storage_key.removeprefix("local://")
    blob_path.unlink()
    with pytest.raises(ArtifactMissingError):
        store.read("missing")
