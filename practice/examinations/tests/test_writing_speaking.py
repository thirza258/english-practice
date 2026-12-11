from __future__ import annotations

import json
import os
import tempfile
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from ..models import ExamAssessment, ExamAttempt
from .helpers import (
    ai_speaking_report,
    ai_writing_report,
    api_state,
    post_json,
    save_speaking_transcript,
    save_writing_response,
    seed_content,
    start_attempt,
    start_section,
    submit_section,
)


@override_settings(EXAM_AI_ENABLED=False)
class WritingAssessmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def _start(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-writing-exam", mode="practice")
        start_section(client, attempt, "writing")
        state = api_state(client, attempt)
        tasks = state["sections"][0]["content"]["tasks"]
        for task in tasks:
            response = save_writing_response(client, attempt, task["id"])
            self.assertEqual(response.status_code, 200)
        return client, attempt, tasks

    def test_local_measured_assessment_has_four_criteria(self):
        client, attempt, tasks = self._start()
        response = submit_section(client, attempt, "writing")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        assessments = ExamAssessment.objects.filter(
            section_attempt__attempt=attempt, skill="writing"
        ).order_by("task_id")
        self.assertEqual(assessments.count(), 2)
        task1, task2 = assessments
        self.assertEqual(task1.status, "local_estimate")
        self.assertEqual(task1.criteria[0]["label"], "Task Achievement")
        self.assertEqual(task2.criteria[0]["label"], "Task Response")
        self.assertEqual({row["key"] for row in task1.criteria}, {
            "task_achievement",
            "coherence_cohesion",
            "lexical_resource",
            "grammatical_range",
        })
        self.assertIsNotNone(attempt.bands["writing"])

    def test_task_two_is_weighted_twice(self):
        client, attempt, tasks = self._start()
        low = ai_writing_report()
        low["bands"] = {
            "task_response": 6.0,
            "coherence_cohesion": 6.0,
            "lexical_resource": 6.0,
            "grammatical_range": 6.0,
        }
        high = ai_writing_report()
        high["bands"] = {
            "task_response": 8.0,
            "coherence_cohesion": 8.0,
            "lexical_resource": 8.0,
            "grammatical_range": 8.0,
        }
        with override_settings(EXAM_AI_ENABLED=True), mock.patch.dict(
            os.environ, {"OPENROUTER_API_KEY": "test-key"}
        ), mock.patch(
            "practice.examinations.engines.writing.evaluate_exam_writing",
            side_effect=[low, high],
        ):
            response = submit_section(client, attempt, "writing")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        # Task 1 = 6.0 (weight 1), Task 2 = 8.0 (weight 2): (6 + 16) / 3 = 7.33 -> 7.5
        self.assertEqual(attempt.bands["writing"], 7.5)


@override_settings(EXAM_AI_ENABLED=False, MEDIA_ROOT=tempfile.mkdtemp())
class SpeakingAssessmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_transcript_assessment_reports_pronunciation_as_unassessed(self):
        client = Client()
        attempt = start_attempt(client, "ielts-speaking-exam", mode="practice")
        start_section(client, attempt, "speaking")
        self.assertEqual(save_speaking_transcript(client, attempt).status_code, 201)
        response = submit_section(client, attempt, "speaking")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        assessment = ExamAssessment.objects.get(
            section_attempt__attempt=attempt, task_id="speaking_overall"
        )
        self.assertEqual(assessment.status, "local_estimate")
        criteria = {row["key"]: row for row in assessment.criteria}
        self.assertEqual(
            set(criteria),
            {"fluency", "lexical_resource", "grammatical_range", "pronunciation"},
        )
        self.assertIsNone(criteria["pronunciation"]["band"])
        self.assertTrue(assessment.feedback["limited_assessment"])
        self.assertIn("not acoustically analysed", assessment.feedback["pronunciation_note"])
        self.assertIsNotNone(attempt.bands["speaking"])
        # The reported band is the average of the three assessed criteria only.
        expected = round(
            sum(
                criteria[key]["band"]
                for key in ("fluency", "lexical_resource", "grammatical_range")
            )
            / 3
            * 2
        ) / 2
        self.assertAlmostEqual(attempt.bands["speaking"], expected, places=1)

    def test_examiner_turn_sequence_never_exposes_answers(self):
        client = Client()
        attempt = start_attempt(client, "ielts-speaking-exam", mode="practice")
        start_section(client, attempt, "speaking")
        url = f"/api/exams/attempts/{attempt.pk}/sections/speaking/examiner/"
        first = post_json(client, url, {"history": []})
        self.assertEqual(first.status_code, 200)
        turn = first.json()["turn"]
        self.assertFalse(turn["done"])
        self.assertEqual(turn["part"], 1)
        self.assertNotIn("answer_spec", json.dumps(first.json()))

        history = [
            {"role": "examiner", "item_id": turn["item_id"], "text": turn["text"]},
            {"role": "candidate", "item_id": turn["item_id"], "text": "I live in a small flat."},
        ]
        second = post_json(client, url, {"history": history})
        self.assertEqual(second.status_code, 200)
        self.assertNotIn("explanation", json.dumps(second.json()))

    def test_audio_only_speaking_can_receive_a_transcript_after_submission(self):
        client = Client()
        attempt = start_attempt(client, "ielts-speaking-exam", mode="practice")
        start_section(client, attempt, "speaking")
        audio = SimpleUploadedFile(
            "answer.webm", b"RIFF....WEBMdata", content_type="audio/webm"
        )
        response = client.post(
            f"/api/exams/attempts/{attempt.pk}/sections/speaking/recordings/",
            {
                "part": "1",
                "question_id": "p1q1",
                "duration_seconds": "40",
                "audio": audio,
            },
        )
        self.assertEqual(response.status_code, 201)
        submit_section(client, attempt, "speaking")
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        assessment = ExamAssessment.objects.get(
            section_attempt__attempt=attempt, task_id="speaking_overall"
        )
        self.assertEqual(assessment.status, "pending")
        self.assertEqual(attempt.scoring_status, "pending")
        self.assertIsNone(attempt.overall_band)

        add_transcript = client.post(
            f"/api/exams/attempts/{attempt.pk}/sections/speaking/recordings/",
            {
                "part": "1",
                "question_id": "p1q1",
                "duration_seconds": "40",
                "transcript": (
                    "I live near the city centre because it is close to work. "
                    "At weekends I like walking in the park with friends."
                ),
            },
        )
        self.assertEqual(add_transcript.status_code, 201)
        retry = post_json(
            client, f"/api/exams/attempts/{attempt.pk}/retry-assessment/"
        )
        self.assertEqual(retry.status_code, 200)
        attempt.refresh_from_db()
        assessment.refresh_from_db()
        self.assertEqual(assessment.status, "local_estimate")
        self.assertIsNotNone(attempt.bands["speaking"])
        self.assertEqual(attempt.scoring_status, "complete")


@override_settings(EXAM_AI_ENABLED=True, EXAM_REQUIRE_AI_FOR_WRITING=True)
class PendingAiAssessmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def _prepare(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-writing-exam", mode="practice")
        start_section(client, attempt, "writing")
        state = api_state(client, attempt)
        for task in state["sections"][0]["content"]["tasks"]:
            save_writing_response(client, attempt, task["id"])
        return client, attempt

    def test_provider_failure_keeps_responses_and_marks_assessment_pending(self):
        client, attempt = self._prepare()
        with mock.patch.dict(
            os.environ, {"OPENROUTER_API_KEY": "test-key"}
        ), mock.patch(
            "practice.examinations.engines.writing.evaluate_exam_writing",
            side_effect=RuntimeError("provider unavailable"),
        ):
            response = submit_section(client, attempt, "writing")
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        self.assertIsNone(attempt.bands["writing"])
        self.assertIsNone(attempt.overall_band)
        self.assertEqual(attempt.scoring_status, "pending")
        assessments = ExamAssessment.objects.filter(
            section_attempt__attempt=attempt, skill="writing"
        )
        self.assertEqual(set(assessments.values_list("status", flat=True)), {"pending"})
        self.assertTrue(
            all(assessment.feedback.get("essay") for assessment in assessments)
        )
        report = client.get(f"/api/exams/attempts/{attempt.pk}/report/").json()["report"]
        self.assertEqual(report["result"]["scoring_status"], "pending")
        pending_page = client.get(f"/exams/attempts/{attempt.pk}/report/")
        self.assertContains(pending_page, "Some AI assessments are still pending")

    def test_retry_assessment_completes_when_provider_returns(self):
        client, attempt = self._prepare()
        with mock.patch.dict(
            os.environ, {"OPENROUTER_API_KEY": "test-key"}
        ), mock.patch(
            "practice.examinations.engines.writing.evaluate_exam_writing",
            side_effect=RuntimeError("provider unavailable"),
        ):
            submit_section(client, attempt, "writing")
        with mock.patch.dict(
            os.environ, {"OPENROUTER_API_KEY": "test-key"}
        ), mock.patch(
            "practice.examinations.engines.writing.evaluate_exam_writing",
            return_value=ai_writing_report(),
        ):
            response = post_json(
                client, f"/api/exams/attempts/{attempt.pk}/retry-assessment/"
            )
        self.assertEqual(response.status_code, 200)
        attempt.refresh_from_db()
        self.assertIsNotNone(attempt.bands["writing"])
        self.assertEqual(attempt.scoring_status, "complete")
        self.assertEqual(
            set(
                ExamAssessment.objects.filter(
                    section_attempt__attempt=attempt, skill="writing"
                ).values_list("status", flat=True)
            ),
            {"completed"},
        )


@override_settings(EXAM_AI_ENABLED=True)
class AiSpeakingAssessmentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_ai_review_keeps_pronunciation_unassessed(self):
        client = Client()
        attempt = start_attempt(client, "ielts-speaking-exam", mode="practice")
        start_section(client, attempt, "speaking")
        save_speaking_transcript(client, attempt)
        with mock.patch.dict(
            os.environ, {"OPENROUTER_API_KEY": "test-key"}
        ), mock.patch(
            "practice.examinations.engines.speaking.evaluate_exam_speaking",
            return_value=ai_speaking_report(),
        ):
            response = submit_section(client, attempt, "speaking")
        self.assertEqual(response.status_code, 200)
        assessment = ExamAssessment.objects.get(
            section_attempt__attempt=attempt, task_id="speaking_overall"
        )
        self.assertEqual(assessment.status, "completed")
        criteria = {row["key"]: row for row in assessment.criteria}
        self.assertEqual(criteria["fluency"]["band"], 7.0)
        self.assertIsNone(criteria["pronunciation"]["band"])
        self.assertTrue(assessment.feedback["limited_assessment"])
        self.assertEqual(assessment.feedback["assessed_by"], "examiner")