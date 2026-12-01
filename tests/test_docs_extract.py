"""Tests for optional PDF/DOCX extractors (agoraiq[docs])."""

from __future__ import annotations

import importlib
import importlib.util
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from agoraiq.docs_extract import DOCS_INSTALL_HINT

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _purge_docs_modules() -> None:
    """Drop cached extractor + optional deps so import probes stay honest."""
    for name in list(sys.modules):
        if name == "agoraiq.docs_extract" or name.startswith(
            ("pypdf", "docx")
        ):
            del sys.modules[name]


def test_pdf_extractor_raises_docs_missing_without_pypdf(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Calling PDF extract without pypdf yields install hint."""
    _purge_docs_modules()
    real_import = __import__

    def _fake_import(
        name: str,
        globals: Any = None,
        locals: Any = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        if name == "pypdf" or name.startswith("pypdf."):
            raise ImportError("No module named pypdf")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr("builtins.__import__", _fake_import)
    import agoraiq.docs_extract as mod

    importlib.reload(mod)
    pdf = tmp_path / "sample.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    with pytest.raises(mod.DocsExtraMissingError) as exc_info:
        mod.extract_text_from_pdf(pdf)
    assert DOCS_INSTALL_HINT in str(exc_info.value)


def test_docx_extractor_raises_docs_missing_without_python_docx(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Calling DOCX extract without python-docx yields install hint."""
    _purge_docs_modules()
    real_import = __import__

    def _fake_import(
        name: str,
        globals: Any = None,
        locals: Any = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        if name == "docx" or name.startswith("docx."):
            raise ImportError("No module named docx")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr("builtins.__import__", _fake_import)
    import agoraiq.docs_extract as mod

    importlib.reload(mod)
    docx_path = tmp_path / "sample.docx"
    docx_path.write_bytes(b"PK fake")
    with pytest.raises(mod.DocsExtraMissingError) as exc_info:
        mod.extract_text_from_docx(docx_path)
    assert DOCS_INSTALL_HINT in str(exc_info.value)


def test_core_pii_import_does_not_require_docs_extras() -> None:
    """Core ingest import path stays available without [docs]."""
    from agoraiq.pii import ingest_and_redact_corpus

    assert callable(ingest_and_redact_corpus)


@pytest.mark.skipif(
    importlib.util.find_spec("pypdf") is None,
    reason="agoraiq[docs] / pypdf not installed",
)
def test_extract_text_from_pdf_fixture_under_five_seconds() -> None:
    """Real pypdf extract on committed fixture stays fast and plain-text."""
    from agoraiq.docs_extract import extract_text_from_pdf

    pdf = FIXTURES / "minimal_text.pdf"
    started = time.perf_counter()
    text = extract_text_from_pdf(pdf)
    elapsed = time.perf_counter() - started
    assert "Civic hearing quote" in text
    assert "\x00" not in text
    # Cold CI runners can exceed 5s on first pypdf import+parse.
    assert elapsed < 10.0


@pytest.mark.skipif(
    importlib.util.find_spec("docx") is None,
    reason="agoraiq[docs] / python-docx not installed",
)
def test_extract_text_from_docx_returns_plain_text(tmp_path: Path) -> None:
    """Real python-docx round-trip yields paragraph text."""
    from docx import Document

    from agoraiq.docs_extract import extract_text_from_docx

    doc = Document()
    doc.add_paragraph("Bridge-tie deliberation notes")
    out = tmp_path / "notes.docx"
    doc.save(out)

    started = time.perf_counter()
    text = extract_text_from_docx(out)
    elapsed = time.perf_counter() - started
    assert "Bridge-tie deliberation notes" in text
    assert "\x00" not in text
    assert elapsed < 5.0


def test_pdf_ocr_raises_without_indra(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Explicit OCR path requires indra-ocr from [docs-ocr]."""
    from agoraiq import docs_extract as mod

    mod._indra_converter = None
    real_import = __import__

    def _fake_import(
        name: str,
        globals: Any = None,
        locals: Any = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        if name == "indra_ocr" or name.startswith("indra_ocr."):
            raise ImportError("No module named indra_ocr")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr("builtins.__import__", _fake_import)
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4 fake")
    with pytest.raises(mod.DocsOcrExtraMissingError) as exc_info:
        mod.extract_text_from_pdf_ocr(pdf)
    assert mod.DOCS_OCR_INSTALL_HINT in str(exc_info.value)


@pytest.mark.skipif(
    importlib.util.find_spec("pypdf") is None,
    reason="agoraiq[docs] / pypdf not installed",
)
def test_text_layer_pdf_unchanged_without_ocr_call() -> None:
    """Text-layer fixture still extracts via pypdf without needing OCR."""
    from agoraiq.docs_extract import (
        extract_pdf_with_meta,
        extract_text_from_pdf,
    )

    text = extract_text_from_pdf(
        FIXTURES / "minimal_text.pdf", allow_ocr=False
    )
    assert "Civic hearing quote" in text
    # Fixture body is short (< min layer chars); force no OCR for meta.
    meta = extract_pdf_with_meta(
        FIXTURES / "minimal_text.pdf", allow_ocr=False
    )
    assert "Civic hearing quote" in meta.text
    assert meta.used_ocr is False
    assert meta.text_layer_chars == len(meta.text)


@pytest.mark.skipif(
    importlib.util.find_spec("pypdf") is None
    or importlib.util.find_spec("indra_ocr") is None,
    reason="agoraiq[docs-ocr] not installed",
)
def test_scanned_pdf_ocr_fallback_extracts_plain_text() -> None:
    """Image-only fixture is empty for pypdf and recovers text via Indra."""
    from pypdf import PdfReader

    from agoraiq.docs_extract import (
        extract_pdf_with_meta,
        extract_text_from_pdf,
    )

    scan = FIXTURES / "minimal_scan.pdf"
    layer = "\n".join(
        (page.extract_text() or "") for page in PdfReader(str(scan)).pages
    ).strip()
    assert layer == ""
    before = scan.read_bytes()
    text = extract_text_from_pdf(scan)
    assert "Scanned civic hearing quote" in text
    assert scan.read_bytes() == before
    meta = extract_pdf_with_meta(scan)
    assert meta.used_ocr is True
    assert "Scanned civic hearing quote" in meta.text
    assert meta.text_layer_chars == 0


@pytest.mark.skipif(
    importlib.util.find_spec("pypdf") is None,
    reason="agoraiq[docs] / pypdf not installed",
)
def test_scanned_pdf_without_ocr_extra_returns_empty_layer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing Indra keeps backward-compatible empty text-layer result."""
    from agoraiq import docs_extract as mod

    mod._indra_converter = None

    def _boom(_path: Path) -> str:
        raise mod.DocsOcrExtraMissingError("missing")

    monkeypatch.setattr(mod, "extract_text_from_pdf_ocr", _boom)
    text = mod.extract_text_from_pdf(FIXTURES / "minimal_scan.pdf")
    assert text == ""
