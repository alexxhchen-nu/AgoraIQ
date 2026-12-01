"""Optional PDF/DOCX extraction for ``[docs]`` / ``[docs-ocr]`` extras."""

from __future__ import annotations

from pathlib import Path

DOCS_INSTALL_HINT = 'pip install "agoraiq[docs]"'
DOCS_OCR_INSTALL_HINT = 'pip install "agoraiq[docs-ocr]"'

# Below this length after text-layer extract, treat the PDF as OCR-candidate.
_TEXT_LAYER_MIN_CHARS = 40

_indra_converter: object | None = None


class DocsExtraMissingError(ImportError):
    """Raised when PDF/DOCX extraction needs missing ``[docs]`` extras."""


class DocsOcrExtraMissingError(ImportError):
    """Raised when scanned-PDF OCR needs missing ``[docs-ocr]`` extras."""


def _missing_extra(package: str) -> DocsExtraMissingError:
    """Build a typed error naming the missing package and install command."""
    return DocsExtraMissingError(
        f"Optional dependency '{package}' is required for this file type. "
        f"Install rich-document support with: {DOCS_INSTALL_HINT}"
    )


def _missing_ocr_extra(package: str) -> DocsOcrExtraMissingError:
    """Build a typed error for missing Indra OCR optional dependency."""
    return DocsOcrExtraMissingError(
        f"Optional dependency '{package}' is required for scanned PDF OCR. "
        f"Install OCR support with: {DOCS_OCR_INSTALL_HINT} "
        "(models download once; set INDRA_OCR_MODEL_DIR for air-gapped hosts)."
    )


def _extract_pdf_text_layer(pdf_path: Path) -> str:
    """Extract embedded text-layer characters via pypdf (no OCR)."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise _missing_extra("pypdf") from exc

    reader = PdfReader(str(pdf_path))
    chunks: list[str] = []
    for page in reader.pages:
        extracted = page.extract_text() or ""
        if extracted.strip():
            chunks.append(extracted)
    return "\n".join(chunks).strip()


def _get_indra_converter() -> object:
    """Lazy-load a CPU Indra OCR converter (optional ``[docs-ocr]``)."""
    global _indra_converter
    if _indra_converter is not None:
        return _indra_converter
    try:
        import indra_ocr
    except ImportError as exc:
        raise _missing_ocr_extra("indra-ocr") from exc
    # mode=ocr: caller already determined the text layer is insufficient.
    _indra_converter = indra_ocr.load(threads=2, mode="ocr", math=False)
    return _indra_converter


def extract_text_from_pdf_ocr(path: Path | str) -> str:
    """OCR a PDF/image with Indra (requires ``agoraiq[docs-ocr]``).

    Never mutates the source file. Prefer :func:`extract_text_from_pdf`, which
    uses the text layer first and only falls back to OCR when needed.
    """
    pdf_path = Path(path)
    converter = _get_indra_converter()
    chunks: list[str] = []
    for _index, page in converter.convert(str(pdf_path)):  # type: ignore[attr-defined]
        plain = (getattr(page, "text", None) or "").strip()
        if not plain:
            markdown = (getattr(page, "markdown", None) or "").strip()
            plain = markdown
        if plain:
            chunks.append(plain)
    return "\n".join(chunks).strip()


def extract_text_from_pdf(
    path: Path | str,
    *,
    allow_ocr: bool = True,
) -> str:
    """Extract plain text from a PDF (text layer, optional Indra OCR fallback).

    Requires ``pypdf`` from ``agoraiq[docs]``. When the text layer is empty or
    near-empty and ``allow_ocr`` is true, attempts Indra OCR if
    ``agoraiq[docs-ocr]`` is installed; otherwise returns the (possibly empty)
    text-layer result without raising.
    """
    pdf_path = Path(path)
    layer = _extract_pdf_text_layer(pdf_path)
    if len(layer) >= _TEXT_LAYER_MIN_CHARS or not allow_ocr:
        return layer
    try:
        ocr_text = extract_text_from_pdf_ocr(pdf_path)
    except DocsOcrExtraMissingError:
        return layer
    return ocr_text if ocr_text else layer


def extract_text_from_docx(path: Path | str) -> str:
    """Extract plain text from a ``.docx`` document.

    Requires the optional ``python-docx`` package from ``agoraiq[docs]``.
    """
    docx_path = Path(path)
    try:
        from docx import Document
    except ImportError as exc:
        raise _missing_extra("python-docx") from exc

    document = Document(str(docx_path))
    paragraphs = [
        para.text.strip()
        for para in document.paragraphs
        if para.text and para.text.strip()
    ]
    return "\n".join(paragraphs).strip()
