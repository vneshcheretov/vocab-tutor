"""HTTP API (FastAPI) tests — a second entry point over the same core."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor import db  # noqa: E402
from vocab_tutor.api import create_app  # noqa: E402
from vocab_tutor.backend import Store  # noqa: E402
from vocab_tutor.models import CheckResult, Exercise  # noqa: E402

PASSWORD = "pw1234"


class FakeProvider:
    async def assign_groups(self, words, base, existing):
        return {}

    async def generate_exercise(self, word, direction, base, exercise_type="fill_blank",
                                level="A2"):
        if exercise_type == "translate":
            if direction == "recognition":
                return Exercise(word.id, "translate", f"Переведи: {word.term}", word.translation)
            return Exercise(word.id, "translate", f"Как будет: {word.translation}", word.term)
        return Exercise(word.id, "fill_blank", f"Вижу ___ ({word.translation}).", word.term,
                        {"translation": f"[{word.term}]", "hint": word.translation})

    async def check_answer(self, word, exercise, answer, direction, base):
        ok = answer.strip().lower() == (exercise.expected or "").strip().lower()
        return CheckResult(is_correct=ok, grade="good" if ok else "again",
                           feedback="ok" if ok else "no")


def _client() -> TestClient:
    conn = db.connect(":memory:")
    db.init_db(conn)
    return TestClient(create_app(Store(conn), FakeProvider(),
                                 auth_secret="s", password=PASSWORD))


def _auth(c: TestClient, user_id: int = 1) -> dict:
    r = c.post("/auth/token", json={"user_id": user_id, "password": PASSWORD})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health_and_languages():
    c = _client()
    assert c.get("/health").json() == {"status": "ok"}
    langs = c.get("/languages").json()
    assert {"ru", "en", "es", "fr", "de", "zh"} <= set(langs)


def test_auth_required_and_scoped():
    c = _client()
    assert c.get("/users/1/words").status_code in (401, 403)
    assert c.post("/auth/token", json={"user_id": 1, "password": "x"}).status_code == 401
    h = _auth(c, 1)
    assert c.get("/users/2/words", headers=h).status_code == 403
    assert c.get("/users/1/words", headers=h).status_code == 200


def test_add_list_delete_words():
    c = _client()
    h = _auth(c)
    r = c.post("/users/1/words", headers=h,
               json={"text": "Цвета\nazul - синий\nrojo - красный", "language": "es"})
    assert r.status_code == 200 and r.json()["added"] == 2 and r.json()["group"] == "Цвета"

    ws = c.get("/users/1/words", headers=h, params={"language": "es"}).json()
    assert {w["term"] for w in ws} == {"azul", "rojo"}

    groups = c.get("/users/1/groups", headers=h, params={"language": "es"}).json()
    assert any(g["group"] == "Цвета" and g["count"] == 2 for g in groups)

    plan = c.get("/users/1/plan", headers=h, params={"language": "es"}).json()
    assert plan["new_words"] == 2 and plan["done_today"] is False

    d = c.delete("/users/1/groups/Цвета", headers=h, params={"language": "es"}).json()
    assert d["deleted"] == 2
    assert c.get("/users/1/words", headers=h, params={"language": "es"}).json() == []


def test_session_loop_over_http():
    c = _client()
    h = _auth(c)
    c.post("/users/1/words", headers=h, json={"text": "Цвета\nazul - синий", "language": "es"})

    view = c.post("/users/1/session/start", headers=h,
                  json={"mode": "review", "language": "es"}).json()
    assert view["phase"] == "question" and view["planned"] == 4

    for _ in range(10):
        if view["phase"] != "question":
            break
        card = view["card"]
        answer = "синий" if card["skill"] == "recognition" else "azul"
        view = c.post("/users/1/session/answer", headers=h,
                      json={"text": answer, "latency_ms": 1200}).json()

    assert view["phase"] == "finished"
    assert view["summary"]["done"] == 4
    again = c.post("/users/1/session/start", headers=h,
                   json={"mode": "review", "language": "es"}).json()
    assert again["phase"] == "empty" and again["reason"] == "done_today"
