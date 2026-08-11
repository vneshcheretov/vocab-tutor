"""Аутентификация HTTP-API: подписанные токены (HMAC-SHA256, без внешних зависимостей).

Модель простая и под стать боту: единый пароль (`BOT_PASSWORD`) обменивается на
токен, привязанный к `user_id` и сроку жизни. Токен самодостаточен (проверяется
подписью, состояние на сервере не нужно) — это удобно и для stateless-фронтов
(iOS), и для масштабирования. Секрет подписи — `AUTH_SECRET` (по умолчанию
производный от пароля бота).
"""

from __future__ import annotations

import hashlib
import hmac
import time


class AuthError(Exception):
    """Токен невалиден, просрочен или подпись не сходится."""


def _sign(secret: str, payload: str) -> str:
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_token(secret: str, user_id: int, ttl_seconds: int) -> str:
    """Выдать токен `user_id.exp.sig` со сроком жизни `ttl_seconds`."""
    exp = int(time.time()) + ttl_seconds
    payload = f"{user_id}.{exp}"
    return f"{payload}.{_sign(secret, payload)}"


def verify_token(secret: str, token: str) -> int:
    """Проверить токен и вернуть `user_id`. Бросает `AuthError` при любой проблеме."""
    try:
        user_part, exp_part, sig = token.split(".")
        payload = f"{user_part}.{exp_part}"
        exp = int(exp_part)
        user_id = int(user_part)
    except (ValueError, AttributeError) as e:
        raise AuthError("некорректный формат токена") from e
    if not hmac.compare_digest(sig, _sign(secret, payload)):
        raise AuthError("подпись не сходится")
    if exp < int(time.time()):
        raise AuthError("токен просрочен")
    return user_id


def derive_secret(auth_secret: str, bot_password: str) -> str:
    """Секрет подписи: явный `AUTH_SECRET` или производный от пароля бота."""
    return auth_secret or hashlib.sha256(f"vocab-auth:{bot_password}".encode()).hexdigest()
