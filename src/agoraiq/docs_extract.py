"""Optional PDF/DOCX text extraction behind the ``agoraiq[docs]`` extra."""

from __future__ import annotations

from pathlib import Path

DOCS_INSTALL_HINT = 'pip install "agoraiq[docs]"'


class DocsExtraMissingError(ImportError):
    """Raised when PDF/DOCX extraction needs missing ``[docs]`` extras."""


def _missing_extra(package: str) -> DocsExtraMissingError:
    """Build a typed error naming the missing package and install command."""
    return DocsExtraMissingError(
        f"Optional dependency '{package}' is required for this file type. "
        f"Install rich-document support with: {DOCS_INSTALL_HINT}"
    )


def extract_text_from_pdf(path: Path | str) -> str:
    """Extract plain text from a text-layer PDF.

    Requires the optional ``pypdf`` package from ``agoraiq[docs]``.
    Image-only / OCR PDFs are out of scope and may return empty text.
    """
    pdf_path = Path(path)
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
