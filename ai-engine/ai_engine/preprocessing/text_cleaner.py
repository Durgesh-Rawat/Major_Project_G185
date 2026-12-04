"""Text normalisation helpers."""
from __future__ import annotations

import re
import unicodedata

_BULLETS = "•●▪◦■□▫‣⁃◆◇○➢➤►▶✓✔★☆"
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_URL_RE = re.compile(r"(?:https?://|www\.)\S+|(?:linkedin|github)\.com/\S+", re.I)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?)?\d{3,5}[\s-]?\d{4,5}(?!\d)")


def normalize_text(text: str) -> str:
    """Unicode-normalise, unify bullets, drop control chars, collapse whitespace (keeps line structure)."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    text = _CTRL_RE.sub(" ", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(f"^[ \t]*[{re.escape(_BULLETS)}]+[ \t]*", "- ", text, flags=re.M)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def strip_identifying_info(text: str) -> str:
    """Remove e-mails, URLs and phone numbers so they cannot influence similarity."""
    text = _EMAIL_RE.sub(" ", text)
    text = _URL_RE.sub(" ", text)
    text = _PHONE_RE.sub(" ", text)
    return re.sub(r"[ \t]+", " ", text).strip()


def collapse_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def chunk_words(text: str, size: int = 180, overlap: int = 30) -> list[str]:
    """Split text into overlapping word windows (embedding models truncate long inputs)."""
    words = text.split()
    if not words:
        return []
    if len(words) <= size:
        return [" ".join(words)]
    step = max(1, size - overlap)
    return [" ".join(words[i : i + size]) for i in range(0, len(words), step) if words[i : i + size]]
