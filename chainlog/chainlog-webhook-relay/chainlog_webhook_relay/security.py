import hashlib
import hmac
from typing import Optional

from fastapi import HTTPException, status


def require_relay_secret(configured_secret: Optional[str], provided_secret: Optional[str]) -> None:
    if not configured_secret:
        return
    if not provided_secret or not hmac.compare_digest(provided_secret, configured_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid relay secret.",
        )


def verify_github_signature(secret: Optional[str], body: bytes, signature_header: Optional[str]) -> None:
    if not secret:
        return
    if not signature_header or not signature_header.startswith("sha256="):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid GitHub signature.",
        )

    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature_header):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid GitHub signature.",
        )
