from __future__ import annotations

import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text

from poc03_persistence.db import make_engine
from poc03_persistence.service import create_collection_run, create_entry_point, create_source
from poc03_persistence.test_safety import require_dedicated_test_database

from poc01_collection.contracts import SourceCapability
from poc01_collection.ledger import create_tables
from poc01_collection.registry import HANOI_PORTAL
from poc01_collection.security import URLSecurityPolicy

from .support import make_scan_pdf, make_text_pdf


ROOT = Path(__file__).resolve().parents[1]
PERSISTENCE_ROOT = ROOT.parent / "poc-03-persistence"
FIXTURES = ROOT / "fixtures"


class FixtureState:
    def __init__(self):
        self.lock = threading.Lock()
        self.request_paths: list[str] = []
        self.etag_body = "ETag body Dự án".encode("utf-8")
        self.conditional_requests: list[str | None] = []
        self.flaky_calls = 0
        self.conditional_flaky_calls = 0


class FixtureHandler(BaseHTTPRequestHandler):
    state: FixtureState

    def _send(self, status: int, body: bytes = b"", content_type: str = "text/html; charset=utf-8", **headers):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        for key, value in headers.items():
            self.send_header(key.replace("_", "-"), value)
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(body)
            except BrokenPipeError:
                pass

    def do_GET(self):  # noqa: N802 - stdlib handler API
        path = urlsplit(self.path).path
        with self.state.lock:
            self.state.request_paths.append(path)
        if path == "/listing":
            self._send(200, (FIXTURES / "listing.html").read_bytes())
        elif path == "/listing-multi":
            self._send(
                200,
                b'<html><body><a data-item-id="HN-MULTI" href="/detail/multi">multi</a></body></html>',
            )
        elif path == "/listing-budget":
            self._send(
                200,
                b'<html><body><a data-item-id="BUDGET-A" href="/detail/b">A</a>'
                b'<a data-item-id="BUDGET-B" href="/detail/b">B</a></body></html>',
            )
        elif path == "/detail/a" or path == "/detail/a/":
            self._send(200, (FIXTURES / "detail-a.html").read_bytes())
        elif path == "/detail/b":
            self._send(200, (FIXTURES / "detail-b.html").read_bytes())
        elif path == "/detail/scan":
            self._send(200, (FIXTURES / "detail-scan.html").read_bytes())
        elif path == "/detail/pdf-one" or path == "/detail/pdf-two":
            self._send(
                200,
                b'<html><body><a href="/documents/a.pdf">same PDF bytes</a></body></html>',
            )
        elif path == "/detail/multi":
            self._send(
                200,
                b'<html><body><h1>Multi attachment</h1>'
                b'<a href="/documents/a.pdf">success</a>'
                b'<a href="/missing.pdf">failure</a></body></html>',
            )
        elif path == "/detail/external-attachment":
            self._send(
                200,
                b'<html><body><h1>External attachment</h1>'
                b'<a href="http://outside.example/doc.pdf">outside</a></body></html>',
            )
        elif path == "/detail/etag":
            with self.state.lock:
                self.state.conditional_requests.append(self.headers.get("If-None-Match"))
            if self.headers.get("If-None-Match") == '"v1"':
                self._send(304, b"", ETag='"v1"')
            else:
                self._send(200, b"<html><body><p>Conditional detail</p></body></html>", ETag='"v1"')
        elif path == "/detail/etag-alt":
            with self.state.lock:
                self.state.conditional_requests.append(self.headers.get("If-None-Match"))
            if self.headers.get("If-None-Match") == '"v1"':
                self._send(304, b"", ETag='"v1"')
            else:
                self._send(200, b"<html><body><p>Different resource bytes</p></body></html>", ETag='"v1"')
        elif path == "/detail/conditional-flaky":
            with self.state.lock:
                self.state.conditional_flaky_calls += 1
                call = self.state.conditional_flaky_calls
                self.state.conditional_requests.append(self.headers.get("If-None-Match"))
            if call == 2:
                self._send(500, b"temporary failure", "text/plain")
            else:
                self._send(
                    200,
                    b"<html><body><p>Conditional flaky detail</p></body></html>",
                    ETag='"v1"',
                )
        elif path == "/detail/attachment-etag":
            with self.state.lock:
                self.state.conditional_requests.append(self.headers.get("If-None-Match"))
            if self.headers.get("If-None-Match") == '"v1"':
                self._send(304, b"", ETag='"v1"')
            else:
                self._send(
                    200,
                    b'<html><body><a href="/documents/a.pdf">attachment</a></body></html>',
                    ETag='"v1"',
                )
        elif path == "/detail/multi-etag":
            with self.state.lock:
                self.state.conditional_requests.append(self.headers.get("If-None-Match"))
            if self.headers.get("If-None-Match") == '"v1"':
                self._send(304, b"", ETag='"v1"')
            else:
                self._send(
                    200,
                    b'<html><body><a href="/documents/a.pdf">success</a>'
                    b'<a href="/missing.pdf">failure</a></body></html>',
                    ETag='"v1"',
                )
        elif path == "/detail/flaky":
            with self.state.lock:
                self.state.flaky_calls += 1
                flaky_call = self.state.flaky_calls
            if flaky_call == 1:
                self._send(500, b"temporary failure", "text/plain")
            else:
                self._send(200, (FIXTURES / "detail-b.html").read_bytes())
        elif path == "/documents/a.pdf":
            self._send(200, make_text_pdf(), "application/pdf")
        elif path == "/documents/scan.pdf":
            self._send(200, make_scan_pdf(), "application/pdf")
        elif path == "/missing.pdf":
            self._send(404, b"not found", "text/plain")
        elif path == "/status/403":
            self._send(403, b"forbidden", "text/plain")
        elif path == "/status/429":
            self._send(429, b"slow down", "text/plain")
        elif path == "/status/500":
            self._send(500, b"server error", "text/plain")
        elif path == "/oversized-error":
            self._send(500, b"x" * 20_000, "text/plain")
        elif path == "/oversized":
            self._send(200, b"x" * 20_000, "application/octet-stream")
        elif path == "/redirect-invalid":
            self._send(302, b"", Location="http://localhost:1/private")
        elif path == "/redirect-external":
            self._send(302, b"", Location="http://outside.example/private")
        elif path == "/redirect-malformed":
            self._send(302, b"", Location="http://[invalid")
        elif path == "/etag":
            if self.headers.get("If-None-Match") == '"v1"':
                self._send(304, b"", ETag='"v1"')
            else:
                self._send(200, self.state.etag_body, ETag='"v1"')
        elif path == "/slow":
            time.sleep(0.5)
            self._send(200, b"slow")
        elif path == "/slow-stream":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            try:
                self.wfile.write(b"first")
                self.wfile.flush()
                time.sleep(0.2)
                self.wfile.write(b"second")
                self.wfile.flush()
            except BrokenPipeError:
                pass
        else:
            self._send(404, b"not found", "text/plain")

    def log_message(self, format, *args):  # noqa: A002 - stdlib handler API
        return


@pytest.fixture
def fixture_server():
    state = FixtureState()

    class Handler(FixtureHandler):
        pass

    Handler.state = state
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", state
    finally:
        server.shutdown()
        thread.join(timeout=2)


@pytest.fixture(scope="session")
def engine():
    database_url = require_dedicated_test_database()
    os.environ["DATABASE_URL"] = database_url
    engine = make_engine(database_url)
    cfg = Config(str(PERSISTENCE_ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    create_tables(engine)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_before_test(request):
    if "engine" not in request.fixturenames:
        return
    engine = request.getfixturevalue("engine")
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE poc01_collection_item_ledger, poc01_collection_checkpoint, "
                "source, source_entry_point, raw_evidence, source_item, content_version, "
                "collection_run, observation, observation_content_link, normalized_data, "
                "execution, processing_run, evidence_anchor, audit_log CASCADE"
            )
        )


@pytest.fixture
def source_context(engine):
    with engine.begin() as conn:
        source_id = create_source(conn, business_key="poc01-fixture", name="POC-01 local fixture")
        entry_id = create_entry_point(conn, source_id=source_id, locator="https://hanoi.gov.vn/fixture")
        run_id = create_collection_run(conn, source_id=source_id, entry_point_id=entry_id, mode="backfill")
    return source_id, entry_id, run_id


@pytest.fixture
def local_policy(fixture_server):
    base, _ = fixture_server
    return URLSecurityPolicy(
        allowed_hosts=frozenset({"127.0.0.1"}),
        allow_local_test=True,
        allowed_ports=frozenset({urlsplit(base).port or 80}),
    )


@pytest.fixture
def official_policy():
    return URLSecurityPolicy(allowed_hosts=HANOI_PORTAL.allowed_hosts)
