from __future__ import annotations

import zipfile
from pathlib import Path

from ..preprocessing.text_cleaner import normalize_text
from .errors import ResumeParseError


def extract_docx_text(path: str | Path) -> tuple[str, list[str]]:
    """Return (text, warnings). Paragraphs and table cells are read in document order."""
    try:
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:  # pragma: no cover
        raise ResumeParseError("python-docx is not installed") from exc

    path = Path(path)
    try:
        if not zipfile.is_zipfile(path):
            raise ResumeParseError("File is not a valid DOCX document")
        document = docx.Document(str(path))
    except ResumeParseError:
        raise
    except Exception as exc:
        raise ResumeParseError(f"Could not open DOCX: {exc}") from exc

    lines: list[str] = []
    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            lines.append(Paragraph(child, document).text)
        elif tag == "tbl":
            table = Table(child, document)
            for row in table.rows:
                seen: list[str] = []
                for cell in row.cells:
                    cell_text = cell.text.strip()
                    if cell_text and cell_text not in seen:  # merged cells repeat their text
                        seen.append(cell_text)
                if seen:
                    lines.append(" | ".join(seen))
    text = normalize_text("\n".join(lines))
    warnings = [] if len(text) >= 30 else ["The document contains almost no readable text."]
    return text, warnings
