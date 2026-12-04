"""Secure uploads: size limit, extension + magic-byte validation, server-generated names, safe download names."""
from __future__ import annotations

import re
import uuid
import zipfile
from pathlib import Path

from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import ApiError

RESUME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def resumes_dir() -> Path:
    d = get_settings().upload_path / "resumes"
    d.mkdir(parents=True, exist_ok=True)
    return d


def media_dir() -> Path:
    d = get_settings().upload_path / "media"
    d.mkdir(parents=True, exist_ok=True)
    return d


def safe_display_name(name: str | None, fallback: str = "resume") -> str:
    name = Path((name or "").replace("\\", "/")).name
    name = re.sub(r"[\x00-\x1f\x7f\"';<>|:*?]", "", name).strip(" .")
    return (name or fallback)[:150]


async def _read_limited(file: UploadFile, max_bytes: int) -> bytes:
    data = bytearray()
    while chunk := await file.read(64 * 1024):
        data += chunk
        if len(data) > max_bytes:
            raise ApiError(413, f"File is too large. Maximum size is {max_bytes // (1024 * 1024)} MB.")
    if not data:
        raise ApiError(400, "The uploaded file is empty.")
    return bytes(data)


def _is_docx(data: bytes) -> bool:
    import io

    if not data.startswith(b"PK"):
        return False
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            return "word/document.xml" in names and "[Content_Types].xml" in names
    except zipfile.BadZipFile:
        return False


async def save_resume(file: UploadFile) -> tuple[str, str, str, int, str]:
    """Validate and store. Returns (stored_filename, absolute_path, mime, size, display_name)."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in RESUME_TYPES:
        raise ApiError(400, "Only PDF and DOCX resumes are supported.")
    data = await _read_limited(file, get_settings().max_resume_mb * 1024 * 1024)
    ok = data.startswith(b"%PDF-") if ext == ".pdf" else _is_docx(data)
    if not ok:
        raise ApiError(400, "The file content does not match its type. Upload a valid PDF or DOCX.")
    stored = f"{uuid.uuid4().hex}{ext}"
    path = resumes_dir() / stored
    path.write_bytes(data)
    return stored, str(path), RESUME_TYPES[ext], len(data), safe_display_name(file.filename)


async def save_image(file: UploadFile) -> str:
    """Stores an avatar / logo; returns its relative URL (/media/<name>)."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in IMAGE_TYPES:
        raise ApiError(400, "Only PNG, JPG or WebP images are supported.")
    data = await _read_limited(file, get_settings().max_image_mb * 1024 * 1024)
    magic_ok = (
        (ext == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n"))
        or (ext in (".jpg", ".jpeg") and data.startswith(b"\xff\xd8\xff"))
        or (ext == ".webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )
    if not magic_ok:
        raise ApiError(400, "The file content does not match an image type.")
    stored = f"{uuid.uuid4().hex}{'.jpg' if ext == '.jpeg' else ext}"
    (media_dir() / stored).write_bytes(data)
    return f"/media/{stored}"


def delete_file(path: str | None) -> None:
    if not path:
        return
    try:
        p = Path(path).resolve()
        if get_settings().upload_path in p.parents:  # never delete outside the upload dir
            p.unlink(missing_ok=True)
    except OSError:
        pass


def delete_media(url: str | None) -> None:
    if url and url.startswith("/media/"):
        delete_file(str(media_dir() / Path(url).name))


def public_url(url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith("/media/"):
        return get_settings().public_base_url.rstrip("/") + url
    return url
