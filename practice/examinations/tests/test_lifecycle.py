from __future__ import annotations

import json

from django.test import Client, TestCase
from django.urls import reverse

from ..models import ExamAttempt, ExamResponse
from .helpers import (
    api_state,
    answer_correctly,
    correct_value,
    definition,
    post_json,
    save_speaking_transcript,
    save_writing_response,
    section_questions,
    seed_content,
    start_attempt,
    start_section,
    submit_section,
)


class IntegrityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_public_state_hides_answer_keys_and_transcripts(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        blob = json.dumps(api_state(client, attempt))
        self.assertNotIn("answer_spec", blob)
        self.assertNotIn("whitfield", blob.lower())
        self.assertNotIn("how can i help you", blob.lower())
        self.assertNotIn("the caller spells his surname", blob.lower())

    def test_definition_api_has_no_answer_keys(self):
        client = Client()
        response = client.get("/api/exams/definitions/")
        self.assertEqual(response.status_code, 200)
        blob = response.content.decode().lower()
        self.assertNotIn("answer_spec", blob)
        self.assertNotIn("whitfield", blob)

    def test_audio_policy_is_enforced_server_side(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-academic-full", mode="strict_simulation"
        )
        start_section(client, attempt, "listening")
        url = f"/api/exams/attempts/{attempt.pk}/sections/listening/audio/1/"
        first = post_json(client, url)
        self.assertEqual(first.status_code, 200, first.content[:500])
        self.assertIn("segments", first.json())
        self.assertIn("Good morning, Riverside Cycle Hire", first.json()["segments"][0]["text"])
        second = post_json(client, url)
        self.assertEqual(second.status_code, 403)
        # The transcript is not in the public state before submission.
        state_blob = json.dumps(api_state(client, attempt)).lower()
        self.assertNotIn("good morning, riverside cycle hire", state_blob)

    def test_listening_transcript_released_after_practice_submission(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        submit_section(client, attempt, "listening")
        state = api_state(client, attempt)
        # A single-skill attempt is complete, so the report link is available.
        self.assertEqual(state["status"], "completed")
        report = client.get(f"/api/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(report.status_code, 200)
        payload = report.json()["report"]
        transcripts = payload["sections"][0]["transcripts"]
        self.assertTrue(
            any("Riverside Cycle Hire" in item["transcript"] for item in transcripts)
        )
        first_question = payload["sections"][0]["questions"][0]
        self.assertEqual(first_question["correct_answer"], "whitfield")

    def test_exam_mode_withholds_review_until_the_exam_ends(self):
        client = Client()
        attempt = start_attempt(
            client, "ielts-academic-full", mode="exam_simulation"
        )
        start_section(client, attempt, "listening")
        answer_correctly(client, attempt, "listening", limit=2)
        submit_section(client, attempt, "listening")
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "in_progress")
        state = api_state(client, attempt)
        listening = next(
            section for section in state["sections"] if section["key"] == "listening"
        )
        self.assertNotIn("review", listening)
        self.assertNotIn("answer_spec", json.dumps(state))
        self.assertNotIn("how can i help you", json.dumps(state).lower())

    def test_attempt_report_is_private(self):
        owner = Client()
        attempt = start_attempt(owner, "ielts-listening-exam", mode="practice")
        outsider = Client()
        self.assertEqual(
            outsider.get(f"/api/exams/attempts/{attempt.pk}/report/").status_code,
            403,
        )


class FullExamLifecycleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def _seed_correct_responses(self, attempt, section_key: str, limit: int | None = None):
        section_attempt = attempt.section_attempts.get(section_key=section_key)
        questions = section_questions(attempt, section_key)
        if limit is not None:
            questions = questions[:limit]
        for question in questions:
            ExamResponse.objects.create(
                section_attempt=section_attempt,
                question=question,
                value={"text": correct_value(question)},
            )

    def test_complete_academic_exam_report(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="practice")

        start_section(client, attempt, "listening")
        self._seed_correct_responses(attempt, "listening", limit=38)
        self.assertEqual(submit_section(client, attempt, "listening").status_code, 200)

        start_section(client, attempt, "reading")
        self._seed_correct_responses(attempt, "reading", limit=20)
        self.assertEqual(submit_section(client, attempt, "reading").status_code, 200)

        start_section(client, attempt, "writing")
        state = api_state(client, attempt)
        tasks = next(
            section for section in state["sections"] if section["key"] == "writing"
        )["content"]["tasks"]
        for task in tasks:
            response = save_writing_response(client, attempt, task["id"])
            self.assertEqual(response.status_code, 200)
        self.assertEqual(submit_section(client, attempt, "writing").status_code, 200)

        start_section(client, attempt, "speaking")
        self.assertEqual(save_speaking_transcript(client, attempt).status_code, 201)
        self.assertEqual(submit_section(client, attempt, "speaking").status_code, 200)

        attempt.refresh_from_db()
        self.assertEqual(attempt.status, "completed")
        self.assertIsNotNone(attempt.overall_band)
        self.assertIn("listening", attempt.bands)
        self.assertIn("writing", attempt.bands)
        self.assertIn("speaking", attempt.bands)

        report_response = client.get(f"/api/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(report_response.status_code, 200)
        report = report_response.json()["report"]
        self.assertEqual(len(report["sections"]), 4)
        self.assertIn("recommendations", report)
        self.assertTrue(report["recommendations"]["steps"])
        self.assertTrue(report["result"]["question_type_performance"])
        self.assertIn("estimated", report["result"])
        self.assertTrue(report["result"]["estimated"])

        writing = next(section for section in report["sections"] if section["skill"] == "writing")
        self.assertEqual(len(writing["tasks"]), 2)
        labels = {
            criterion["label"]
            for task in writing["tasks"]
            for criterion in task["criteria"]
        }
        self.assertIn("Task Achievement", labels)
        self.assertIn("Task Response", labels)

        speaking = next(section for section in report["sections"] if section["skill"] == "speaking")
        pronunciation = next(
            criterion for criterion in speaking["criteria"] if criterion["key"] == "pronunciation"
        )
        self.assertIsNone(pronunciation["band"])
        self.assertIn("not acoustically analysed", pronunciation["comment"])

        page = client.get(reverse("practice:exam-report", args=[attempt.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Examination report")
        self.assertContains(page, "Detailed review")
        self.assertContains(page, "Personalized improvement plan")

        certificate = client.get(reverse("practice:exam-certificate", args=[attempt.pk]))
        self.assertEqual(certificate.status_code, 200)
        self.assertContains(certificate, "official IELTS certificate")
        self.assertContains(certificate, "must not be presented as one")

    def test_report_is_not_available_before_completion(self):
        client = Client()
        attempt = start_attempt(client, "ielts-academic-full", mode="practice")
        response = client.get(reverse("practice:exam-report", args=[attempt.pk]))
        self.assertEqual(response.status_code, 302)
        api = client.get(f"/api/exams/attempts/{attempt.pk}/report/")
        self.assertEqual(api.status_code, 409)

    def test_submit_exam_records_unanswered_and_incorrect(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        answer_correctly(client, attempt, "listening", limit=2)
        response = post_json(client, f"/api/exams/attempts/{attempt.pk}/submit/")
        self.assertEqual(response.status_code, 200)
        report = client.get(
            f"/api/exams/attempts/{attempt.pk}/report/"
        ).json()["report"]
        self.assertEqual(report["result"]["answered_count"], 2)
        self.assertGreater(report["result"]["unanswered_count"], 0)
        self.assertTrue(report["unanswered_questions"])
        self.assertEqual(report["result"]["scoring_status"], "complete")