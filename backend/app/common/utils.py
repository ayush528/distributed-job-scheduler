"""
Common utility helpers shared across feature modules.
"""
import re
import unicodedata


def slugify(value: str, max_length: int = 100) -> str:
    """
    Convert a string to a URL-safe slug.

    Example: "My Cool Project!" → "my-cool-project"
    """
    # Normalize unicode (NFC → NFD → ASCII)
    value = unicodedata.normalize("NFD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    # Lowercase and replace non-alphanumeric with hyphens
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    value = re.sub(r"[-\s]+", "-", value)
    return value[:max_length]
