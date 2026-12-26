import hashlib
import hmac

import pytest
from fastapi import HTTPException

from chainlog_webhook_relay.security import require_relay_secret, verify_github_signature


def test_relay_secret_allows_unconfigured_secret() -> None:
    require_relay_secret(None, None)


def test_relay_secret_rejects_missing_or_wrong_secret() -> None:
    with pytest.raises(HTTPException) as missing:
        require_relay_secret("expected", None)
    assert missing.value.status_code == 401

    with pytest.raises(HTTPException) as wrong:
        require_relay_secret("expected", "wrong")
    assert wrong.value.status_code == 401


def test_github_signature_validation() -> None:
    body = b'{"action":"opened"}'
    signature = "sha256=" + hmac.new(b"secret", body, hashlib.sha256).hexdigest()

    verify_github_signature("secret", body, signature)

    with pytest.raises(HTTPException) as exc_info:
        verify_github_signature("secret", body, "sha256=bad")
    assert exc_info.value.status_code == 401
