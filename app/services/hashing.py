import hashlib
import re

_WS = re.compile(r"\s+")


def content_hash(text: str) -> str:
    """SHA-256 от текста с нормализованными пробелами."""
    normalized = _WS.sub(" ", text).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()