"""Django admin for examination content and attempts."""

from __future__ import annotations

from django.contrib import admin, messages
from django.utils.html import format_html

from .content.validators import content_usage, validate_version
from .content.versioning import publish_version, retire_version
from .models import (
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


class ExamVersionInline(admin.TabularInline):
    model = ExamVersion
    extra = 0
    fields = ("version_number", "status", "checksum", "published_at")
    readonly_fields = ("checksum", "published_at")
    show_change_link = True


@admin.register(ExamDefinition)
class ExamDefinitionAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "slug",
        "exam_type",
        "skill",
        "mode",
        "difficulty",
        "is_published",
        "is_recommended",
        "latest_published_version",
    )
    list_filter = ("exam_type", "mode", "difficulty", "is_published", "is_recommended")
    search_fields = ("title", "slug", "description")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [ExamVersionInline]
    filter_horizontal = ()


class ExamSectionInline(admin.StackedInline):
    model = ExamSection
    extra = 0
    fields = ("key", "skill", "order", "title", "duration_minutes", "instructions")


class ExamPassageInline(admin.StackedInline):
    model = ExamPassage
    extra = 0


class ExamQuestionGroupInline(admin.StackedInline):
    model = ExamQuestionGroup
    extra = 0
    fields = ("order", "title", "question_type", "skill_tag", "difficulty", "passage")


class ExamQuestionInline(admin.StackedInline):
    model = ExamQuestion
    extra = 0
    fields = (
        "question_number",
        "question_type",
        "prompt",
        "options",
        "answer_spec",
        "explanation",
        "skill_tag",
        "difficulty",
        "word_limit",
        "estimated_seconds",
    )


@admin.register(ExamVersion)
class ExamVersionAdmin(admin.ModelAdmin):
    list_display = (
        "definition",
        "version_number",
        "status",
        "checksum",
        "validation_state",
        "published_at",
    )
    list_filter = ("status",)
    search_fields = ("definition__title", "notes")
    readonly_fields = (
        "content_snapshot",
        "checksum",
        "validation_report",
        "published_at",
        "created_at",
        "updated_at",
        "usage_summary",
    )
    inlines = [ExamSectionInline]
    actions = ["validate_versions", "publish_versions", "retire_versions"]

    @admin.display(description="Validation")
    def validation_state(self, obj):
        report = obj.validation_report or {}
        if not report:
            return "Not checked"
        if report.get("valid"):
            return format_html('<span style="color:#1b663b">Valid</span>')
        return format_html(
            '<span style="color:#a12323">{} error(s)</span>',
            len(report.get("errors", [])),
        )

    @admin.display(description="Usage")
    def usage_summary(self, obj):
        usage = content_usage(obj) if obj.pk else {}
        return (
            f"{usage.get('used_questions', 0)} questions used in "
            f"{usage.get('attempts', 0)} responses; "
            f"{len(usage.get('duplicates', []))} duplicate prompt(s)"
        )

    @admin.action(description="Validate selected versions")
    def validate_versions(self, request, queryset):
        for version in queryset:
            report = validate_version(version)
            version.validation_report = report
            version.save(update_fields=["validation_report", "updated_at"])
        self.message_user(request, f"Validated {queryset.count()} version(s).", messages.SUCCESS)

    @admin.action(description="Validate and publish selected versions")
    def publish_versions(self, request, queryset):
        published = 0
        for version in queryset:
            try:
                publish_version(version)
                published += 1
            except ValueError as exc:
                self.message_user(request, f"{version}: {exc}", messages.ERROR)
        if published:
            self.message_user(request, f"Published {published} version(s).", messages.SUCCESS)

    @admin.action(description="Retire selected published versions")
    def retire_versions(self, request, queryset):
        retired = 0
        for version in queryset.filter(status="published"):
            try:
                retire_version(version)
                retired += 1
            except ValueError as exc:
                self.message_user(request, f"{version}: {exc}", messages.ERROR)
        if retired:
            self.message_user(request, f"Retired {retired} version(s).", messages.SUCCESS)


@admin.register(ExamSection)
class ExamSectionAdmin(admin.ModelAdmin):
    list_display = ("version", "key", "skill", "order", "title", "duration_minutes")
    list_filter = ("skill",)
    search_fields = ("title", "key", "version__definition__title")
    inlines = [ExamPassageInline, ExamQuestionGroupInline]


@admin.register(ExamPassage)
class ExamPassageAdmin(admin.ModelAdmin):
    list_display = ("section", "order", "title")
    search_fields = ("title", "body")


@admin.register(ExamQuestionGroup)
class ExamQuestionGroupAdmin(admin.ModelAdmin):
    list_display = ("section", "order", "title", "question_type", "skill_tag")
    list_filter = ("question_type", "difficulty")
    inlines = [ExamQuestionInline]


@admin.register(ExamQuestion)
class ExamQuestionAdmin(admin.ModelAdmin):
    list_display = (
        "question_number",
        "question_type",
        "short_prompt",
        "skill_tag",
        "difficulty",
    )
    list_filter = ("question_type", "difficulty", "skill_tag")
    search_fields = ("prompt", "explanation", "skill_tag")

    @admin.display(description="Prompt")
    def short_prompt(self, obj):
        return obj.prompt[:80]


class ExamSectionAttemptInline(admin.TabularInline):
    model = ExamSectionAttempt
    extra = 0
    readonly_fields = (
        "section",
        "status",
        "raw_score",
        "band",
        "time_spent_seconds",
        "started_at",
        "completed_at",
    )
    can_delete = False


@admin.register(ExamAttempt)
class ExamAttemptAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "definition",
        "attempt_number",
        "status",
        "mode",
        "overall_band",
        "scoring_status",
        "started_at",
        "completed_at",
    )
    list_filter = ("status", "mode", "scoring_status", "definition")
    search_fields = ("id", "session_key", "user__username")
    readonly_fields = (
        "id",
        "version",
        "started_at",
        "completed_at",
        "overall_band",
        "bands",
        "scoring_status",
        "metadata",
    )
    inlines = [ExamSectionAttemptInline]


@admin.register(ExamSectionAttempt)
class ExamSectionAttemptAdmin(admin.ModelAdmin):
    list_display = ("attempt", "section_key", "skill", "status", "band", "raw_score")
    list_filter = ("skill", "status")


@admin.register(ExamResponse)
class ExamResponseAdmin(admin.ModelAdmin):
    list_display = ("section_attempt", "question", "is_correct", "marked_for_review")
    list_filter = ("is_correct", "marked_for_review")


@admin.register(ExamWritingSubmission)
class ExamWritingSubmissionAdmin(admin.ModelAdmin):
    list_display = ("section_attempt", "task_id", "word_count", "updated_at")


@admin.register(ExamSpeakingRecording)
class ExamSpeakingRecordingAdmin(admin.ModelAdmin):
    list_display = ("id", "attempt", "part", "question_id", "duration_seconds", "created_at")


@admin.register(ExamAssessment)
class ExamAssessmentAdmin(admin.ModelAdmin):
    list_display = ("attempt", "skill", "task_id", "status", "band", "provider")
    list_filter = ("skill", "status")


@admin.register(ExamResult)
class ExamResultAdmin(admin.ModelAdmin):
    list_display = ("attempt", "overall_band", "scoring_status", "generated_at")
    readonly_fields = (
        "bands",
        "raw_scores",
        "question_type_performance",
        "skill_performance",
        "confidence",
        "conversion_versions",
    )


@admin.register(ExamReport)
class ExamReportAdmin(admin.ModelAdmin):
    list_display = ("attempt", "generated_at", "version")
    readonly_fields = ("payload", "recommendations")


@admin.register(ExamMistake)
class ExamMistakeAdmin(admin.ModelAdmin):
    list_display = ("attempt", "skill", "question_type", "skill_tag", "created_at")
    list_filter = ("skill", "question_type")


@admin.register(ExamAudioEvent)
class ExamAudioEventAdmin(admin.ModelAdmin):
    list_display = ("section_attempt", "part_key", "event", "created_at")
    list_filter = ("event",)


admin.site.site_header = "English Practice content management"
admin.site.site_title = "English Practice administration"
admin.site.index_title = "Examination content and learner attempts"