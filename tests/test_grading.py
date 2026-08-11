"""M4 tests: deriving the FSRS grade from latency/signals (without an LLM)."""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vocab_tutor.bot.session import derive_grade, latency_grade  # noqa: E402

_HIST = deque([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0])  # p33=4, p66=7


def test_latency_grade_default_when_few_samples():
    assert latency_grade(0.5, deque([1.0, 2.0])) == "good"
    assert latency_grade(None, _HIST) == "good"


def test_latency_grade_percentiles():
    assert latency_grade(2.0, _HIST) == "easy"   # faster than the bottom third
    assert latency_grade(5.0, _HIST) == "good"   # middle
    assert latency_grade(9.0, _HIST) == "hard"   # top third


def test_derive_grade_incorrect_is_again():
    assert derive_grade(False, exact=True, explain_used=False,
                        latency=1.0, latencies=_HIST) == "again"


def test_derive_grade_help_or_inexact_caps_at_hard():
    # an explanation was needed → hard even with a fast exact answer
    assert derive_grade(True, exact=True, explain_used=True,
                        latency=1.0, latencies=_HIST) == "hard"
    # an inexact answer (typo/other form) → hard
    assert derive_grade(True, exact=False, explain_used=False,
                        latency=1.0, latencies=_HIST) == "hard"


def test_derive_grade_by_latency_when_clean():
    assert derive_grade(True, exact=True, explain_used=False,
                        latency=2.0, latencies=_HIST) == "easy"
    assert derive_grade(True, exact=True, explain_used=False,
                        latency=9.0, latencies=_HIST) == "hard"
    # few samples → good
    assert derive_grade(True, exact=True, explain_used=False,
                        latency=2.0, latencies=deque([1.0])) == "good"
