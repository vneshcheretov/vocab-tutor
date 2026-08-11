"""HTTP API authentication: signed tokens (HMAC-SHA256, no external dependencies).

The model is simple and matches the bot: a single password (`BOT_PASSWORD`) is
exchanged for a token bound to a `user_id` and a lifetime. The token is
self-contained (verified by signature, no server-side state) — convenient both
for stateless frontends (iOS) and for scaling. The signing secret is `AUTH_SECRET`
(derived from the bot password by default).
"""

from __future__ import annotations

import hashlib
import hmac
import time


class AuthError(Exception):
    """Token is invalid, expired, or the signature does not match."""


def _sign(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_token(secret: str, user_id: int, ttl_seconds: int) -> str:
    """Issue a `user_id.exp.sig` token with a lifetime of `ttl_seconds`."""
    exp = int(time.time()) + ttl_seconds
    payload = f"{user_id}.{exp}"
    return f"{payload}.{_sign(secret, payload)}"


def verify_token(secret: str, token: str) -> int:
    """Verify the token and return its `user_id`. Raises `AuthError` on any problem."""
    try:
        user_part, exp_part, sig = token.split(".")
        payload = f"{user_part}.{exp_part}"
        exp = int(exp_part)
        user_id = int(user_part)
    except (ValueError, AttributeError) as e:
        raise AuthError("malformed token") from e
    if not hmac.compare_digest(sig, _sign(secret, payload)):
        raise AuthError("signature mismatch")
    if exp < int(time.time()):
        raise AuthError("token expired")
    return user_id


def derive_secret(auth_secret: str, bot_password: str) -> str:
    """Signing secret: an explicit `AUTH_SECRET`, or derived from the bot password."""
    return auth_secret or hashlib.sha256(f"vocab-auth:{bot_password}".encode()).hexdigest()
