from __future__ import annotations

from pathlib import Path

from ..preprocessing.text_cleaner import normalize_text
from .errors import ResumeParseError


def extract_pdf_text(path: str | Path) -> tuple[str, int, list[str]]:
    """Return (text, page_count, warnings). Raises ResumeParseError for unreadable files."""
    try:
        import fitz  # PyMuPDF
    except ImportError as exc:  # pragma: no cover
        raise ResumeParseError("PyMuPDF is not installed") from exc

    path = Path(path)
    try:
        with open(path, "rb") as fh:
            if fh.read(5) != b"%PDF-":
                raise ResumeParseError("File is not a valid PDF")
        doc = fitz.open(path)
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(f"Could not open PDF: {exc}") from exc

    warnings: list[str] = []
    try:
        if doc.needs_pass:
            raise ResumeParseError("PDF is password protected")
        pages = []
        for page in doc:
            pages.append(page.get_text("text", sort=True))
        page_count = doc.page_count
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(f"Could not read PDF content: {exc}") from exc
    finally:
        doc.close()

    text = normalize_text("\n".join(pages))
    if len(text) < 30:
        warnings.append("No readable text layer found (scanned or image-only PDF). OCR is not supported.")
    return text, page_count, warnings
