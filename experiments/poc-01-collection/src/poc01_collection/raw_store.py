from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
from typing import Iterator

from poc03_persistence.service import digest


class RawStoreError(RuntimeError):
    pass


class ArtifactConflictError(RawStoreError):
    pass


class ArtifactMissingError(RawStoreError):
    pass


class ArtifactPurgedError(RawStoreError):
    pass


@dataclass(frozen=True)
class RawArtifact:
    stable_key: str
    storage_key: str
    raw_hash: str
    size_bytes: int
    content_type: str
    state: str
    source_url: str
    created_at: str
    purged_at: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalFilesystemRawEvidenceStore:
    """Content-preserving local store with a single-writer PoC protocol.

    PostgreSQL metadata and this filesystem are deliberately not a distributed
    transaction. Callers must reconcile orphan, missing and corrupt artifacts.
    The lock serializes writers for this store root so quota checks and
    incompatible-write checks are deterministic across local processes.
    """

    def __init__(
        self,
        root: str | Path,
        *,
        max_artifact_bytes: int = 10 * 1024 * 1024,
        quota_bytes: int = 100 * 1024 * 1024,
    ):
        self.root = Path(root).resolve()
        self.max_artifact_bytes = max_artifact_bytes
        self.quota_bytes = quota_bytes
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock_path = self.root / ".store.lock"

    @staticmethod
    def _key_digest(stable_key: str) -> str:
        return sha256(stable_key.encode("utf-8")).hexdigest()

    def _paths(self, stable_key: str) -> tuple[Path, Path]:
        key_digest = self._key_digest(stable_key)
        directory = self.root / key_digest[:2]
        return directory / f"{key_digest}.blob", directory / f"{key_digest}.json"

    def _usage(self) -> int:
        return sum(
            path.stat().st_size
            for path in self.root.rglob("*")
            if path.is_file() and path != self._lock_path
        )

    @staticmethod
    def _atomic_write(path: Path, payload: bytes) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, path)
            directory_fd = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except OSError as exc:
            raise RawStoreError(f"raw filesystem write failed: {path.name}") from exc
        finally:
            if os.path.exists(temporary_name):
                os.unlink(temporary_name)

    @staticmethod
    def _read_metadata(path: Path) -> RawArtifact:
        try:
            return RawArtifact(**json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise RawStoreError(f"raw metadata is corrupt: {path}") from exc

    @contextmanager
    def _writer_lock(self) -> Iterator[None]:
        try:
            import fcntl
        except ImportError:  # pragma: no cover - Ubuntu/Linux uses the file lock path.
            yield
            return
        try:
            with self._lock_path.open("a+b") as handle:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                try:
                    yield
                finally:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        except OSError as exc:
            raise RawStoreError("raw store writer lock failed") from exc

    @staticmethod
    def _verify_blob(blob_path: Path, artifact: RawArtifact) -> None:
        if not blob_path.exists():
            raise ArtifactMissingError("raw metadata exists but its blob is missing")
        try:
            payload = blob_path.read_bytes()
        except OSError as exc:
            raise RawStoreError("raw blob read failed") from exc
        if len(payload) != artifact.size_bytes or digest(payload) != artifact.raw_hash:
            raise ArtifactConflictError("raw blob hash or size does not match metadata")

    def put(
        self,
        stable_key: str,
        payload: bytes,
        *,
        content_type: str,
        source_url: str,
    ) -> RawArtifact:
        if len(payload) > self.max_artifact_bytes:
            raise RawStoreError("raw artifact exceeds per-artifact size limit")
        blob_path, metadata_path = self._paths(stable_key)
        raw_hash = digest(payload)
        with self._writer_lock():
            if metadata_path.exists():
                existing = self._read_metadata(metadata_path)
                if existing.raw_hash != raw_hash or existing.size_bytes != len(payload):
                    raise ArtifactConflictError("stable raw reference already contains incompatible bytes")
                if existing.content_type != content_type:
                    raise ArtifactConflictError("stable raw reference has incompatible content type")
                if existing.state == "purged":
                    raise ArtifactPurgedError("purged raw metadata cannot be silently restored")
                self._verify_blob(blob_path, existing)
                return existing
            if self._usage() + len(payload) > self.quota_bytes:
                raise RawStoreError("raw evidence quota exceeded")
            artifact = RawArtifact(
                stable_key=stable_key,
                storage_key=f"local://{blob_path.relative_to(self.root).as_posix()}",
                raw_hash=raw_hash,
                size_bytes=len(payload),
                content_type=content_type,
                state="available",
                source_url=source_url,
                created_at=_now(),
            )
            self._atomic_write(blob_path, payload)
            self._atomic_write(
                metadata_path,
                json.dumps(artifact.__dict__, ensure_ascii=False, sort_keys=True).encode("utf-8"),
            )
            return artifact

    def head(self, stable_key: str) -> RawArtifact | None:
        _blob_path, metadata_path = self._paths(stable_key)
        if not metadata_path.exists():
            return None
        return self._read_metadata(metadata_path)

    def read(self, stable_key: str) -> bytes:
        blob_path, metadata_path = self._paths(stable_key)
        if not metadata_path.exists():
            raise ArtifactMissingError("raw metadata does not exist")
        metadata = self._read_metadata(metadata_path)
        if metadata.state == "purged":
            raise ArtifactPurgedError("raw artifact is purged")
        self._verify_blob(blob_path, metadata)
        try:
            return blob_path.read_bytes()
        except OSError as exc:
            raise RawStoreError("raw blob read failed") from exc

    def read_storage_key(self, storage_key: str) -> bytes:
        """Read and verify a previously published local storage reference."""
        prefix = "local://"
        if not storage_key.startswith(prefix):
            raise ArtifactMissingError("raw storage reference is not local")
        relative = Path(storage_key.removeprefix(prefix))
        if relative.is_absolute() or ".." in relative.parts or relative.suffix != ".blob":
            raise ArtifactMissingError("raw storage reference is invalid")
        blob_path = self.root / relative
        metadata_path = blob_path.with_suffix(".json")
        if not metadata_path.exists():
            raise ArtifactMissingError("raw metadata does not exist")
        metadata = self._read_metadata(metadata_path)
        if metadata.storage_key != storage_key:
            raise ArtifactConflictError("raw storage reference does not match metadata")
        if metadata.state == "purged":
            raise ArtifactPurgedError("raw artifact is purged")
        self._verify_blob(blob_path, metadata)
        try:
            return blob_path.read_bytes()
        except OSError as exc:
            raise RawStoreError("raw blob read failed") from exc

    def purge(self, stable_key: str) -> RawArtifact:
        blob_path, metadata_path = self._paths(stable_key)
        with self._writer_lock():
            if not metadata_path.exists():
                raise ArtifactMissingError("cannot purge unknown raw metadata")
            existing = self._read_metadata(metadata_path)
            if existing.state == "purged":
                return existing
            try:
                if blob_path.exists():
                    blob_path.unlink()
            except OSError as exc:
                raise RawStoreError("raw purge failed") from exc
            purged = RawArtifact(
                **{
                    **existing.__dict__,
                    "state": "purged",
                    "purged_at": _now(),
                }
            )
            self._atomic_write(
                metadata_path,
                json.dumps(purged.__dict__, ensure_ascii=False, sort_keys=True).encode("utf-8"),
            )
            return purged

    def reconcile(self) -> list[dict[str, str]]:
        findings: list[dict[str, str]] = []
        metadata_paths = set(self.root.rglob("*.json"))
        blob_paths = set(self.root.rglob("*.blob"))
        for metadata_path in sorted(metadata_paths):
            try:
                artifact = self._read_metadata(metadata_path)
            except RawStoreError:
                findings.append({"kind": "corrupt_metadata", "path": str(metadata_path)})
                continue
            expected_blob = metadata_path.with_suffix(".blob")
            if artifact.state != "purged" and not expected_blob.exists():
                findings.append({"kind": "missing_blob", "storage_key": artifact.storage_key})
            elif artifact.state != "purged":
                try:
                    self._verify_blob(expected_blob, artifact)
                except ArtifactConflictError:
                    findings.append({"kind": "corrupt_blob", "storage_key": artifact.storage_key})
                except ArtifactMissingError:
                    findings.append({"kind": "missing_blob", "storage_key": artifact.storage_key})
        for blob_path in sorted(blob_paths):
            expected_metadata = blob_path.with_suffix(".json")
            if not expected_metadata.exists():
                findings.append({"kind": "orphan_blob", "path": str(blob_path)})
        return findings
