import os
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


def validate_image_file(file_obj):
    """
    Validates uploaded image files for format, size (<= 5MB), and binary integrity.
    """
    if not file_obj:
        return

    ext = os.path.splitext(getattr(file_obj, "name", ""))[1].lower()
    if ext and ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported image format '{ext}'. Allowed formats: JPG, JPEG, PNG, WEBP."
        )

    size = getattr(file_obj, "size", None)
    if size is not None and size > MAX_IMAGE_SIZE_BYTES:
        max_mb = MAX_IMAGE_SIZE_BYTES / (1024 * 1024)
        raise ValidationError(
            f"Image file size exceeds the {max_mb:.0f} MB maximum limit."
        )

    # Verify the uploaded binary stream is a readable image
    try:
        pos = file_obj.tell() if hasattr(file_obj, "tell") else None
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        img = Image.open(file_obj)
        img.verify()
        if hasattr(file_obj, "seek"):
            file_obj.seek(pos or 0)
    except (UnidentifiedImageError, OSError, ValueError):
        raise ValidationError("Uploaded file is not a valid image.")
