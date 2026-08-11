# vocab_tutor — learning-side roadmap

> Plan version: combines a review of the current code (`develop`), ideas from the
> document on long-term retention, and the requirement to "show the word immediately
> if the learner didn't name it." Speaking is excluded from scope.

---

## Principles everything is derived from

1. **Two channels, not one.** The plan (`/review`) is expensive, precise, writes to
   FSRS, and stays within 8–10 minutes. Recycling is cheap, contextual, doesn't touch
   the schedule, and lives in practice. Don't mix them.
2. **The axis of progression is the card's `stability`, not the calendar or the attempt
   number.** No second schedules alongside FSRS.
3. **A failure isn't a punishment but an occasion for a quality showing.** Floundering
   doesn't help memory; quickly presenting the answer plus re-testing later does.
4. **A progress axis exists only if a stream of real events stands behind it.** We don't
   draw anything "by eye."

---

## Part I. Core: changes to the review plan

### M1. The "didn't name it → showed it → typed it" loop (the main change)

Replaces the current "wait for an answer or a `skip` command" logic.

**Card display states:**

```
question
  ├── correct answer  → closed, FSRS: good/easy (see M3)
  ├── wrong answer ───────────────┐
  └── silence T_reveal sec ───────┤
                                  ▼
                          REVEAL: word + example
                                  ▼
                    consolidation step: "type the word"
                                  ▼
                 requeue after 4–6 cards
                                  ▼
                      re-ask with a different type → closed
```

**Details:**

- `T_reveal` is adaptive: `median(latency of the user's correct answers) * 2.5`,
  clamped to the 8–20 sec range. Until statistics accumulate — 12 sec.
- **The first wrong answer → reveal immediately**, no "try again." A second blind
  attempt gives almost nothing and just annoys.
- **REVEAL shows not a bare word but a pair + context:** the word itself, the
  translation, the sentence with the blank already filled. This is the study trial the
  whole thing is for.
- **The consolidation step is typing the word by hand** (not a "got it" button). Copying
  letter by letter gives orthographic encoding and guarantees the learner read it. The
  check is lenient: a match up to diacritics — move on.
- **Requeue after 4–6 cards**, not as the next question (otherwise it's a working-memory
  test, not retrieval). On the re-ask — **the same sentence** as in the reveal; a new
  context is given the next day.
- The type on the re-ask is different: failed `recognition` → we re-ask
  `production`, failed a cloze → a simple translation.
- We lower `MAX_RETRIES` 3 → **2**: now every failure is accompanied by a full showing,
  so a third attempt is redundant.
- **FSRS is still written once per session, on the first attempt.** A reveal (on silence
  or on a mistake) = `again`.
- If the answer arrives after the reveal — we process it normally, but don't raise above
  `hard`.

### M2. The first encounter with a word — not a test

Right now a new word is asked immediately. For A1–A2 that's a guaranteed `again` out of
nowhere.

The first showing of a new word = an introduction card: the word, translation, emoji,
an example sentence, then straight to typing the word. The FSRS rating from this showing
is **not written** (the card is created in the new state, `due = tomorrow`). The real
test is the next day, and the learner comes to it having already seen the word.

### M3. Separate FSRS cards per direction

The `fsrs_card` JSON in `words` → a table `fsrs_cards (word_id, direction) → card`.

Directions as standalone skills: `recognition`, `production`, `context`
(cloze), `listening` (later, if we do TTS). A word mature in recognition starts almost
from scratch in production — right now both skills are written into one `stability`, and
the intervals inevitably drift.

**Opening a new direction:** when the previous one's `stability` crosses a threshold, a
card for the next one is created seeded with `stability = prev_stability * 0.3`, not from
zero.

**Ladder (`exercise_type_for(card, level)`):**

| State | What we show |
|---|---|
| new | introduction (M2) |
| `recognition`, stability < 2 days | `translate` foreign→native |
| `production`, stability 2–10 days | `translate` native→foreign |
| `context`, stability 10–21 days | `fill_blank` |
| mature, > 21 days | immersion + moves into recycling (Part II) |

`/mode` stays but changes meaning: it's a **ceiling** ("don't push me above
production"), not a fixed mode.

Migration: existing `fsrs_card`s move into the row with the user's current direction, the
other directions are created lazily.

### M4. The FSRS rating — not entirely from the LLM

The LLM answers the question "is it correct," FSRS asks "how hard was it to recall."
These are different axes and shouldn't be mixed.

- LLM → binary: `again` / not-`again`. A shorter prompt, a steadier answer.
- `hard` / `good` / `easy` → derived from latency (the user's own percentiles), whether a
  spoiler was opened, the presence of a typo, and the fact of a reveal.

### M5. Cloze verification at pre-generation

"The context unambiguously implies the word" — right now that's a wish in the prompt. We
check it with one cheap call on the cold path (`scheduler`, the cache is underfilled
anyway): give the model a sentence with `___` **without the target word** and ask it to
fill it. A match or a synonym → good. No → regenerate. This also catches cognates
"leaking" near the blank.

### M6. Small but cheap

- The sentence translation for a cloze goes **under a spoiler**, not in the open.
- Use `Word.example` as a basis when generating the context, if it exists.
- Log every wrong free-form answer: `(word_id, user_answer, verdict,
  latency)`. This is raw material for M7 and Part II — right now it's simply discarded.

### M7. Quiz distractors from real confusions

Random distractors are replaced with: first, words the learner actually gave as wrong
answers to this word (from the M6 log), topped up from the same LLM group.

---

## Part II. The second layer: recycling without writing to FSRS

Everything below lives in the `/groups` channel and **doesn't touch the schedule**. Daily
— at most one activity, on a button, not forced.

### R1. Generative text over a batch of words *(the most valuable thing here)*

We take 8–10 words with a close `due_at` from one or two groups, generate a coherent
120–150-word text at the CEFR level where they occur naturally, plus 2–3 comprehension
questions.

One generation serves ten words and gives a **re-encounter instead of a re-interrogation**
— exactly what Anki and Quizlet can't. The whole pipeline for this is already assembled:
the generator, the cache, the level, the groups.

### R2. Contrastive tasks

"Which is more natural?" over a pair of close variants. The content depends on the
language and level, it's not universal:

- **Spanish A1–A2:** noun gender, ser/estar, prepositions, basic collocations
  (`tener hambre`, `hacer una pregunta`);
- **English Upper-Int:** synonym sets and collocations
  (`increase / boost / enhance sales`).

The source of pairs is first the confusion log (M6), second an LLM by group.

### R3. Chat mode with the tutor + per-word missions

Free **text** dialogue inside the bot (the intent router already exists). On top of it —
a mission: 3–5 active words, occurrences checked by lemmas in the user's messages,
credited automatically.

Without chat mode the missions are unverifiable, so only in this order.

### R4. Word profile

Not a new entity — a visualization of the M3 cards: bars per direction
(recognition / production / context) where the length = `stability`. Exactly as many axes
as are actually measured.

---

## What we deliberately don't do

- **Ghost reviews** — they duplicate FSRS and ruin its calibration. If you want old words
  to come back more often, that's one knob, `desired_retention` (0.9 → 0.93).
- **A calendar "word lifetime"** (Day 3 / Day 7 / Day 21…) — a competing second schedule.
  The progression is right, the axis is wrong: we take `stability` (M3).
- **Speaking and voice input** — out of scope.
- **A seven-scale profile** with "natural usage 30%" — there's nothing to fill it with,
  it's a drawn dashboard.
- *Open question:* listening (TTS + audio cloze) — this is **not** speaking but a separate
  perception skill that isn't trained at all right now. If "speaking not needed" meant
  voice in general — we cross this out too.

---

## Order of work

| Stage | Content | Volume |
|---|---|---|
| **1** ✅ | M1 reveal loop, M2 introduction, M6 (spoiler + log) | implemented |
| **2** ✅ | M3 separate cards + ladder + migration | implemented |
| **3** ✅ | M4 rating from latency, M5 cloze verification | implemented |
| **4** ✅ | R1 generative texts, R4 word profile, M7 distractors | implemented |
| ~~5–6~~ | ~~R2 contrastive tasks, R3 chat + missions~~ | cut (see below) |

Stage 2 is the most unpleasant, but postponing it is the most expensive of all: the later
it happens, the more live data has to be migrated.

---

## Checking that things didn't get worse

Three LLM nodes on the critical path (`check_answer`, the cloze generator, the intent
router) can't currently be changed safely — a regression would be silent.

- **Golden set for the grader:** ~150 frozen examples
  `(question, user answer, reference verdict)`, metric — agreement.
  The data is already accumulating in sessions and in the M6 log.
- **Cloze validity:** the fraction of sentences that pass the M5 check on the first try.
- **Behavioral:** the fraction of reveals on the first attempt (should fall), the median
  session length in minutes (should not rise above 10), the fraction of days with a
  completed session — the single most important metric of all.

---

## Implemented in Stage 1

**M1 — the reveal loop.** `bot/session.py` + `bot/handlers.py`:
- the first wrong answer / "I don't know" / silence of `T_reveal` → `_reveal`: showing the
  word + translation + the sentence with the blank filled, then the consolidation step
  "type the word" (`_handle_consolidation`, the lenient check `consolidation_ok` —
  case- and diacritics-insensitive);
- `T_reveal` adaptive: the median latency of the user's correct answers × 2.5,
  clamped to [8, 20] sec, under 5 samples — 12 sec (`SessionManager.reveal_timeout`,
  latencies in process memory). The silence timeout is an `asyncio` task on the session,
  cancelled on any input;
- a failed word returns to the queue after 4–6 cards (`requeue` is now an
  `insert`, not an `append`), `MAX_RETRIES` 3 → 2;
- FSRS is written once per session on the first outcome (a failure = `again`).

**M2 — introduction.** A new word (`reps == 0` and no mark in `word_intro`) is shown as an
introduction card (word + translation + emoji + an example or LLM context), FSRS isn't
written; after typing, the word is deferred to tomorrow (`Store.defer_word`) and marked
via `Store.mark_introduced`.

**M6 — small stuff.** The sentence translation in a cloze is moved under a
`<tg-spoiler>`; generation relies on `Word.example` if it exists; every wrong free-form
answer is written to the `wrong_answers` table `(word_id, user_answer, verdict, latency_ms, exercise_type)`.

Storage: added the tables `word_intro` and `wrong_answers` (`CREATE TABLE IF NOT
EXISTS`, no ALTER/data migration). Pure-logic tests — `tests/test_learning_stage1.py`.

**Deliberate simplifications (not literally as in the plan):**
- "an answer after reveal is no higher than `hard`" isn't implemented: after a reveal
  comes a typing step, not a free re-ask, so the grade stays `again` (stricter than
  hard) — an over-simplification in favor of the simple "FSRS once per session" write;
- "the same example on the re-ask" isn't enforced: the re-ask uses a different exercise
  type (the existing rotation), and the sentence is generated anew;
- "recognition → production on the re-ask" is deferred to M3 (separate cards);
  for now a re-ask is a rotation of fill_blank ↔ translate.
- The interactive part (the silence timer, the typing step) isn't exercised live in this
  environment (no Telegram/tokens) — it's covered by unit tests on pure logic,
  but needs verification on a live bot.

## Implemented in Stage 2 (M3)

**Separate skill cards.** The new table `fsrs_cards (word_id, direction)`
is the source of truth for scheduling; `words.*` (due/interval/stability/reps/lapses)
became a denormalised **mirror** for statistics (`_refresh_mirror`: due=min,
reps/lapses=sum, stability/interval=max over the word's cards). `add_word` creates a
"recognition" skill card. `record_review(word_id, grade, type, resp, *,
direction=...)` — a backward-compatible signature (recognition by default).

**Ladder (`models.SKILLS` + `SKILL_EXERCISE`).** The exercise type is now set by the
card's skill, not the attempt number:
- recognition → translation foreign→native, production → translation native→foreign,
- context → cloze (hints in the native language), immersion → cloze monolingually.
The word's skill in the plan comes from `get_due_plan` → into the session (`session.skills`,
`current_skill`), from which the generation/check direction and the FSRS write are taken.

**Opening the next skill.** In `record_review`, after the review, if stability
crossed the threshold (`SKILL_GRADUATE_AT` = 2/10/21 days for rec/prod/context) and the
ceiling allows, the next skill opens seeded with `stability = prev*0.3`
(`srs.seed_card`: the card is immediately in the Review state, first showing ≈ seed days
away). Verified by a test: `prod.stability == rec.stability * SEED_FACTOR`.

**`/mode` = ceiling.** `es_direction/en_direction` is no longer a fixed mode
but the top skill of the ladder (`CEILING_RANK`). The default for new users is
`immersion` (the full ladder). The `/mode` UI is rewritten around "up to which skill to grow."

**Migration.** `db._migrate_cards` (idempotent, in `init_db`): words without cards
get a card in the direction of the user's current mode, carrying over the accumulated
reps/lapses/stability from `words`. The new table + the `review_log.direction` column are
additive, without repacking data.

**Known simplifications / what to watch:**
- at most one skill per word makes it into the daily plan (the highest-priority one) — if
  a word has two skills "due" on the same day, the second waits for the next day. A
  simplification to avoid duplicating a word in a session;
- the recognition=2-day threshold: an FSRS "good" yields stability ≈3, so production
  opens practically after the first successful answer — this matches the plan's numbers,
  but the threshold is easy to raise if desired;
- **important for an existing user:** if their `/mode` was `recognition`
  or `production`, it's now a CEILING — words won't go higher without `/mode`.
  The migration doesn't touch the mode value (following the letter of the plan); raise the
  ceiling via `/mode` if you want the full ladder;
- `exercise_type_for` and `DIRECTION_SHORT` remain in the code but are no longer used on
  the live path (the type is determined by the skill).

## Implemented in Stage 3 (M4 + M5)

**M4 — rating not from the LLM.** `check_answer` is now binary: the LLM returns only
`is_correct` + `feedback` (a schema without `grade`, a shorter and steadier prompt).
We derive the difficulty ourselves (`session.derive_grade`):
- incorrect → `again`;
- "🔎 Word breakdown" was needed (`session.explain_used`) or the answer is inexact
  (`consolidation_ok(answer, expected)` = False → typo/other form) → `hard`;
- otherwise — by the percentiles of the user's own latency
  (`latency_grade`: bottom third → easy, middle → good, top third → hard;
  while < 5 samples — good). The latency of correct answers accumulates in `SessionManager`.
- Telegram doesn't track the spoiler hint (client-side), so that signal
  isn't used — instead there's the observable "Word breakdown" button.

**M5 — cloze verification.** `provider.verify_cloze`: the model is given a sentence with
`___` WITHOUT the target word and asked to fill it; a match with the expected (normalised)
→ the context is unambiguous. Called on the cold path (`scheduler` pre-generation):
on a failure the sentence is regenerated (up to `CLOZE_VERIFY_TRIES=2`), otherwise the
best attempt is cached. The live path (a cache miss in a session) isn't verified, so as
not to add latency — as intended (the check is on the cold path).

**Simplifications:** synonyms in verify_cloze aren't separated from "a different word" —
a mismatch is treated as ambiguity and leads to regeneration (stricter than the plan,
but safe: it only affects the quality of pre-generation). Pure-logic grading tests —
`tests/test_grading.py`; verify_cloze/the binary check weren't run live (no tokens).

## Implemented in Stage 4 (R1 + R4 + M7); R2/R3 cut

Part II is deliberately trimmed: we do only the cheap and valuable, R2 (contrastive
tasks) and R3 (chat + missions) are skipped — R3 is the most expensive and nearly
unverifiable without a live bot, R2 needs content design per language/level.

**R1 — generative text over a batch of words** (the most valuable of Part II).
`provider.generate_reading(words, …)` → a coherent 120–150-word CEFR-level text
where the words occur naturally, + 2–3 comprehension questions. The button
"📖 Text on your words (recycling)" in `/groups`; we take up to 10 words via
`store.recycling_words` (those "in progress" first, by due date), the target words are
bolded (`_highlight`), the questions with answers under a spoiler. Recycling: it doesn't
touch FSRS, only `log_practice(..., "reading")` for statistics. The questions are
self-check (spoiler), without an interactive breakdown: the value is in the text itself
(a re-encounter with the word in context), not in a quiz.

**R4 — word profile.** The `/word <word>` command: finds the word in the active (or
another) profile and shows the skill ladder as `_skill_bar` bars (length =
√stability, ~21 days ≈ 5/10) + "closed / not started yet / opened." The data —
`store.word_skills` (the M3 cards). It visualizes the already-built ladder.

**M7 — quiz distractors from confusions.** `store.confusions(word_id)` — the learner's
actual wrong answers to this word from the `wrong_answers` log (M6), deduped
case-insensitively, freshest first. `_quiz_options(correct, pool, preferred)` takes them
into the distractors with priority, then tops up from pool (the same group). Backward
compatible (preferred defaults to None).

Tests: `tests/test_recycling.py`. `generate_reading`/`_highlight` weren't run live
(no tokens) — but the wrapper and word selection are covered.
