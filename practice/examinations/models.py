"""Database models for the full IELTS examination simulator.

Content is authored relationally (definition -> version -> section -> group ->
question) and frozen into ``ExamVersion.content_snapshot`` when a version is
published.  Attempts always read the immutable snapshot, so editing or
generating content can never change an examination a learner has already
started.
"""

from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


SKILLS = ("listening", "reading", "writing", "speaking")
SKILL_CHOICES = tuple((skill, skill.title()) for skill in SKILLS)


class ExamDefinition(models.Model):
    """A published examination configuration shown in the examination centre."""

    EXAM_TYPES = (
        ("academic", "IELTS Academic"),
        ("general_training", "IELTS General Training"),
        ("single_skill", "Single-skill examination"),
        ("custom", "Custom examination"),
    )
    MODES = (
        ("practice", "Practice"),
        ("exam_simulation", "Exam simulation"),
        ("strict_simulation", "Strict simulation"),
        ("diagnostic", "Diagnostic"),
    )
    DIFFICULTIES = (
        ("beginner", "Beginner"),
        ("intermediate", "Intermediate"),
        ("advanced", "Advanced"),
    )
    AUDIO_POLICIES = (
        ("single_play", "Play each part once"),
        ("limited_replay", "Up to two plays per part"),
        ("free_replay", "Unlimited replay"),
    )
    SPEAKING_MODES = (
        ("recorded", "Recorded examination"),
        ("live", "Live AI examiner"),
    )
    EXAMINER_STYLES = (
        ("standard", "Standard examiner"),
        ("encouraging", "Encouraging examiner"),
        ("brisk", "Brisk examiner"),
    )

    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    exam_type = models.CharField(max_length=24, choices=EXAM_TYPES, default="academic")
    skill = models.CharField(max_length=16, blank=True, default="", choices=SKILL_CHOICES)
    mode = models.CharField(max_length=24, choices=MODES, default="exam_simulation")
    difficulty = models.CharField(max_length=16, choices=DIFFICULTIES, default="intermediate")
    skills = models.JSONField(default=list, blank=True)
    section_config = models.JSONField(default=list, blank=True)
    strict_navigation = models.BooleanField(default=True)
    timing_enforced = models.BooleanField(default=True)
    audio_policy = models.CharField(
        max_length=24, choices=AUDIO_POLICIES, default="limited_replay"
    )
    speaking_mode = models.CharField(
        max_length=16, choices=SPEAKING_MODES, default="recorded"
    )
    examiner_style = models.CharField(
        max_length=16, choices=EXAMINER_STYLES, default="standard"
    )
    allow_review_before_submit = models.BooleanField(default=True)
    instant_feedback = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True, db_index=True)
    is_recommended = models.BooleanField(default=False)
    ordering = models.PositiveIntegerField(default=0)
    latest_published_version = models.ForeignKey(
        "practice.ExamVersion",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "practice"
        ordering = ["ordering", "title"]

    def __str__(self) -> str:
        return self.title

    @property
    def is_full_exam(self) -> bool:
        return len(self.skills or []) >= 4 or self.exam_type in {
            "academic",
            "general_training",
        }

    def duration_minutes(self) -> int:
        return sum(
            int(item.get("duration_minutes", 0) or 0)
            for item in (self.section_config or [])
        )


class ExamVersion(models.Model):
    """Immutable published snapshot of an examination's content."""

    STATUSES = (
        ("draft", "Draft"),
        ("validated", "Validated"),
        ("published", "Published"),
        ("retired", "Retired"),
    )

    definition = models.ForeignKey(
        ExamDefinition, on_delete=models.CASCADE, related_name="versions"
    )
    version_number = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=16, choices=STATUSES, default="draft")
    content_snapshot = models.JSONField(default=dict, blank=True)
    checksum = models.CharField(max_length=64, blank=True, default="")
    validation_report = models.JSONField(default=dict, blank=True)
    notes = models.TextField(blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "practice"
        ordering = ["definition", "-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["definition", "version_number"],
                name="unique_exam_version_per_definition",
            )
        ]

    def __str__(self) -> str:
        return f"{self.definition.title} v{self.version_number} ({self.status})"

    @property
    def is_immutable(self) -> bool:
        return self.status in {"published", "retired"}

    def save(self, *args, **kwargs):
        if self.pk and self.is_immutable:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous and previous.status in {"published", "retired"}:
                frozen_fields = {
                    "definition_id",
                    "version_number",
                    "content_snapshot",
                    "checksum",
                }
                changed = {
                    field
                    for field in frozen_fields
                    if getattr(previous, field) != getattr(self, field)
                }
                if changed:
                    raise ValidationError(
                        "Published examination versions are immutable. "
                        "Create a new version to change content."
                    )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.is_immutable:
            raise ValidationError(
                "Published examination versions cannot be deleted. Retire the version instead."
            )
        return super().delete(*args, **kwargs)


class ExamSection(models.Model):
    """A skill section inside an examination version."""

    version = models.ForeignKey(
        ExamVersion, on_delete=models.CASCADE, related_name="sections"
    )
    key = models.SlugField(max_length=40)
    skill = models.CharField(max_length=16, choices=SKILL_CHOICES)
    order = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=160)
    duration_minutes = models.PositiveIntegerField(default=30)
    instructions = models.TextField(blank=True)
    content = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["version", "key"], name="unique_exam_section_key"
            )
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.skill})"

    def save(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Sections of a published examination version are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.version_id:
            status = (
                ExamVersion.objects.filter(pk=self.version_id)
                .values_list("status", flat=True)
                .first()
            )
            if status in {"published", "retired"}:
                raise ValidationError(
                    "Sections of a published examination version are immutable."
                )
        return super().delete(*args, **kwargs)


class ExamPassage(models.Model):
    """A reading passage, or shared text context for a group of questions."""

    section = models.ForeignKey(
        ExamSection, on_delete=models.CASCADE, related_name="passages"
    )
    order = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=255, blank=True, default="")
    body = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["section", "order"], name="unique_exam_passage_order"
            )
        ]

    def __str__(self) -> str:
        return self.title or f"Passage {self.order}"

    def save(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Passages of a published examination version are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Passages of a published examination version are immutable."
            )
        return super().delete(*args, **kwargs)


class ExamQuestionGroup(models.Model):
    """A block of questions sharing instructions, options, or a passage."""

    section = models.ForeignKey(
        ExamSection, on_delete=models.CASCADE, related_name="groups"
    )
    passage = models.ForeignKey(
        ExamPassage,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="groups",
    )
    order = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=255, blank=True, default="")
    instructions = models.TextField(blank=True, default="")
    question_type = models.CharField(max_length=48, blank=True, default="")
    content = models.JSONField(default=dict, blank=True)
    difficulty = models.CharField(max_length=16, default="intermediate")
    skill_tag = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        app_label = "practice"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["section", "order"], name="unique_exam_group_order"
            )
        ]

    def __str__(self) -> str:
        return self.title or f"Group {self.order}"

    def save(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Question groups of a published examination version are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Question groups of a published examination version are immutable."
            )
        return super().delete(*args, **kwargs)


class ExamQuestion(models.Model):
    """A single question with a hidden answer specification."""

    group = models.ForeignKey(
        ExamQuestionGroup, on_delete=models.CASCADE, related_name="questions"
    )
    question_number = models.PositiveIntegerField()
    question_type = models.CharField(max_length=48)
    prompt = models.TextField()
    options = models.JSONField(default=list, blank=True)
    answer_spec = models.JSONField(default=dict)
    explanation = models.TextField(blank=True, default="")
    skill_tag = models.CharField(max_length=64, blank=True, default="")
    difficulty = models.CharField(max_length=16, default="intermediate")
    word_limit = models.PositiveSmallIntegerField(null=True, blank=True)
    points = models.PositiveSmallIntegerField(default=1)
    estimated_seconds = models.PositiveIntegerField(default=45)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["question_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["group", "question_number"],
                name="unique_exam_question_number",
            )
        ]

    def __str__(self) -> str:
        return f"Q{self.question_number}: {self.prompt[:60]}"

    def save(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.group.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Questions of a published examination version are immutable."
            )
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        status = (
            ExamVersion.objects.filter(pk=self.group.section.version_id)
            .values_list("status", flat=True)
            .first()
        )
        if status in {"published", "retired"}:
            raise ValidationError(
                "Questions of a published examination version are immutable."
            )
        return super().delete(*args, **kwargs)


class ExamAttempt(models.Model):
    """A learner's examination session."""

    STATUSES = (
        ("in_progress", "In progress"),
        ("completed", "Completed"),
        ("abandoned", "Abandoned"),
        ("expired", "Expired"),
    )
    SCORING_STATUSES = (
        ("pending", "Pending"),
        ("partial", "Partial - assessments pending"),
        ("complete", "Complete"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    definition = models.ForeignKey(
        ExamDefinition, on_delete=models.PROTECT, related_name="attempts"
    )
    version = models.ForeignKey(
        ExamVersion, on_delete=models.PROTECT, related_name="attempts"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="exam_attempts",
    )
    session_key = models.CharField(max_length=64, blank=True, default="", db_index=True)
    attempt_number = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=16, choices=STATUSES, default="in_progress", db_index=True
    )
    mode = models.CharField(max_length=24, default="exam_simulation")
    difficulty = models.CharField(max_length=16, default="intermediate")
    started_at = models.DateTimeField(default=timezone.now, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    deadline_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    current_section_key = models.CharField(max_length=40, blank=True, default="")
    overall_band = models.FloatField(null=True, blank=True)
    bands = models.JSONField(default=dict, blank=True)
    scoring_status = models.CharField(
        max_length=16, choices=SCORING_STATUSES, default="pending"
    )
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["-started_at", "-id"]
        indexes = [
            models.Index(fields=["session_key", "definition"]),
            models.Index(fields=["user", "definition"]),
        ]

    def __str__(self) -> str:
        return f"{self.definition.title} attempt {self.attempt_number}"

    @property
    def is_complete(self) -> bool:
        return self.status == "completed"

    @property
    def is_expired(self) -> bool:
        return self.status == "expired"

    def section_attempts_in_order(self):
        return self.section_attempts.select_related("section").order_by(
            "section__order", "id"
        )


class ExamSectionAttempt(models.Model):
    """Per-section state for an examination attempt."""

    STATUSES = (
        ("locked", "Locked"),
        ("available", "Available"),
        ("in_progress", "In progress"),
        ("submitted", "Submitted"),
        ("expired", "Expired"),
    )

    attempt = models.ForeignKey(
        ExamAttempt, on_delete=models.CASCADE, related_name="section_attempts"
    )
    section = models.ForeignKey(
        ExamSection, on_delete=models.PROTECT, related_name="attempts"
    )
    section_key = models.CharField(max_length=40)
    skill = models.CharField(max_length=16)
    order = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=16, choices=STATUSES, default="locked")
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    deadline_at = models.DateTimeField(null=True, blank=True)
    raw_score = models.PositiveIntegerField(null=True, blank=True)
    total_questions = models.PositiveIntegerField(default=0)
    band = models.FloatField(null=True, blank=True)
    time_spent_seconds = models.PositiveIntegerField(default=0)
    current_question_id = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["attempt", "section"], name="unique_section_attempt"
            )
        ]

    def __str__(self) -> str:
        return f"{self.attempt_id} / {self.section_key} ({self.status})"

    @property
    def is_open(self) -> bool:
        return self.status in {"available", "in_progress"}

    @property
    def is_submitted(self) -> bool:
        return self.status in {"submitted", "expired"} or self.attempt.is_complete


class ExamResponse(models.Model):
    """A saved learner answer. Answers are immutable once the section closes."""

    section_attempt = models.ForeignKey(
        ExamSectionAttempt, on_delete=models.CASCADE, related_name="responses"
    )
    question = models.ForeignKey(
        ExamQuestion, on_delete=models.PROTECT, related_name="responses"
    )
    value = models.JSONField(default=dict, blank=True)
    is_correct = models.BooleanField(null=True, blank=True)
    answered_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    marked_for_review = models.BooleanField(default=False)
    time_spent_seconds = models.PositiveIntegerField(default=0)

    class Meta:
        app_label = "practice"
        ordering = ["question__question_number", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["section_attempt", "question"],
                name="unique_exam_response",
            )
        ]

    def __str__(self) -> str:
        return f"Response to Q{self.question.question_number}"


class ExamAssessment(models.Model):
    """AI or deterministic assessment for one writing/speaking task."""

    STATUSES = (
        ("pending", "Pending"),
        ("completed", "Completed"),
        ("failed", "Failed"),
        ("local_estimate", "Local estimate"),
        ("skipped", "Skipped"),
    )

    attempt = models.ForeignKey(
        ExamAttempt, on_delete=models.CASCADE, related_name="assessments"
    )
    section_attempt = models.ForeignKey(
        ExamSectionAttempt,
        on_delete=models.CASCADE,
        related_name="assessments",
    )
    skill = models.CharField(max_length=16)
    task_id = models.CharField(max_length=64)
    kind = models.CharField(max_length=40, blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUSES, default="pending")
    criteria = models.JSONField(default=list, blank=True)
    feedback = models.JSONField(default=dict, blank=True)
    provisional_bands = models.JSONField(default=dict, blank=True)
    band = models.FloatField(null=True, blank=True)
    provider = models.CharField(max_length=32, blank=True, default="")
    model = models.CharField(max_length=128, blank=True, default="")
    assessment_version = models.CharField(max_length=16, default="1")
    rubric_version = models.CharField(max_length=32, default="ielts-writing-2024.1")
    error = models.TextField(blank=True, default="")
    retry_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        app_label = "practice"
        ordering = ["section_attempt__order", "task_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["section_attempt", "task_id"],
                name="unique_exam_assessment_task",
            )
        ]

    def __str__(self) -> str:
        return f"{self.skill} {self.task_id} ({self.status})"


class ExamResult(models.Model):
    """Programmatically calculated examination result."""

    attempt = models.OneToOneField(
        ExamAttempt, on_delete=models.CASCADE, related_name="result"
    )
    overall_band = models.FloatField(null=True, blank=True)
    bands = models.JSONField(default=dict, blank=True)
    raw_scores = models.JSONField(default=dict, blank=True)
    answered_count = models.PositiveIntegerField(default=0)
    unanswered_count = models.PositiveIntegerField(default=0)
    incorrect_count = models.PositiveIntegerField(default=0)
    total_questions = models.PositiveIntegerField(default=0)
    time_spent = models.JSONField(default=dict, blank=True)
    question_type_performance = models.JSONField(default=list, blank=True)
    skill_performance = models.JSONField(default=dict, blank=True)
    strongest = models.JSONField(default=list, blank=True)
    weakest = models.JSONField(default=list, blank=True)
    confidence = models.JSONField(default=dict, blank=True)
    scoring_status = models.CharField(max_length=16, default="pending")
    conversion_versions = models.JSONField(default=dict, blank=True)
    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "practice"
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"Result for {self.attempt_id}"


class ExamReport(models.Model):
    """A persisted detailed report and improvement plan."""

    attempt = models.OneToOneField(
        ExamAttempt, on_delete=models.CASCADE, related_name="report"
    )
    payload = models.JSONField(default=dict, blank=True)
    recommendations = models.JSONField(default=dict, blank=True)
    version = models.CharField(max_length=16, default="1")
    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        app_label = "practice"
        ordering = ["-generated_at"]

    def __str__(self) -> str:
        return f"Report for {self.attempt_id}"


class ExamMistake(models.Model):
    """Recurring mistake collected for the personal mistake knowledge base."""

    attempt = models.ForeignKey(
        ExamAttempt, on_delete=models.CASCADE, related_name="mistakes"
    )
    skill = models.CharField(max_length=16)
    question_type = models.CharField(max_length=48, blank=True, default="")
    skill_tag = models.CharField(max_length=64, blank=True, default="")
    prompt = models.TextField()
    selected = models.TextField(blank=True, default="")
    correct = models.TextField(blank=True, default="")
    explanation = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "practice"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.skill}: {self.skill_tag or self.question_type}"


class ExamAudioEvent(models.Model):
    """Playback audit used to enforce examination audio policy."""

    EVENTS = (
        ("play", "Play"),
        ("pause", "Pause"),
        ("seek", "Seek"),
        ("ended", "Ended"),
    )

    section_attempt = models.ForeignKey(
        ExamSectionAttempt, on_delete=models.CASCADE, related_name="audio_events"
    )
    part_key = models.CharField(max_length=64, default="")
    event = models.CharField(max_length=16, choices=EVENTS)
    position_seconds = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "practice"
        ordering = ["created_at"]


class ExamSpeakingRecording(models.Model):
    """A learner recording stored privately and streamed only to its owner."""

    attempt = models.ForeignKey(
        ExamAttempt, on_delete=models.CASCADE, related_name="recordings"
    )
    section_attempt = models.ForeignKey(
        ExamSectionAttempt, on_delete=models.CASCADE, related_name="recordings"
    )
    question_id = models.CharField(max_length=64, blank=True, default="")
    part = models.PositiveSmallIntegerField(default=1)
    audio = models.FileField(upload_to="exam_speaking/%Y/%m/", blank=True)
    transcript = models.TextField(blank=True, default="")
    duration_seconds = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "practice"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Recording {self.pk} for {self.attempt_id}"


class ExamWritingSubmission(models.Model):
    """A learner's writing response for one task, kept with the attempt."""

    section_attempt = models.ForeignKey(
        ExamSectionAttempt, on_delete=models.CASCADE, related_name="writing_submissions"
    )
    task_id = models.CharField(max_length=64)
    text = models.TextField(blank=True, default="")
    word_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        app_label = "practice"
        ordering = ["task_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["section_attempt", "task_id"],
                name="unique_exam_writing_task",
            )
        ]

    def __str__(self) -> str:
        return f"{self.task_id} ({self.word_count} words)"