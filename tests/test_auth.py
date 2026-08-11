"""HTTP API token tests (signature/expiry/binding to user_id)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import auth  # noqa: E402


def test_roundtrip():
    tok = auth.issue_token("secret", 42, ttl_seconds=60)
    assert auth.verify_token("secret", tok) == 42


def test_wrong_secret_rejected():
    tok = auth.issue_token("secret", 42, ttl_seconds=60)
    with pytest.raises(auth.AuthError):
        auth.verify_token("other", tok)


def test_expired_rejected():
    tok = auth.issue_token("secret", 42, ttl_seconds=-1)
    with pytest.raises(auth.AuthError):
        auth.verify_token("secret", tok)


def test_tampered_rejected():
    tok = auth.issue_token("secret", 42, ttl_seconds=60)
    user, exp, sig = tok.split(".")
    forged = f"999.{exp}.{sig}"  # подменили user_id, подпись не сходится
    with pytest.raises(auth.AuthError):
        auth.verify_token("secret", forged)


def test_malformed_rejected():
    with pytest.raises(auth.AuthError):
        auth.verify_token("secret", "not-a-token")


def test_derive_secret_stable_and_nonempty():
    a = auth.derive_secret("", "pw1234")
    b = auth.derive_secret("", "pw1234")
    assert a == b and a
    assert auth.derive_secret("explicit", "pw") == "explicit"


def test_not_expired_within_ttl():
    tok = auth.issue_token("secret", 7, ttl_seconds=5)
    assert auth.verify_token("secret", tok) == 7
    assert int(tok.split(".")[1]) > int(time.time())
