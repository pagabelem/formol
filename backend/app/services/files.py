import os
import uuid

from fastapi import HTTPException

from ..config import settings


def read_limited(upload, max_bytes: int) -> bytes:
    data = upload.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Fichier trop volumineux ({max_bytes // (1024 * 1024)} Mo maximum)")
    return data


def sniff_image(data: bytes) -> str | None:
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


def save_bytes(data: bytes, ext: str, subdir: str = "") -> str:
    folder = os.path.join(settings.UPLOAD_DIR, subdir)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{uuid.uuid4().hex}.{ext}")
    with open(path, "wb") as fh:
        fh.write(data)
    return path


def remove(path: str | None):
    if path and os.path.exists(path):
        os.remove(path)
