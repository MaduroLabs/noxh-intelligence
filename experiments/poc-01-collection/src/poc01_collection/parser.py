from __future__ import annotations

import multiprocessing as mp
import os
import re
import resource
from io import BytesIO
from typing import Any
from unicodedata import normalize as unicode_normalize
from urllib.parse import urljoin

from lxml import html
from pypdf import PdfReader

from poc03_persistence.service import digest

from .contracts import FailureClass, ListingItem, ParsedAttachment, ParsedDocument, ParsedPage


class ParseFailure(ValueError):
    def __init__(self, failure: FailureClass, detail: str):
        super().__init__(detail)
        self.failure = failure
        self.detail = detail


HTML_PARSER_VERSION = "lxml-html-v1"
PDF_PARSER_VERSION = "pypdf-text-v1"
NORMALIZER_VERSION = "unicode-nfc-whitespace-v1"


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", unicode_normalize("NFC", text)).strip()


def _apply_limits(max_memory_bytes: int | None) -> None:
    if max_memory_bytes is None or os.name != "posix":
        return
    try:
        resource.setrlimit(resource.RLIMIT_AS, (max_memory_bytes, max_memory_bytes))
    except (OSError, ValueError) as exc:
        raise ParseFailure(FailureClass.RESOURCE_LIMIT, "unable to apply parser memory limit") from exc


def _html_document(
    payload: bytes,
    base_url: str,
    *,
    max_output_chars: int,
    max_links: int,
    max_attachments: int,
) -> ParsedDocument:
    parser = html.HTMLParser(encoding="utf-8", recover=True, no_network=True)
    tree = html.fromstring(payload, parser=parser, base_url=base_url)
    for node in tree.xpath("//script|//style|//noscript|//template"):
        node.drop_tree()
    title = tree.xpath("string(//title)").strip() or None
    metadata: dict[str, str] = {}
    for meta in tree.xpath("//meta[@name or @property]"):
        key = meta.get("name") or meta.get("property")
        value = meta.get("content")
        if key and value:
            metadata[key.lower()] = normalize_text(value)
    text = tree.text_content()
    normalized = normalize_text(text)
    if len(normalized) > max_output_chars:
        raise ParseFailure(FailureClass.RESPONSE_TOO_LARGE, "HTML parser output budget exceeded")
    links: list[str] = []
    attachments: list[ParsedAttachment] = []
    discovered_items: list[ListingItem] = []
    for anchor in tree.xpath("//a[@href]"):
        href = (anchor.get("href") or "").strip()
        if not href or href.startswith(("#", "mailto:", "javascript:")):
            continue
        if len(links) >= max_links:
            raise ParseFailure(FailureClass.RESPONSE_TOO_LARGE, "HTML link output budget exceeded")
        absolute = urljoin(base_url, href)
        links.append(absolute)
        label = normalize_text(anchor.text_content()) or None
        native_id = anchor.get("data-item-id")
        if native_id:
            discovered_items.append(
                ListingItem(
                    stable_item_key=f"native:{native_id.strip()}",
                    locator=absolute,
                    title=label,
                    native_id=native_id.strip(),
                    detail_locator=absolute,
                    published_at=anchor.get("data-published-at"),
                )
            )
        if absolute.lower().split("?", 1)[0].endswith(".pdf"):
            if len(attachments) >= max_attachments:
                raise ParseFailure(FailureClass.RESPONSE_TOO_LARGE, "HTML attachment output budget exceeded")
            attachments.append(ParsedAttachment(url=absolute, label=label))
    signature = "html\n" + normalized + "\n" + "\n".join(sorted(set(links)))
    unique_items: dict[str, ListingItem] = {}
    for item in discovered_items:
        unique_items.setdefault(item.stable_item_key, item)
    return ParsedDocument(
        document_kind="html",
        title=title,
        text=text,
        normalized_text=normalized,
        links=tuple(dict.fromkeys(links)),
        attachments=tuple(dict.fromkeys(attachments)),
        metadata=metadata,
        pages=(),
        parser_version=HTML_PARSER_VERSION,
        source_content_hash=digest(signature),
        normalized_hash=digest(normalized),
        discovered_items=tuple(unique_items.values()),
    )


def _pdf_document(
    payload: bytes,
    *,
    max_pages: int,
    max_output_chars: int,
) -> ParsedDocument:
    reader = PdfReader(BytesIO(payload), strict=False)
    page_count = len(reader.pages)
    if page_count == 0:
        raise ParseFailure(FailureClass.MALFORMED, "PDF has no pages")
    if page_count > max_pages:
        raise ParseFailure(FailureClass.RESPONSE_TOO_LARGE, "PDF page budget exceeded")
    pages: list[ParsedPage] = []
    chunks: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""
        normalized_page = normalize_text(page_text)
        normalized = "\n".join((*chunks, normalized_page))
        if len(normalized) > max_output_chars:
            raise ParseFailure(FailureClass.RESPONSE_TOO_LARGE, "PDF parser output budget exceeded")
        start = len("\n".join(chunks)) + (1 if chunks else 0)
        end = start + len(normalized_page)
        chunks.append(normalized_page)
        pages.append(
            ParsedPage(
                page_number=page_number,
                text=normalized_page,
                char_start=start,
                char_end=end,
            )
        )
    normalized = "\n".join(chunks)
    metadata: dict[str, str] = {}
    if reader.metadata:
        for key, value in reader.metadata.items():
            if value is not None:
                metadata[str(key).lstrip("/")] = normalize_text(str(value))
    # Page separators are provenance structure, not extractable text. A
    # multi-page blank/image-only PDF therefore remains a scan even though
    # normalized_text contains the separators between pages.
    scan_detected = not any(chunks)
    signature = "pdf\n" + normalized + f"\npages:{page_count}"
    return ParsedDocument(
        document_kind="pdf",
        title=metadata.get("Title"),
        text=normalized,
        normalized_text=normalized,
        links=(),
        attachments=(),
        metadata=metadata,
        pages=tuple(pages),
        parser_version=PDF_PARSER_VERSION,
        source_content_hash=digest(signature),
        normalized_hash=digest(normalized),
        scan_detected=scan_detected,
    )


def _parse_worker(
    connection: Any,
    document_kind: str,
    payload: bytes,
    base_url: str,
    max_memory_bytes: int | None,
    max_pages: int,
    max_output_chars: int,
    max_links: int,
    max_attachments: int,
) -> None:
    try:
        _apply_limits(max_memory_bytes)
        if document_kind == "html":
            result = _html_document(
                payload,
                base_url,
                max_output_chars=max_output_chars,
                max_links=max_links,
                max_attachments=max_attachments,
            )
        elif document_kind == "pdf":
            result = _pdf_document(
                payload,
                max_pages=max_pages,
                max_output_chars=max_output_chars,
            )
        else:
            raise ParseFailure(FailureClass.CONTENT_INVALID, "unsupported document kind")
        connection.send(("ok", result))
    except ParseFailure as exc:
        connection.send(("error", exc.failure.value, exc.detail))
    except Exception as exc:  # parser boundary converts third-party errors to a typed failure
        connection.send(("error", FailureClass.MALFORMED.value, type(exc).__name__))
    finally:
        connection.close()


class ParserIsolator:
    def __init__(
        self,
        *,
        timeout_seconds: float = 10.0,
        max_pages: int = 100,
        max_memory_bytes: int | None = 256 * 1024 * 1024,
        max_output_chars: int = 5 * 1024 * 1024,
        max_links: int = 10_000,
        max_attachments: int = 1_000,
    ):
        self.timeout_seconds = timeout_seconds
        self.max_pages = max_pages
        self.max_memory_bytes = max_memory_bytes
        self.max_output_chars = max_output_chars
        self.max_links = max_links
        self.max_attachments = max_attachments

    @staticmethod
    def infer_kind(payload: bytes, content_type: str | None) -> str:
        content_type_base = (content_type or "").split(";", 1)[0].strip().lower()
        if payload.startswith(b"%PDF-"):
            if content_type_base not in {"", "application/pdf", "application/octet-stream"}:
                raise ParseFailure(FailureClass.CONTENT_INVALID, "PDF signature conflicts with Content-Type")
            return "pdf"
        if content_type_base in {"application/pdf", "application/x-pdf"}:
            raise ParseFailure(FailureClass.CONTENT_INVALID, "PDF Content-Type has no PDF signature")
        if content_type_base in {"text/html", "application/xhtml+xml", "", "application/octet-stream"}:
            return "html"
        raise ParseFailure(FailureClass.CONTENT_INVALID, f"unsupported Content-Type {content_type_base}")

    def parse(
        self,
        payload: bytes,
        *,
        content_type: str | None,
        base_url: str,
    ) -> ParsedDocument:
        if not payload:
            raise ParseFailure(FailureClass.CONTENT_INVALID, "empty response body")
        kind = self.infer_kind(payload, content_type)
        context = mp.get_context("spawn")
        parent, child = context.Pipe(duplex=False)
        process = context.Process(
            target=_parse_worker,
            args=(
                child,
                kind,
                payload,
                base_url,
                self.max_memory_bytes,
                self.max_pages,
                self.max_output_chars,
                self.max_links,
                self.max_attachments,
            ),
        )
        try:
            process.start()
        except OSError as exc:
            child.close()
            parent.close()
            raise ParseFailure(FailureClass.PARSER_CRASH, "parser process could not start") from exc
        child.close()
        message: tuple[Any, ...] | None = None
        try:
            if not parent.poll(self.timeout_seconds):
                process.kill()
                raise ParseFailure(FailureClass.TIMEOUT, "parser exceeded timeout")
            try:
                message = parent.recv()
            except (EOFError, OSError) as exc:
                raise ParseFailure(FailureClass.PARSER_CRASH, "parser process ended without a result") from exc
        finally:
            parent.close()
            process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join(timeout=1)
        if message is None or not message:
            raise ParseFailure(FailureClass.PARSER_CRASH, "parser process returned no result")
        if message[0] == "error":
            failure = FailureClass(message[1])
            raise ParseFailure(failure, message[2])
        if message[0] != "ok" or not isinstance(message[1], ParsedDocument):
            raise ParseFailure(FailureClass.PARSER_CRASH, "parser process returned an invalid result")
        document: ParsedDocument = message[1]
        if document.scan_detected:
            raise ParseFailure(FailureClass.SCAN_DETECTED, "PDF has no extractable text")
        return document
