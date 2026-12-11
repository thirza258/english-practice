# English Practice Diagnostic

A Django app with guided English courses and three practice modes:

## English courses

Open `/courses/` or choose **Explore English courses** on the home page.

| Course | URL | Lessons |
| --- | --- | --- |
| English participles | `/courses/participles/` | Present and past forms, continuous/perfect/passive constructions, adjectives, and participle clauses |
| Write better English | `/courses/better-writing/` | Clear sentences, developed paragraphs, connections, and revision |
| Tell a better story | `/courses/storytelling/` | Character goals, plot, scenes and dialogue, and endings |
| How to ace IELTS Speaking | `/courses/ielts-speaking/` | Answer development, Parts 1–3, fluency, pronunciation, paraphrasing, and follow-up questions |
| How to ace IELTS Reading | `/courses/ielts-reading/` | Evidence, paraphrases, True/False/Not Given, headings, completion tasks, and timed accuracy |
| How to ace IELTS Writing | `/courses/ielts-writing/` | Task analysis, Task 1 overviews and comparisons, Task 2 arguments, and precise revision |
| How to ace IELTS Listening | `/courses/ielts-listening/` | Prediction, corrections, distractors, map directions, lecture structure, and recovery |

The three general English courses contain four lessons each; the four IELTS skill courses contain
six lessons each, for **seven courses and thirty-six lessons**. Each lesson has original explanations,
worked examples, two multiple-choice questions, a practical assignment, a review checklist,
and a sample response. Writing and storytelling
lessons build towards a final piece. Lessons can also be opened directly and revisited in any order.

**Check answers & save** stores a submitted draft and its answers in the existing Django database
session, separately from diagnostic tests. A lesson is complete after both answers are correct,
the response minimum is met, and the learner confirms the self-review. Speaking lessons also require
confirmation that the prompt was practised aloud. These completion checks do not grade the quality
or relevance of free writing. Already completed lessons remain complete
when revisited. Progress belongs to the browser session and expires with it; there is no account sync.

Draft text also autosaves on the current device using local storage when available. With JavaScript
or local storage disabled, submitting the form still saves work. Course content and exercises work
without an API key and require no additional migrations or dependencies. Edit `practice/courses.py`
to maintain general English content. `practice/ielts_skill_courses.py` assembles the four IELTS
courses, using the existing lesson bank in `practice/ielts_courses.py` and the additional technique
lessons in `practice/ielts_techniques.py`. Shared types
are in `practice/course_types.py`. Keep course and lesson slugs stable so saved progress still matches.

### IELTS preparation

The landing page and catalogue lead with **four dedicated courses on how to ace Speaking, Reading,
Writing, and Listening**. Each has two beginner lessons, two intermediate lessons, and two lessons
for a Band 8 target. A course overview teaches a reusable four-step method; each lesson explains
an exam technique, demonstrates it, identifies common mistakes, and then provides practice.

Reading and Writing focus on **IELTS Academic**. Speaking and Listening also apply to General
Training. Beginner writing drills are deliberately shorter than exam tasks; intermediate and
Band 8 reports require at least 150 words and essays at least 250. The Writing course links to
additional writing practice at all three levels.

Listening drills include original scripts, browser speech synthesis with a speed selector, and
transcripts for review. The directions lesson includes a labelled campus map. An English browser
voice is required for playback. Without it or without
JavaScript, learners can ask a partner to read the transcript or follow the official IELTS audio
links. Speaking prompts include a pauseable timer, with preparation time for the long turn. The
timer uses elapsed time so background-tab throttling does not extend a turn; an ordinary clock
works as a fallback. Audio is not recorded and speaking is self-reviewed.

These are focused practice courses, not full mock tests. Completion and XP do not assess or certify
an IELTS band. Format and assessment guidance is linked to official IELTS resources in each course.

Previous level-based course URLs redirect to the skill-course catalogue, and their skill lessons
redirect to the corresponding new lesson. Existing study-plan lessons remain accessible by their
old URLs. `practice/course_progress.py` carries saved answers and completion into the new layout,
while local draft storage keeps the original key. Lesson XP is deduplicated across old and new
URLs, and previously earned course bonuses and study-plan XP are retained. No migration is required.

### Daily challenge and gamification

The landing page features a **word of the day** with a definition, example, and a **question of the
day** CTA. A deterministic bank of 14 original challenges rotates at **00:00 UTC**, consistently for
all visitors. The form works without JavaScript and validates both the selected option and the date
on the server. A form left open across midnight is refreshed with the current challenge instead of
awarding points for an old one. Wrong answers show feedback and can be retried.

The landing page and course pages show XP levels, current and best streaks, a seven-day activity
strip, and four unlockable badges. Rewards are:

- **40 XP** per newly completed lesson.
- **100 XP** once all lessons in a course are complete.
- **15 XP** per correctly completed daily challenge, at most once per UTC date.
- A new activity level every **200 XP**. These levels describe practice activity, not English proficiency.

New lesson completions and daily successes count towards a streak. Multiple completions on one
day count as one active day; a streak stays available through the following day and resets after a
missed day. Repeating a completed lesson does not award XP or a new streak day. Course XP is derived
from existing saved completion records, so earlier work receives credit without fabricated dates.
Badges recognise a first completion, seven consecutive days, a complete course, and practice in all
four IELTS skills.

Rewards and daily responses use the existing database-backed browser session, separate from
diagnostic test state. They survive reloads and server restarts while the session is valid, but do
not sync across browsers or accounts. Curriculum and reward changes need no migrations or API keys.
Maintain daily content in `practice/daily_challenges.py` and reward rules in `practice/gamification.py`.

## Full IELTS examinations

Open **`/exams/`** for the examination centre. This is a separate, more comprehensive
experience from the practice modes and courses. Existing practice modes are unchanged.

| Examination | URL |
| --- | --- |
| Academic full mock (Listening, Reading, Writing, Speaking) | `/exams/ielts-academic-full/` |
| General Training full mock | `/exams/ielts-general-full/` |
| Single-skill Listening / Reading / Writing / Speaking | `/exams/ielts-listening-exam/`, `/exams/ielts-academic-reading-exam/`, `/exams/ielts-general-reading-exam/`, `/exams/ielts-academic-writing-exam/`, `/exams/ielts-general-writing-exam/`, `/exams/ielts-speaking-exam/` |
| Targeted diagnostic | `/exams/ielts-diagnostic/` |
| Custom examination | `/exams/custom-exam/` |

The simulator implements the four-skill IELTS structure with original,
IELTS-*style* material (not official papers): 40 Listening questions across
four parts, 40 Reading questions across three passages/sections, two Writing
tasks with 150/250-word minima, and a three-part Speaking examination. Every
attempt pins an immutable published content snapshot, so content edits can never
change an examination a learner has already started.

### Modes and timing

- **Practice** — flexible navigation, no hard section deadline, and answer review
  after each section.
- **Exam simulation** — realistic timing, no hints, and review only after the
  examination ends.
- **Strict simulation** — fixed section order, locked earlier sections, automatic
  submission when time expires.
- **Diagnostic** — a targeted sample across all four skills.

Timers are server-authoritative. The database stores each section start and UTC
deadline; refreshing the page cannot extend time. Answers after a deadline are
rejected, and expired sections are submitted automatically. Answers autosave to
the server (text is debounced), resume after a refresh or server restart, and a
disconnect queues writes for retry. Duplicate submissions are idempotent.

### Scoring and feedback

- Listening and Reading are graded deterministically in Python against hidden
  answer keys, including word limits and accepted answer variants.
- Raw scores are converted with versioned, configurable Academic/General Training
  tables. Conversions are explicitly labelled estimates.
- Writing is assessed for Task Achievement (Task 1) or Task Response (Task 2),
  Coherence & Cohesion, Lexical Resource, and Grammatical Range & Accuracy.
  Task 2 carries twice the weight. Academic Task 1 and General Training letters
  use different task rules.
- Speaking is assessed from the transcript for Fluency & Coherence, Lexical
  Resource, and Grammatical Range & Accuracy. **Pronunciation is reported as
  unassessed** because this deployment has no acoustic model; the speaking band
  is labelled a limited estimate.
- The overall band is averaged and rounded in Python using IELTS half-band rules.
  AI providers never calculate the overall score.
- If the AI provider is unavailable, responses are preserved. With
  `EXAM_REQUIRE_AI_FOR_WRITING=1` the writing assessment is marked pending and
  can be retried from the report; otherwise a clearly labelled measured estimate
  is shown. Objective scores are always calculated independently.

Reports include the overall and skill bands, raw scores, criterion breakdowns,
time per section, unanswered and incorrect answers, question-type and
section-level accuracy, strongest/weakest skills, answer-by-answer explanations
with lesson links, writing corrections and vocabulary upgrades, speaking
transcripts and playback, recurring weaknesses, and a personalised improvement
plan linked to the existing courses, sentence/paragraph/writing practice, daily
challenge, vocabulary and AI tutor. Reports can be printed or saved as PDF, and a
practice achievement summary is available at `/exams/attempts/<id>/certificate/`
(clearly not an official IELTS certificate).

Examination history is database-backed. Anonymous attempts belong to the browser
session; registering or signing in claims them for the account and syncs history
across devices. Reports are private to their owner.

### Listening audio and speaking capture

No audio files or local text-to-speech engine are bundled. Listening parts are
read by the browser's speech synthesis; it uses the English voice installed on
the device, with a small per-speaker pitch change, so accent variety depends on
the voices available. The transcript is **not** in the initial
payload or rendered in the page; it is delivered only when an authorised play
request is accepted, and the server enforces the audio policy (single play,
limited replay, or free replay in practice). Navigating questions does not
restart playback. After submission the transcript is available in review.

Speaking uses the microphone and `MediaRecorder`, with browser speech recognition
(auto-transcription) or a typed transcript as fallback. Recordings are stored
privately and streamed only to the attempt owner. A live AI examiner mode asks
scripted/contextual follow-up questions without giving hints; the recorded-question
mode remains available as a fallback.

### Content management

Content is relational (`ExamDefinition → ExamVersion → ExamSection → passages /
groups / questions`) and frozen into an immutable snapshot when published.

```bash
python manage.py migrate
python manage.py sync_exam_content          # seed or refresh bundled content
python manage.py import_exam_content file.json --draft
python manage.py generate_exam_content --kind reading --slug my-reading-set \
  --questions 13 --difficulty advanced --import-draft
python manage.py calibrate_exam_questions    # record empirical question accuracy
python manage.py expire_exam_attempts        # cron-safe expiry sweep
```

Schedule `expire_exam_attempts` (for example every minute) if the deployment
must finalise abandoned attempts without waiting for the learner to return.
Expiry is also enforced lazily on every API request and dashboard visit, so a
cron job is a convenience rather than a correctness requirement.

`sync_exam_content` is idempotent and creates a new version only when the authored
checksum changes. Generated content is validated and imported as a draft; it is
never published automatically. Staff can validate, preview, publish, retire and
inspect usage/duplicates at `/exams/manage/` (login required) or in Django admin
at `/admin/` (create a superuser first). Editing a published section or question
is blocked at the model layer. AI generation, like the rest of the writing and
speaking assessment, reuses the existing OpenRouter client.

### Examination tests

```bash
python manage.py test practice.examinations.tests
```

The examination suite covers band conversion, answer normalization and word
limits, content validation and immutability, custom/diagnostic generation,
strict navigation, server timers and expiry, autosave/resume, duplicate
submission prevention, cross-session authorization, answer-key leakage, writing
and speaking assessment (including mocked providers and pending retries),
analytics, recommendations, accounts and content-management access. It never
reaches the network.

## Practice modes

| Mode | URL | What it does |
| --- | --- | --- |
| Sentence | `/test/?mode=sentence` | 10 multiple-choice questions with the grammar topic hidden until you answer |
| Paragraph | `/test/?mode=paragraph` | Multi-blank cloze passages that test cohesion and paragraph flow |
| Writing | `/test/?mode=writing` | A writing task scored against the four IELTS band descriptors |

Every mode is available at five levels: `beginner`, `intermediate`, `advanced`, `ielts_8_9`, and `all`.

The question generator uses the OpenAI Python SDK pointed at OpenRouter.
If `OPENROUTER_API_KEY` is not set or the request fails, the app falls back to the local question bank so the UI still works.

## Writing mode

The learner is given a writing task and a minimum word count, writes a response, and receives an
estimated band for **Task Response**, **Coherence & Cohesion**, **Lexical Resource**, and
**Grammatical Range & Accuracy**, plus the overall band using the IELTS half-band rounding rule.

Beginner tasks are short personal writing exercises (80 words, 20 minutes), and intermediate tasks
are shorter essay practice (180 words, 30 minutes). Advanced and IELTS Band 8–9 tasks use the
[Task 2 length and timing](https://ielts.org/take-a-test/test-types/ielts-academic-test/ielts-academic-format-writing)
of at least 250 words in about 40 minutes. These are original practice prompts.

Prompts can be answered using general knowledge and experience. Vocabulary lists are optional
suggestions, and each outline illustrates one possible structure. The guidance emphasises clear
positions, developed reasons, and natural, precise language, following the
[IELTS writing assessment guidance](https://ielts.org/take-a-test/preparation-resources/writing-test-resources).

### How it keeps token use low

`practice/nlp.py` measures everything countable *before* any model is involved:

- **Lexical resource** — different words, root type-token ratio, share of vocabulary outside the
  most frequent core of English, academic word hits, over-repeated words, everyday words worth
  upgrading, informal register, contractions.
- **Sentence and paragraph structure** — paragraph count and balance, average sentence length and
  its variation, share of sentences carrying a subordinate clause, compound sentences, passive
  constructions.
- **Cohesion** — which of eight cohesive-device families appear, referencing and substitution
  (*this saving*, *such arrangements*, *the former*), whether the final paragraph signals a
  conclusion, repeated sentence openings.
- **Mechanics** — capitalisation, spacing, punctuation, over-long sentences.

Those numbers are compressed into a single digest line (about seventy tokens) that is sent with the
response. The model is told to trust it and never to recount, so it spends its tokens on judgement
alone. On top of that:

- the essay is truncated at `WRITING_MAX_ESSAY_WORDS` (default 450);
- the reply uses short JSON keys and is capped at `WRITING_MAX_OUTPUT_TOKENS` (default 700);
- the overall band and the under-length penalty are computed in Python, not paid for in tokens;
- responses under `WRITING_AI_MIN_WORDS` (default 40) are scored locally with no model call at all;
- writing prompts are never generated — they come from a fixed bank of 28 tasks.

With no API key, or when the request fails or times out, the local measurements produce the whole
report on their own, including band estimates, strengths, and specific improvements.

The local bands are an estimate, and the report labels them as such. They measure form, not meaning:
Task Response is capped below band 8 because relevance to the question cannot be judged from surface
features, and the cohesion score rewards explicit linking words, so writing that connects ideas purely
through referencing and lexical chains tends to be under-rated. Configure a model for the band that
takes content into account; the measured estimate stays visible beside it either way.

### Local analysis dependencies

NLTK provides sentence segmentation and the stopword list; spaCy adds dependency-based clause and
passive detection. Both are optional — `practice/nlp.py` probes them lazily and falls back to regex
analysis if a library or its data is missing, so the app never fails because a corpus was not
downloaded. Set `WRITING_DISABLE_SPACY=1` or `WRITING_DISABLE_NLTK=1` to force the fallback.

Words are deliberately **not** counted with NLTK. The count drives the minimum-length rule and the
Task Response cap, so it uses one fixed regular expression that produces the same number in every
deployment and matches the live counter in the browser.

To run writing mode at full fidelity outside Docker:

```bash
python -m nltk.downloader punkt punkt_tab stopwords
python -m spacy download en_core_web_sm
```

## Run locally

```bash
python3 -m pip install -r requirements.txt
export OPENROUTER_API_KEY="your_openrouter_api_key"
export OPENROUTER_MODEL="openai/gpt-4o-mini"
python manage.py migrate
python manage.py sync_exam_content   # optional: seed examinations now
python manage.py runserver 0.0.0.0:5170
```

Create a staff account with `python manage.py createsuperuser` to manage
examination content at `/admin/` or `/exams/manage/`.

Open `http://localhost:5170/`.

The landing page is at `/`, guided courses are at `/courses/`, and practice modes live at `/test/`.

## Tests

```bash
python manage.py test practice
```

The suite covers all three modes and never reaches the network: the writing tests either disable the
model with `WRITING_AI_ENABLED=0` or mock the evaluator.

## Run in Docker

```bash
docker build -t english-practice .
docker run --rm -p 5170:5170 \
  -e DJANGO_SECRET_KEY=change-me \
  -e DJANGO_ALLOWED_HOSTS='*' \
  -e OPENROUTER_API_KEY=your_openrouter_api_key \
  -e OPENROUTER_MODEL=openai/gpt-4o-mini \
  english-practice
```

Or use Docker Compose:

```bash
docker compose up --build
```

The app listens on port `5170` in both local and containerized runs.

The SQLite question bank is stored in `data/db.sqlite3` so Docker runs can persist generated questions across restarts when the `data/` volume is mounted. The writing prompt bank is seeded into the same database from `practice/writing_bank.py` on first use.

Corrections to writing prompt wording and supporting details are applied to existing seed entries
on use, matched by title and level. Custom entries and saved practice sessions keep their content.
Writing practice stays within the selected level; if fewer prompts are available than requested,
it returns the available unique prompts.

The active test session is stored in the same SQLite database through a Django model, so the current test can be restored after restarts as long as `data/db.sqlite3` remains in place.
