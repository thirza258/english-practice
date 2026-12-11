from __future__ import annotations

import hashlib
import json
from typing import Iterable, Sequence

from django.db import models

from .question_bank import BlankBlueprint, ParagraphBlueprint, QuestionBlueprint
from .writing_bank import WritingPromptBlueprint


class QuestionBankQuestion(models.Model):
    topic = models.CharField(max_length=255)
    question = models.TextField()
    correct_answer = models.TextField()
    distractors = models.JSONField(default=list)
    rule = models.TextField()
    explanation = models.TextField()
    sentence_explanation = models.TextField()
    secondary_topics = models.JSONField(default=list, blank=True)
    level = models.CharField(max_length=32, default="intermediate", db_index=True)
    source = models.CharField(max_length=32, default="seed")
    generation_metadata = models.JSONField(default=dict, blank=True)
    content_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @staticmethod
    def fingerprint(
        *,
        topic: str,
        question: str,
        correct_answer: str,
        distractors: Sequence[str],
        secondary_topics: Sequence[str] | None = None,
        level: str = "intermediate",
    ) -> str:
        payload = {
            "topic": topic.strip(),
            "question": question.strip(),
            "correct_answer": correct_answer.strip(),
            "distractors": [choice.strip() for choice in distractors],
            "secondary_topics": [topic.strip() for topic in (secondary_topics or [])],
            "level": level.strip().lower(),
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @classmethod
    def from_blueprint(
        cls,
        blueprint: QuestionBlueprint,
        *,
        source: str = "openrouter",
        generation_metadata: dict | None = None,
    ) -> "QuestionBankQuestion":
        content_hash = cls.fingerprint(
            topic=blueprint.topic,
            question=blueprint.question,
            correct_answer=blueprint.correct_answer,
            distractors=blueprint.distractors,
            secondary_topics=blueprint.secondary_topics,
            level=blueprint.level,
        )
        return cls(
            topic=blueprint.topic,
            question=blueprint.question,
            correct_answer=blueprint.correct_answer,
            distractors=list(blueprint.distractors),
            rule=blueprint.rule,
            explanation=blueprint.explanation,
            sentence_explanation=blueprint.sentence_explanation,
            secondary_topics=list(blueprint.secondary_topics),
            level=blueprint.level,
            source=source,
            generation_metadata=generation_metadata or {},
            content_hash=content_hash,
        )

    def to_blueprint(self) -> QuestionBlueprint:
        return QuestionBlueprint(
            topic=self.topic,
            question=self.question,
            correct_answer=self.correct_answer,
            distractors=tuple(str(choice) for choice in self.distractors),
            rule=self.rule,
            explanation=self.explanation,
            sentence_explanation=self.sentence_explanation,
            secondary_topics=tuple(str(topic) for topic in self.secondary_topics),
            level=self.level,
        )

    @classmethod
    def seed_from_static_bank(cls) -> int:
        from .question_bank import QUESTION_BANK

        created_count = 0
        for blueprint in QUESTION_BANK:
            entry = cls.from_blueprint(blueprint, source="seed")
            _, created = cls.objects.get_or_create(
                content_hash=entry.content_hash,
                defaults={
                    "topic": entry.topic,
                    "question": entry.question,
                    "correct_answer": entry.correct_answer,
                    "distractors": entry.distractors,
                    "rule": entry.rule,
                    "explanation": entry.explanation,
                    "sentence_explanation": entry.sentence_explanation,
                    "secondary_topics": entry.secondary_topics,
                    "level": entry.level,
                    "source": entry.source,
                    "generation_metadata": entry.generation_metadata,
                },
            )
            if created:
                created_count += 1
        return created_count

    @classmethod
    def save_blueprints(
        cls,
        blueprints: Iterable[QuestionBlueprint],
        *,
        source: str = "openrouter",
        generation_metadata: dict | None = None,
    ) -> list["QuestionBankQuestion"]:
        saved: list[QuestionBankQuestion] = []
        for blueprint in blueprints:
            entry = cls.from_blueprint(
                blueprint,
                source=source,
                generation_metadata=generation_metadata,
            )
            obj, _ = cls.objects.get_or_create(
                content_hash=entry.content_hash,
                defaults={
                    "topic": entry.topic,
                    "question": entry.question,
                    "correct_answer": entry.correct_answer,
                    "distractors": entry.distractors,
                    "rule": entry.rule,
                    "explanation": entry.explanation,
                    "sentence_explanation": entry.sentence_explanation,
                    "secondary_topics": entry.secondary_topics,
                    "level": entry.level,
                    "source": entry.source,
                    "generation_metadata": entry.generation_metadata,
                },
            )
            saved.append(obj)
        return saved

    @classmethod
    def random_sample(
        cls,
        count: int,
        *,
        level: str | None = None,
        exclude_hashes: Iterable[str] | None = None,
    ) -> list["QuestionBankQuestion"]:
        if count <= 0:
            return []

        queryset = cls.objects.all()
        if exclude_hashes:
            queryset = queryset.exclude(content_hash__in=list(exclude_hashes))

        if level and level.lower() != "all":
            level_queryset = queryset.filter(level=level.lower())
            results = list(level_queryset.order_by("?")[:count])
            if len(results) >= count:
                return results
            remaining = count - len(results)
            seen_ids = {item.id for item in results}
            extra = list(queryset.exclude(id__in=seen_ids).order_by("?")[:remaining])
            return [*results, *extra]

        return list(queryset.order_by("?")[:count])


class ParagraphBankQuestion(models.Model):
    title = models.CharField(max_length=255)
    text_with_blanks = models.TextField()
    blanks = models.JSONField(default=list)
    level = models.CharField(max_length=32, default="intermediate", db_index=True)
    full_text = models.TextField()
    paragraph_explanation = models.TextField()
    source = models.CharField(max_length=32, default="seed")
    generation_metadata = models.JSONField(default=dict, blank=True)
    content_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @staticmethod
    def fingerprint(
        *,
        text_with_blanks: str,
        blanks: Sequence[dict],
        level: str = "intermediate",
    ) -> str:
        payload = {
            "text_with_blanks": text_with_blanks.strip(),
            "blanks": [
                {
                    "blank_id": b.get("blank_id"),
                    "topic": str(b.get("topic", "")).strip(),
                    "correct_answer": str(b.get("correct_answer", "")).strip(),
                    "distractors": [str(d).strip() for d in b.get("distractors", [])],
                }
                for b in blanks
            ],
            "level": level.strip().lower(),
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @classmethod
    def from_blueprint(
        cls,
        blueprint: ParagraphBlueprint,
        *,
        source: str = "openrouter",
        generation_metadata: dict | None = None,
    ) -> "ParagraphBankQuestion":
        blanks_payload = [
            {
                "blank_id": blank.blank_id,
                "topic": blank.topic,
                "correct_answer": blank.correct_answer,
                "distractors": list(blank.distractors),
                "rule": blank.rule,
                "explanation": blank.explanation,
                "secondary_topics": list(blank.secondary_topics),
            }
            for blank in blueprint.blanks
        ]
        content_hash = cls.fingerprint(
            text_with_blanks=blueprint.text_with_blanks,
            blanks=blanks_payload,
            level=blueprint.level,
        )
        return cls(
            title=blueprint.title,
            text_with_blanks=blueprint.text_with_blanks,
            blanks=blanks_payload,
            level=blueprint.level,
            full_text=blueprint.full_text,
            paragraph_explanation=blueprint.paragraph_explanation,
            source=source,
            generation_metadata=generation_metadata or {},
            content_hash=content_hash,
        )

    def to_blueprint(self) -> ParagraphBlueprint:
        blanks = [
            BlankBlueprint(
                blank_id=b["blank_id"],
                topic=b["topic"],
                correct_answer=b["correct_answer"],
                distractors=tuple(str(d) for d in b["distractors"]),
                rule=b["rule"],
                explanation=b["explanation"],
                secondary_topics=tuple(str(t) for t in b.get("secondary_topics", ())),
            )
            for b in self.blanks
        ]
        return ParagraphBlueprint(
            title=self.title,
            text_with_blanks=self.text_with_blanks,
            blanks=tuple(blanks),
            level=self.level,
            full_text=self.full_text,
            paragraph_explanation=self.paragraph_explanation,
        )

    @classmethod
    def seed_from_static_bank(cls) -> int:
        from .question_bank import PARAGRAPH_BANK

        created_count = 0
        for blueprint in PARAGRAPH_BANK:
            entry = cls.from_blueprint(blueprint, source="seed")
            _, created = cls.objects.get_or_create(
                content_hash=entry.content_hash,
                defaults={
                    "title": entry.title,
                    "text_with_blanks": entry.text_with_blanks,
                    "blanks": entry.blanks,
                    "level": entry.level,
                    "full_text": entry.full_text,
                    "paragraph_explanation": entry.paragraph_explanation,
                    "source": entry.source,
                    "generation_metadata": entry.generation_metadata,
                },
            )
            if created:
                created_count += 1
        return created_count

    @classmethod
    def save_blueprints(
        cls,
        blueprints: Iterable[ParagraphBlueprint],
        *,
        source: str = "openrouter",
        generation_metadata: dict | None = None,
    ) -> list["ParagraphBankQuestion"]:
        saved: list[ParagraphBankQuestion] = []
        for blueprint in blueprints:
            entry = cls.from_blueprint(
                blueprint,
                source=source,
                generation_metadata=generation_metadata,
            )
            obj, _ = cls.objects.get_or_create(
                content_hash=entry.content_hash,
                defaults={
                    "title": entry.title,
                    "text_with_blanks": entry.text_with_blanks,
                    "blanks": entry.blanks,
                    "level": entry.level,
                    "full_text": entry.full_text,
                    "paragraph_explanation": entry.paragraph_explanation,
                    "source": entry.source,
                    "generation_metadata": entry.generation_metadata,
                },
            )
            saved.append(obj)
        return saved

    @classmethod
    def random_sample(
        cls,
        count: int,
        *,
        level: str | None = None,
        exclude_hashes: Iterable[str] | None = None,
    ) -> list["ParagraphBankQuestion"]:
        if count <= 0:
            return []

        queryset = cls.objects.all()
        if exclude_hashes:
            queryset = queryset.exclude(content_hash__in=list(exclude_hashes))

        if level and level.lower() != "all":
            level_queryset = queryset.filter(level=level.lower())
            results = list(level_queryset.order_by("?")[:count])
            if len(results) >= count:
                return results
            remaining = count - len(results)
            seen_ids = {item.id for item in results}
            extra = list(queryset.exclude(id__in=seen_ids).order_by("?")[:remaining])
            return [*results, *extra]

        return list(queryset.order_by("?")[:count])


class WritingPromptBankQuestion(models.Model):
    """A writing task the learner responds to in writing mode.

    ``useful_vocabulary`` and ``model_outline`` are withheld from the public
    payload until the report is produced.
    """

    title = models.CharField(max_length=255)
    task_type = models.CharField(max_length=64, default="opinion")
    prompt = models.TextField()
    level = models.CharField(max_length=32, default="intermediate", db_index=True)
    min_words = models.PositiveIntegerField(default=250)
    suggested_minutes = models.PositiveIntegerField(default=40)
    guidance = models.JSONField(default=list, blank=True)
    useful_vocabulary = models.JSONField(default=list, blank=True)
    model_outline = models.TextField(blank=True)
    source = models.CharField(max_length=32, default="seed")
    generation_metadata = models.JSONField(default=dict, blank=True)
    content_hash = models.CharField(max_length=64, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    @staticmethod
    def fingerprint(*, title: str, prompt: str, level: str = "intermediate") -> str:
        payload = {
            "title": title.strip(),
            "prompt": prompt.strip(),
            "level": level.strip().lower(),
        }
        serialized = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @classmethod
    def from_blueprint(
        cls,
        blueprint: WritingPromptBlueprint,
        *,
        source: str = "seed",
        generation_metadata: dict | None = None,
    ) -> "WritingPromptBankQuestion":
        return cls(
            title=blueprint.title,
            task_type=blueprint.task_type,
            prompt=blueprint.prompt,
            level=blueprint.level,
            min_words=blueprint.min_words,
            suggested_minutes=blueprint.suggested_minutes,
            guidance=list(blueprint.guidance),
            useful_vocabulary=list(blueprint.useful_vocabulary),
            model_outline=blueprint.model_outline,
            source=source,
            generation_metadata=generation_metadata or {},
            content_hash=cls.fingerprint(
                title=blueprint.title,
                prompt=blueprint.prompt,
                level=blueprint.level,
            ),
        )

    def to_blueprint(self) -> WritingPromptBlueprint:
        return WritingPromptBlueprint(
            title=self.title,
            task_type=self.task_type,
            prompt=self.prompt,
            level=self.level,
            min_words=self.min_words,
            suggested_minutes=self.suggested_minutes,
            guidance=tuple(str(item) for item in self.guidance),
            useful_vocabulary=tuple(str(item) for item in self.useful_vocabulary),
            model_outline=self.model_outline,
        )

    @classmethod
    def seed_from_static_bank(cls) -> int:
        """Refresh seeded tasks, matching wording revisions by their stable title and level."""

        from .writing_bank import WRITING_PROMPT_BANK

        created_count = 0
        for blueprint in WRITING_PROMPT_BANK:
            entry = cls.from_blueprint(blueprint, source="seed")
            task_details = {
                "content_hash": entry.content_hash,
                "title": entry.title,
                "task_type": entry.task_type,
                "prompt": entry.prompt,
                "level": entry.level,
                "min_words": entry.min_words,
                "suggested_minutes": entry.suggested_minutes,
                "guidance": entry.guidance,
                "useful_vocabulary": entry.useful_vocabulary,
                "model_outline": entry.model_outline,
            }
            stored = cls.objects.filter(content_hash=entry.content_hash).first()
            if stored is None:
                # A wording change gets a new hash, but still belongs to the same seeded task.
                stored = cls.objects.filter(
                    source="seed", title=entry.title, level=entry.level
                ).first()
            created = False
            if stored is None:
                stored, created = cls.objects.get_or_create(
                    content_hash=entry.content_hash,
                    defaults={
                        **task_details,
                        "source": entry.source,
                        "generation_metadata": entry.generation_metadata,
                    },
                )
            if created:
                created_count += 1
            elif stored.source == "seed":
                changed_details = {
                    field: value
                    for field, value in task_details.items()
                    if getattr(stored, field) != value
                }
                if changed_details:
                    cls.objects.filter(pk=stored.pk, source="seed").update(**changed_details)
        return created_count

    @classmethod
    def random_sample(
        cls,
        count: int,
        *,
        level: str | None = None,
        exclude_hashes: Iterable[str] | None = None,
    ) -> list["WritingPromptBankQuestion"]:
        """Return distinct prompts from the requested level, up to the available count."""

        if count <= 0:
            return []

        queryset = cls.objects.all()
        if exclude_hashes:
            queryset = queryset.exclude(content_hash__in=list(exclude_hashes))

        if level and level.lower() != "all":
            queryset = queryset.filter(level=level.lower())

        return list(queryset.order_by("?")[:count])


class TestSession(models.Model):
    session_id = models.CharField(max_length=32, unique=True, db_index=True)
    test_type = models.CharField(max_length=32, default="sentence", db_index=True)
    level = models.CharField(max_length=32, default="all", db_index=True)
    total_questions = models.PositiveIntegerField(default=10)
    current_index = models.PositiveIntegerField(default=0)
    score = models.PositiveIntegerField(default=0)
    completed = models.BooleanField(default=False)
    questions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-id"]

    @classmethod
    def create_from_state(cls, state: dict) -> "TestSession":
        obj, _ = cls.objects.update_or_create(
            session_id=state["id"],
            defaults={
                "test_type": state.get("test_type") or state.get("mode") or "sentence",
                "level": state.get("level", "all"),
                "total_questions": state["total_questions"],
                "current_index": state["current_index"],
                "score": state["score"],
                "completed": state["completed"],
                "questions": state["questions"],
            },
        )
        return obj

    def to_state(self) -> dict:
        return {
            "id": self.session_id,
            "test_type": self.test_type,
            "mode": self.test_type,
            "level": self.level,
            "total_questions": self.total_questions,
            "current_index": self.current_index,
            "score": self.score,
            "completed": self.completed,
            "questions": self.questions,
        }

    @classmethod
    def load_by_id(cls, session_id: str) -> "TestSession" | None:
        return cls.objects.filter(session_id=session_id).first()


class LearnerProfile(models.Model):
    """Persistent Learner Proficiency Model tracking CEFR, IELTS bands, and Bayesian skill masteries."""

    session_key = models.CharField(max_length=64, unique=True, db_index=True)
    user_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    cefr_level = models.CharField(max_length=8, default="B2", db_index=True)
    cefr_score = models.FloatField(default=4.0)
    ielts_overall = models.FloatField(default=6.5)
    ielts_listening = models.FloatField(default=6.5)
    ielts_reading = models.FloatField(default=6.5)
    ielts_writing = models.FloatField(default=6.5)
    ielts_speaking = models.FloatField(default=6.5)
    target_band = models.FloatField(default=7.5)
    target_date = models.DateField(null=True, blank=True)
    confidence = models.CharField(max_length=16, default="Medium")

    grammar_mastery = models.JSONField(default=dict, blank=True)
    lexical_profile = models.JSONField(default=dict, blank=True)
    writing_profile = models.JSONField(default=dict, blank=True)
    speaking_profile = models.JSONField(default=dict, blank=True)
    weakness_history = models.JSONField(default=list, blank=True)
    srs_state = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    @classmethod
    def get_or_create_for_session(cls, session_key: str) -> "LearnerProfile":
        from .learner_model import DEFAULT_SKILLS

        obj, created = cls.objects.get_or_create(session_key=session_key)
        if created or not obj.grammar_mastery:
            initial_mastery = {skill: 0.50 for skill in DEFAULT_SKILLS}
            obj.grammar_mastery = initial_mastery
            obj.save(update_fields=["grammar_mastery", "updated_at"])
        return obj

    def record_evidence(
        self,
        *,
        skill: str,
        is_correct: bool,
        subcategory: str = "",
        severity: str = "minor",
        selected_answer: str = "",
        correct_answer: str = "",
        context_summary: str = "",
    ) -> dict[str, Any]:
        """Record an answer observation and perform Bayesian mastery update."""
        from .learner_model import (
            canonical_skill,
            mastery_to_cefr_and_ielts,
            update_mastery_probability,
        )
        from .srs import compute_next_srs_state

        c_skill = canonical_skill(skill)
        current_p = self.grammar_mastery.get(c_skill, 0.50)
        new_p = update_mastery_probability(current_p, is_correct)

        mastery_dict = dict(self.grammar_mastery)
        mastery_dict[c_skill] = new_p
        self.grammar_mastery = mastery_dict

        # Update weakness history if incorrect
        if not is_correct:
            history = list(self.weakness_history)
            history.append(
                {
                    "skill": c_skill,
                    "subcategory": subcategory,
                    "severity": severity,
                    "timestamp": self.updated_at.isoformat() if self.updated_at else "",
                }
            )
            self.weakness_history = history[-50:]

        # Update SRS state for this skill
        srs_dict = dict(self.srs_state)
        current_srs = srs_dict.get(c_skill)
        rating = "good" if is_correct else "again"
        srs_dict[c_skill] = compute_next_srs_state(current_srs, rating)
        self.srs_state = srs_dict

        # Recalculate CEFR & IELTS estimates
        metrics = mastery_to_cefr_and_ielts(
            self.grammar_mastery,
            self.writing_profile,
            self.speaking_profile,
        )
        self.cefr_level = metrics["cefr_level"]
        self.cefr_score = metrics["cefr_score"]
        self.ielts_overall = metrics["ielts_overall"]
        self.ielts_listening = metrics["ielts_listening"]
        self.ielts_reading = metrics["ielts_reading"]
        self.ielts_writing = metrics["ielts_writing"]
        self.ielts_speaking = metrics["ielts_speaking"]

        self.save()

        # Save to evidence log
        LearnerEvidenceLog.objects.create(
            profile=self,
            skill=c_skill,
            category="grammar",
            subcategory=subcategory,
            is_correct=is_correct,
            selected_answer=selected_answer,
            correct_answer=correct_answer,
            context_summary=context_summary,
            severity=severity,
        )

        return {
            "skill": c_skill,
            "mastery": new_p,
            "is_correct": is_correct,
            "cefr_level": self.cefr_level,
            "ielts_overall": self.ielts_overall,
        }

    def get_due_srs_skills(self) -> list[str]:
        """Return list of skills currently due for review."""
        from .srs import is_due

        due = []
        for skill, srs_data in self.srs_state.items():
            if is_due(srs_data):
                due.append(skill)
        return due

    def report(self) -> dict[str, Any]:
        """Return full diagnostic report."""
        from .learner_model import build_learner_report

        return build_learner_report(
            self.grammar_mastery,
            self.weakness_history,
            self.writing_profile,
            self.speaking_profile,
        )


class LearnerEvidenceLog(models.Model):
    """Detailed observation log of learner practice interactions."""

    profile = models.ForeignKey(LearnerProfile, on_delete=models.CASCADE, related_name="evidence_logs")
    skill = models.CharField(max_length=128, db_index=True)
    category = models.CharField(max_length=64, default="grammar")
    subcategory = models.CharField(max_length=128, blank=True, default="")
    is_correct = models.BooleanField(default=True)
    selected_answer = models.TextField(blank=True, default="")
    correct_answer = models.TextField(blank=True, default="")
    context_summary = models.TextField(blank=True, default="")
    severity = models.CharField(max_length=16, default="minor")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class QuestionTelemetry(models.Model):
    """Quality and psychometric metrics for questions in the question bank."""

    question_id = models.CharField(max_length=64, unique=True, db_index=True)
    attempts = models.PositiveIntegerField(default=0)
    correct_count = models.PositiveIntegerField(default=0)
    accuracy = models.FloatField(default=0.0)
    empirical_difficulty = models.FloatField(default=0.5)
    discrimination_index = models.FloatField(default=0.0)

    class Meta:
        ordering = ["-attempts"]

    @classmethod
    def record_attempt(cls, question_id: str, is_correct: bool) -> "QuestionTelemetry":
        obj, _ = cls.objects.get_or_create(question_id=question_id)
        obj.attempts += 1
        if is_correct:
            obj.correct_count += 1
        obj.accuracy = round(obj.correct_count / max(1, obj.attempts), 3)
        obj.empirical_difficulty = round(1.0 - obj.accuracy, 3)
        obj.save(update_fields=["attempts", "correct_count", "accuracy", "empirical_difficulty"])
        return obj


class AIObservabilityLog(models.Model):
    """Observability and cost tracing for AI pipeline calls."""

    request_id = models.CharField(max_length=64, unique=True, db_index=True)
    task = models.CharField(max_length=64)
    model = models.CharField(max_length=128)
    prompt_version = models.CharField(max_length=32, default="v1")
    rubric_version = models.CharField(max_length=32, default="v1")
    latency_ms = models.PositiveIntegerField(default=0)
    input_tokens = models.PositiveIntegerField(default=0)
    output_tokens = models.PositiveIntegerField(default=0)
    cost_estimate_usd = models.FloatField(default=0.0)
    fallback_used = models.BooleanField(default=False)
    status = models.CharField(max_length=32, default="success")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class VocabularyCardProgress(models.Model):
    """User progress and spaced-repetition state for individual contextual vocabulary words."""

    profile = models.ForeignKey(LearnerProfile, on_delete=models.CASCADE, related_name="vocab_progress")
    word = models.CharField(max_length=128, db_index=True)
    state = models.CharField(max_length=32, default="learning")
    srs_interval_days = models.PositiveIntegerField(default=1)
    srs_due_date = models.DateField(null=True, blank=True)
    review_count = models.PositiveIntegerField(default=0)
    success_count = models.PositiveIntegerField(default=0)
    last_example = models.TextField(blank=True, default="")
    last_feedback = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("profile", "word")
        ordering = ["srs_due_date", "word"]


class SpeakingSubmission(models.Model):
    """Recorded speaking attempt with fluency, vocabulary, and grammar evaluation."""

    profile = models.ForeignKey(LearnerProfile, on_delete=models.CASCADE, related_name="speaking_submissions", null=True, blank=True)
    prompt_title = models.CharField(max_length=255)
    part = models.PositiveSmallIntegerField(default=2)
    transcript = models.TextField()
    duration_seconds = models.FloatField(default=0.0)
    fluency_score = models.FloatField(default=6.0)
    lexical_score = models.FloatField(default=6.0)
    grammar_score = models.FloatField(default=6.0)
    pronunciation_score = models.FloatField(default=6.0)
    overall_band = models.FloatField(default=6.0)
    metrics = models.JSONField(default=dict)
    feedback = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


# The examination domain lives in ``practice.examinations.models``. Importing it
# here registers its models with Django under the existing ``practice`` app, so
# no second app, database, or migration history is introduced.
from .examinations.models import (  # noqa: E402,F401
    ExamAssessment,
    ExamAttempt,
    ExamAudioEvent,
    ExamDefinition,
    ExamMistake,
    ExamPassage,
    ExamQuestion,
    ExamQuestionGroup,
    ExamReport,
    ExamResponse,
    ExamResult,
    ExamSection,
    ExamSectionAttempt,
    ExamSpeakingRecording,
    ExamVersion,
    ExamWritingSubmission,
)

