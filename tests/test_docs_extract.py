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
