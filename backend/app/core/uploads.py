"""Safe handling of uploaded photos.

Every photo is opened with Pillow, rotated upright, shrunk, and saved again as a new JPEG under a random name.
That removes hidden data (like GPS in EXIF), rejects files that are not real images, and makes sure only
files created here are ever served from the uploads folder.
"""
import io
import uuid

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from .config import PROJECT_DIR

UPLOAD_DIR = PROJECT_DIR / "uploads"
MAX_UPLOAD_BYTES = 6 * 1024 * 1024
MAX_PIXELS = 50_000_000
MAX_SIDE = 1600


def read_upload(file: UploadFile) -> bytes:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(400, "The photo is empty")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The photo is too large (6 MB at most)")
    return data


def clean_image(data: bytes) -> bytes:
    """Returns the photo as a fresh, upright, resized JPEG, or raises a 400 error if it is not a photo."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP"):
                raise HTTPException(400, "Upload a JPEG, PNG or WebP photo")
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(400, "The photo's resolution is too high")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            out = io.BytesIO()
            image.save(out, "JPEG", quality=85, optimize=True)
            return out.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "This file is not a valid photo") from None


def save_image(jpeg: bytes, folder: str) -> str:
    """Stores cleaned JPEG bytes and returns the path relative to the uploads folder."""
    relative = f"{folder}/{uuid.uuid4().hex}.jpg"
    path = UPLOAD_DIR / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(jpeg)
    return relative


def delete_image(relative: str | None) -> None:
    if not relative:
        return
    path = (UPLOAD_DIR / relative).resolve()
    if UPLOAD_DIR.resolve() in path.parents:  # never delete anything outside the uploads folder
        path.unlink(missing_ok=True)


def image_url(relative: str | None) -> str | None:
    return f"/uploads/{relative}" if relative else None
