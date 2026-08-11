# vocab_tutor — roadmap: grammar topics and exercises

> Plan version: extends the core (`develop`) with a second subject area — grammar.
> Builds on what's already built for vocabulary: the FSRS skill ladder, the session
> engine (`session_engine`), generation via structured outputs, native checking, the
> technique selection (`/techniques`), i18n. Speaking is still excluded from scope.

---

## Principles everything is derived from

1. **A grammar topic is as much a learnable item as a word.** It has its own
   FSRS card (per skill), its own `due_at`, its own growth. No second schedules
   alongside FSRS — we reuse the whole interval axis.
2. **A separate track, not mixed into `/review`.** The vocabulary plan stays
   within 8–10 minutes; grammar is its own channel (`/grammar`) with its own budget.
   Mixing overloads and blurs both goals. (Cf. the "two channels" principle from the vocabulary plan.)
3. **A rule is shown, not memorised blindly.** Before the drill — a short
   rule card with an example (the same trick as M2 "introduction" for new words).
4. **Generation quality matters more than quantity.** Grammar tasks are easy to make
   ambiguous. Every generated exercise passes an answer-uniqueness validator
   (an analog of `verify_cloze`), otherwise it's regenerated.
5. **Checking is native, not pedantic.** We reuse the tolerant `check_answer`
   (accepts synonymous forms, typos, case). On a mistake — a short
   rule explanation, not just "incorrect."
6. **Content is part of the app, progress is in the user's DB.** The topic catalogue rides
   with the code (like `locales.py`); the DB holds only which topics the learner enabled
   and how they're progressing through them (like words: content is static, progress is personal).

---

## Part I. Data model

Grammar is a branch **parallel** to vocabulary: separate tables, so as not to touch
`words`/`fsrs_cards` and not risk the current behavior. The skill ladder and the
`Exercise` format are reused as-is.

### Catalogue (in code)

`src/vocab_tutor/grammar_catalog.py` — a static registry of topics, modeled on `locales.py`:

```python
# language → list of topics; the key is stable and doesn't change (progress lives by it).
GRAMMAR_CATALOG = {
    "es": [
        Topic(key="ser_estar", title="Ser vs Estar", level="A2",
              rule="Ser — permanent/essence; estar — state/place…",
              examples=["Soy médico.", "Estoy cansado.", "La casa está aquí."]),
        Topic(key="por_para", title="Por vs Para", level="B1", rule="…", examples=[...]),
        Topic(key="preterito_imperfecto", title="Pretérito vs Imperfecto", level="B1", …),
        Topic(key="subjuntivo_triggers", title="Subjunctive triggers", level="B1", …),
        Topic(key="gender_agreement", title="Gender/number agreement", level="A1", …),
        Topic(key="clitic_pronouns", title="Clitic pronouns", level="A2", …),
        # …6–8 topics for the MVP
    ],
    # en/fr/de/zh — in later stages
}
```

### Tables (in the DB)

```sql
-- Topics enabled by the learner + their "meta" (a snapshot from the catalogue at enable time).
CREATE TABLE grammar_topics (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    language    TEXT    NOT NULL,          -- the learning language
    key         TEXT    NOT NULL,          -- the stable topic key from the catalogue
    title       TEXT    NOT NULL,
    level       TEXT    NOT NULL DEFAULT 'A2',
    rule        TEXT    NOT NULL DEFAULT '',   -- a short rule (for the introduction card)
    examples    TEXT    NOT NULL DEFAULT '[]', -- JSON: examples
    created_at  TEXT    NOT NULL,
    enabled     INTEGER NOT NULL DEFAULT 1,
    UNIQUE(user_id, language, key)
);

-- An FSRS card per topic skill — mirrors the fsrs_cards structure for words.
CREATE TABLE grammar_cards (
    topic_id      INTEGER NOT NULL,
    skill         TEXT    NOT NULL,        -- recognition|production|context|immersion
    card          TEXT    NOT NULL,        -- py-fsrs JSON
    due_at        TEXT    NOT NULL,
    interval_days REAL    NOT NULL DEFAULT 0,
    stability     REAL    NOT NULL DEFAULT 0,
    difficulty    REAL    NOT NULL DEFAULT 0,
    reps          INTEGER NOT NULL DEFAULT 0,
    lapses        INTEGER NOT NULL DEFAULT 0,
    opened_at     TEXT    NOT NULL,
    PRIMARY KEY (topic_id, skill)
);

-- A cache of generated exercises (like exercise_cache): warm-up + reuse.
CREATE TABLE grammar_exercise_cache (
    topic_id   INTEGER NOT NULL,
    skill      TEXT    NOT NULL,
    payload    TEXT    NOT NULL,           -- Exercise JSON (prompt/expected/meta)
    uses_left  INTEGER NOT NULL DEFAULT 3,
    created_at TEXT    NOT NULL
);

-- Answer log (like review_log) — the source of grammar statistics.
CREATE TABLE grammar_log (
    topic_id    INTEGER NOT NULL,
    answered_at TEXT    NOT NULL,
    grade       INTEGER NOT NULL,          -- 0..3
    skill       TEXT    NOT NULL,
    exercise_type TEXT  NOT NULL,
    response_text TEXT
);
```

**Why parallel tables rather than a shared `fsrs_cards`.** The MVP doesn't touch
vocabulary — less risk and fewer migrations. Long-term (the G-unification stage) `fsrs_cards`
can be generalised to `(item_type, item_id, skill)`, and the engine to an `Item`
protocol (kind = `word` | `grammar`). For now a thin adapter is enough.

---

## Part II. The skill ladder for grammar

The same ladder `recognition → production → context → immersion` and the same growth
thresholds (`SKILL_GRADUATE_AT`, seeding `prev*0.3`), but with a grammatical meaning:

| Skill | What the learner does | Task type | Check |
|---|---|---|---|
| **recognition** | pick the correct form | multiple choice (ser/estar) | exact/by index, no LLM |
| **production** | put the form into a sentence | fill-blank (one sentence) | `check_answer` (native) |
| **context** | the same form in a short paragraph | fill-blank in context | `check_answer` |
| **immersion** | transformation/free production | "rewrite in the past," answer by the rule | LLM grading + explanation |

`/techniques` applies here too: the learner picks a subset of skills (the same
checkbox UI), and growth respects the choice (already implemented via `skills_for`).

---

## Part III. Exercise generation and validation

A new provider method (structured output, like for vocabulary):

```python
async def generate_grammar_exercise(
    topic: Topic, skill: str, level: str, base_language: str,
    seed_words: list[Word] | None = None,   # synergy (see Part VI)
) -> Exercise: ...
```

Returns an `Exercise`:
- `prompt` — a sentence with `___` (or a "rewrite…" instruction);
- `expected` — the correct form/answer (for recognition — plus `meta["options"]`);
- `meta` — `{"explanation": <a short rule for this exact case>,
  "translation": <the sentence's translation>, "distractors": [...]}`.

**A validator (mandatory from the very start)** — an analog of `verify_cloze`:

```python
async def verify_grammar_exercise(topic, exercise, base_language) -> bool:
    # "Is the correct answer unique? Is there a second acceptable form?
    #  Does the answer match the topic?" → yes/no. No — regenerate (up to N times).
```

This is the key to keeping the bot from being "strict at the wrong moment": we don't
release into a session a task where two variants are correct.

**Cold path.** A nightly batch pre-generation (`scheduler.tick`) warms up
`grammar_exercise_cache` for the topics of the daily grammar plan — as is already done for
context clozes. The model is cheap (`OPENAI_MODEL_PREGEN`).

---

## Part IV. The learning loop

The loop is **the same** as for vocabulary (M1: "didn't answer → showed the rule →
consolidated"), reused via `session_engine`. The only differences are in the card content.

```
rule card (for a new topic, FSRS not written — introduction)
        ▼
question (a task by skill)
  ├── correct         → closed, FSRS good/easy (by latency)
  ├── incorrect ───────┐
  └── gave up/timeout ──┤
                       ▼
             REVEAL: the correct form + a short rule explanation
                       ▼
        consolidation step: type the correct form
                       ▼
             requeue after 4–6 cards
```

Implementation: we make the engine generic over the "item." The minimal path for the MVP
is a `GrammarEngine` mirroring `SessionEngine` but working with the `grammar_*`
tables and `generate_grammar_exercise`; the shared pure functions (`derive_grade`,
`consolidation_ok`, the ladder, `skills_for`) are reused directly. At the unification stage
— a single engine with a storage adapter.

---

## Part V. Integration into the app

- **`/grammar`** — a separate command: a list of topics (☑️ enable/disable), starting a
  daily grammar session. Modeled on `/groups`/`/techniques`.
- **A separate daily budget** `grammar_daily_limit` (modest by default, e.g.
  6–10 cards), so as not to compete with `/review`.
- **Catalogue → enabling.** Enabling a topic creates a row in `grammar_topics` +
  a recognition card (`due` immediately), then — the usual growth.
- **Statistics.** A `/stats`-like grammar summary from `grammar_log`
  (per topic: recognized/in progress/consolidated, as for words).
- **HTTP API** (stage G4): `/users/{id}/grammar/topics`, `/grammar/session/*` —
  reuse the generalised engine; the frontend (including iOS) gets grammar via the same
  contract as vocabulary.
- **i18n.** Rules/explanations — in `base_language`; the UI — via the existing `t()`.

---

## Part VI. Synergy with vocabulary (the differentiator)

The killer feature that makes it all more interesting than Quizlet: generating grammar
drills **on the words the learner is currently studying**. `generate_grammar_exercise`
receives `seed_words` (several due/learning words from the profile), and the fill-blank
sentence simultaneously reinforces both the rule and the vocabulary. We don't write the
word's FSRS twice (a grammar session drives only grammar cards), but the vocabulary
"circulates" in a familiar context — pure recycling.

---

## Part VII. Stages

- **G1 — foundation.** Tables + the ES catalogue (6–8 topics) + rule cards +
  recognition (multiple choice) + FSRS + `/grammar` + enabling topics.
  A minimal working cycle on a single skill.
- **G2 — production and context.** The production/context skills (fill-form),
  the ladder + `/techniques`, **the generation validator**, cache + nightly warm-up.
- **G3 — immersion.** Immersion: transformation/free production with
  LLM grading and a rule explanation on a mistake.
- **G4 — API.** Generalise the engine to an `Item` protocol; grammar HTTP endpoints,
  grammar statistics.
- **G5 — synergy.** Drills on the learner's words (`seed_words`), recycling.
- **G6 — language scale.** en/fr/de/zh catalogues, i18n of rules, topics by level.

Recommendation: stop at **G1–G3** as a self-sufficient product, and go further by
interest.

---

## Part VIII. What's reused / what's new

| Reused as-is | New |
|---|---|
| FSRS (`srs`), thresholds, growth seeding | The `grammar_*` tables |
| The skill ladder, `skills_for`, `/techniques` | The topic catalogue (`grammar_catalog.py`) |
| The session loop (M1 reveal/consolidation) | `generate_grammar_exercise` + `verify_grammar_exercise` |
| `derive_grade` (latency), the native `check_answer` | `GrammarEngine`/storage adapter |
| Nightly batch pre-generation, the cache pattern | The `/grammar` command + budget |
| i18n (`t`), structured outputs | Generalising the engine to `Item` (G4) |

---

## Risks and how we mitigate them

1. **Content curation** — the most labor-intensive. Mitigation: an MVP on one language and
   6–8 topics; the rest as interest grows.
2. **Ambiguous tasks** — an answer-uniqueness validator from the first stage;
   without passing the validator an exercise doesn't go into a session.
3. **Scope creep / plan overload** — grammar as a separate track and budget,
   not mixed into `/review`.
4. **LLM cost** — recognition without an LLM (exact comparison), production/context
   from the cache (nightly warm-up with a cheap model), LLM grading only on immersion.
```
