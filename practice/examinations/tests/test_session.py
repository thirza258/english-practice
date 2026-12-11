from __future__ import annotations

import json
from datetime import timedelta

from django.test import Client, TestCase
from django.utils import timezone

from ..models import (
    ExamAttempt,
    ExamDefinition,
    ExamQuestion,
    ExamResponse,
    ExamSectionAttempt,
)
from .helpers import (
    answer_correctly,
    api_state,
    definition,
    post_json,
    section_questions,
    seed_content,
    start_attempt,
    start_section,
    submit_section,
)


class AttemptCreationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_practice_attempt_opens_every_section(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="practice")
        statuses = list(
            attempt.section_attempts.order_by("order").values_list("status", flat=True)
        )
        self.assertEqual(statuses, ["available", "available", "available", "available"])

    def test_strict_attempt_locks_later_sections(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="strict_simulation")
        statuses = list(
            attempt.section_attempts.order_by("order").values_list("status", flat=True)
        )
        self.assertEqual(statuses, ["available", "locked", "locked", "locked"])

    def test_attempt_number_increments(self):
        client = Client()
        first = start_attempt(client, "ielts-listening-exam", mode="practice")
        second = start_attempt(client, "ielts-listening-exam", mode="practice")
        self.assertEqual(first.attempt_number, 1)
        self.assertEqual(second.attempt_number, 2)

    def test_attempt_pins_the_published_snapshot(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        version = definition("ielts-listening-exam").latest_published_version
        self.assertEqual(attempt.version_id, version.pk)
        self.assertEqual(attempt.version.content_snapshot, version.content_snapshot)

    def test_custom_examination_uses_requested_counts(self):
        client = Client()
        response = client.post(
            "/exams/custom-exam/start/",
            {
                "mode": "practice",
                "difficulty": "intermediate",
                "variant": "general_training",
                "skills": ["listening", "reading", "writing"],
                "count_listening": "5",
                "duration_listening": "5",
                "count_reading": "5",
                "duration_reading": "10",
                "count_writing": "1",
                "duration_writing": "20",
                "count_speaking": "0",
            },
        )
        self.assertIn(response.status_code, {302, 303})
        attempt = ExamAttempt.objects.order_by("-started_at").first()
        totals = {
            item.section_key: item.total_questions
            for item in attempt.section_attempts.all()
        }
        self.assertEqual(totals["listening"], 5)
        self.assertEqual(totals["reading"], 5)
        self.assertEqual(totals["writing"], 1)
        self.assertNotIn("speaking", totals)
        # General Training reading uses the GT conversion table at grading time.
        self.assertEqual(attempt.metadata["custom_config"]["variant"], "general_training")

    def test_custom_examination_can_enforce_strict_navigation(self):
        client = Client()
        response = client.post(
            "/exams/custom-exam/start/",
            {
                "mode": "strict_simulation",
                "difficulty": "advanced",
                "variant": "academic",
                "skills": ["listening", "reading"],
                "count_listening": "5",
                "duration_listening": "5",
                "count_reading": "5",
                "duration_reading": "10",
                "navigation": "strict",
                "timing": "on",
            },
        )
        self.assertIn(response.status_code, {302, 303})
        attempt = ExamAttempt.objects.order_by("-started_at").first()
        statuses = list(
            attempt.section_attempts.order_by("order").values_list("status", flat=True)
        )
        self.assertEqual(statuses, ["available", "locked"])
        self.assertTrue(attempt.metadata["strict_navigation"])
        self.assertTrue(attempt.metadata["timing_enforced"])

    def test_speaking_style_can_be_chosen_at_start(self):
        client = Client()
        attempt = start_attempt(
            client,
            "ielts-academic-full",
            mode="practice",
            extra={"speaking_mode": "live"},
        )
        state = api_state(client, attempt)
        speaking = next(
            section for section in state["sections"] if section["skill"] == "speaking"
        )
        self.assertEqual(speaking["content"]["mode"], "live")
        self.assertTrue(speaking["content"]["examiner_intro"])
        self.assertEqual(attempt.metadata["speaking_mode"], "live")

    def test_diagnostic_sections_are_targeted(self):
        client = Client()
        attempt = start_attempt(client, "ielts-diagnostic", mode="diagnostic")
        totals = {
            item.section_key: item.total_questions
            for item in attempt.section_attempts.all()
        }
        self.assertEqual(totals, {"listening": 10, "reading": 10, "writing": 1, "speaking": 1})


class AutosaveAndRecoveryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_answer_is_saved_and_restored(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        question = section_questions(attempt, "listening")[0]
        response = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "Whitfield",
            },
        )
        self.assertEqual(response.status_code, 200)
        state = api_state(client, attempt)
        self.assertEqual(
            state["responses"][str(question.pk)], {"text": "Whitfield"}
        )
        self.assertEqual(
            state["sections"][0]["current_question_id"], str(question.pk)
        )
        self.assertTrue(ExamResponse.objects.filter(question=question).exists())

    def test_last_active_question_is_restored_in_initial_state(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        question = section_questions(attempt, "listening")[3]
        post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "touring",
            },
        )
        page = client.get(f"/exams/attempts/{attempt.pk}/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, f'"current_question_id": "{question.pk}"')

    def test_word_limit_is_enforced_server_side(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        question = section_questions(attempt, "listening")[0]  # one word
        response = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "this is far too many words",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("word limit", response.json()["error"])
        self.assertFalse(ExamResponse.objects.filter(question=question).exists())


class TimerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def _expire_section(self, attempt, seconds=5):
        section_attempt = attempt.section_attempts.get(section_key="listening")
        section_attempt.deadline_at = timezone.now() - timedelta(seconds=seconds)
        section_attempt.save(update_fields=["deadline_at"])
        return section_attempt

    def test_server_deadline_auto_submits_a_single_section_exam(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-listening-exam", mode="exam_simulation"
        )
        start_section(client, attempt, "listening")
        self._expire_section(attempt)
        response = client.get(f"/api/exams/attempts/{attempt.pk}/timer/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "expired")
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "expired")
        self.assertEqual(
            attempt.section_attempts.get(section_key="listening").status, "expired"
        )

    def test_expired_attempt_keeps_an_accessible_report(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-listening-exam", mode="exam_simulation"
        )
        start_section(client, attempt, "listening")
        self._expire_section(attempt)
        timer_response = client.get(f"/api/exams/attempts/{attempt.pk}/timer/")
        self.assertEqual(timer_response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "expired")
        report_page = client.get(f"/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(report_page.status_code, 200)
        self.assertContains(report_page, "Time expired")
        report_api = client.get(f"/api/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(report_api.status_code, 200)
        self.assertEqual(report_api.json()["report"]["attempt"]["status"], "expired")

    def test_late_answer_is_rejected_and_section_submitted(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-listening-exam", mode="exam_simulation"
        )
        start_section(client, attempt, "listening")
        question = section_questions(attempt, "listening")[0]
        self._expire_section(attempt)
        response = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "Whitfield",
            },
        )
        self.assertEqual(response.status_code, 409)
        attempt.refresh_from_db()
        self.assertEqual(
            attempt.section_attempts.get(section_key="listening").status, "expired"
        )

    def test_attempt_deadline_finalises_remaining_sections(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-academic-full", mode="exam_simulation"
        )
        start_section(client, attempt, "listening")
        attempt.deadline_at = timezone.now() - timedelta(seconds=1)
        attempt.save(update_fields=["deadline_at"])
        response = client.get(f"/api/exams/attempts/{attempt.pk}/timer/")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "expired")
        self.assertFalse(
            attempt.section_attempts.exclude(
                status__in={"submitted", "expired"}
            ).exists()
        )

    def test_practice_mode_has_no_hard_deadline(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        section_attempt = attempt.section_attempts.get(section_key="listening")
        self.assertIsNone(section_attempt.deadline_at)


class SubmissionLockTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_section_answers_lock_after_submission(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        question = section_questions(attempt, "listening")[0]
        post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "Whitfield",
            },
        )
        response = submit_section(client, attempt, "listening")
        self.assertEqual(response.status_code, 200)
        late = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "listening",
                "question_id": str(question.pk),
                "value": "Different",
            },
        )
        self.assertEqual(late.status_code, 409)

    def test_duplicate_submission_is_idempotent(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        answer_correctly(client, attempt, "listening", limit=3)
        first = submit_section(client, attempt, "listening")
        second = submit_section(client, attempt, "listening")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        self.assertEqual(ExamResponse.objects.filter(section_attempt__attempt=attempt).count(), 3)

    def test_submit_exam_finalises_all_sections_once(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="practice")
        response = post_json(client, f"/api/exams/attempts/{attempt.pk}/submit/")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        self.assertEqual(attempt.scoring_status, "complete")
        self.assertIsNotNone(attempt.result.overall_band)
        second = post_json(client, f"/api/exams/attempts/{attempt.pk}/submit/")
        self.assertEqual(second.status_code, 200)


class NavigationAndAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_strict_mode_requires_sections_in_order(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-academic-full", mode="strict_simulation"
        )
        blocked = start_section(client, attempt, "reading")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(start_section(client, attempt, "listening").status_code, 200)
        self.assertEqual(submit_section(client, attempt, "listening").status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(
            attempt.section_attempts.get(section_key="reading").status, "available"
        )
        self.assertEqual(start_section(client, attempt, "reading").status_code, 200)
        self.assertEqual(start_section(client, attempt, "writing").status_code, 403)

    def test_practice_mode_allows_out_of_order_sections(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="practice")
        self.assertEqual(start_section(client, attempt, "writing").status_code, 200)

    def test_cross_session_access_is_denied(self):
        owner = Client()
        attempt = start_attempt(owner, "ielts-listening-exam", mode="practice")
        stranger = Client()
        response = stranger.get(f"/api/exams/attempts/{attempt.pk}/")
        self.assertEqual(response.status_code, 403)
        page = stranger.get(f"/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(page.status_code, 403)

    def test_answers_cannot_be_added_to_a_locked_section(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-academic-full", mode="strict_simulation"
        )
        question = section_questions(attempt, "reading")[0]
        response = post_json(
            client,
            f"/api/exams/attempts/{attempt.pk}/answers/",
            {
                "section_key": "reading",
                "question_id": str(question.pk),
                "value": "TRUE",
            },
        )
        self.assertEqual(response.status_code, 409)