"""Secure image upload validation and storage."""
import os
import uuid
from pathlib import Path
from typing import Optional

from flask import current_app
from PIL import Image, UnidentifiedImageError
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from .validators import ValidationError

ALLOWED_PIL_FORMATS = {"PNG": "png", "JPEG": "jpg", "WEBP": "webp"}
ALLOWED_MIMES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}


def save_uploaded_image(file_storage: Optional[FileStorage], subdir: str = "products") -> str:
    """Validate extension, MIME type, image integrity, and size; save to uploads/<subdir>/."""
    if not file_storage or not file_storage.filename:
        raise ValidationError("No file provided", "image")

    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed:
        raise ValidationError(f"Unsupported image extension '.{ext}'. Allowed: {', '.join(sorted(allowed))}", "image")

    if file_storage.mimetype and file_storage.mimetype.lower() not in ALLOWED_MIMES:
        raise ValidationError("Invalid image MIME type", "image")

    max_bytes = int(current_app.config.get("MAX_UPLOAD_MB", 5)) * 1024 * 1024
    stream = file_storage.stream
    stream.seek(0, os.SEEK_END)
    size = stream.tell()
    stream.seek(0)
    if size <= 0:
        raise ValidationError("Uploaded image is empty", "image")
    if size > max_bytes:
        raise ValidationError(f"Image exceeds {current_app.config.get('MAX_UPLOAD_MB', 5)} MB limit", "image")

    try:
        img = Image.open(stream)
        img.verify()
        detected_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError("Uploaded file is not a valid image", "image")
    finally:
        stream.seek(0)

    if detected_format not in ALLOWED_PIL_FORMATS:
        raise ValidationError("Image format not permitted", "image")

    out_ext = ALLOWED_PIL_FORMATS[detected_format]
    target_dir = Path(current_app.config["UPLOAD_FOLDER"]) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    new_name = f"{uuid.uuid4().hex}.{out_ext}"
    file_storage.save(str(target_dir / new_name))
    return f"{subdir}/{new_name}"


def delete_uploaded_image(rel_path: Optional[str]) -> None:
    """Safely delete an uploaded file inside UPLOAD_FOLDER if it exists."""
    if not rel_path:
        return
    base = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    target = (base / rel_path).resolve()
    if str(target).startswith(str(base)) and target.is_file():
        try:
            target.unlink()
        except OSError:
            pass
