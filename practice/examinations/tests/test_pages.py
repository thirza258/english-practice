from __future__ import annotations

import json

from django.test import Client, TestCase
from django.urls import reverse

from .helpers import seed_content, start_attempt


class ExaminationPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_centre_lists_full_single_and_custom_examinations(self):
        response = Client().get(reverse("practice:exam-centre"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "IELTS Academic Full Mock Examination")
        self.assertContains(response, "IELTS General Training Full Mock Examination")
        self.assertContains(response, "Single-skill examinations")
        self.assertContains(response, "Custom examination")
        self.assertContains(response, "Diagnostic examination")
        self.assertContains(response, "Estimated practice results")

    def test_definition_page_shows_structure_and_start_form(self):
        response = Client().get(
            reverse("practice:exam-definition", args=["ielts-academic-full"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Listening")
        self.assertContains(response, "40 questions")
        self.assertContains(response, "Start this examination")
        self.assertContains(response, 'name="mode"')
        self.assertContains(response, "Strict simulation")

    def test_custom_definition_exposes_configuration(self):
        response = Client().get(
            reverse("practice:exam-definition", args=["custom-exam"])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Custom configuration")
        self.assertContains(response, 'name="count_listening"')
        self.assertContains(response, 'name="variant"')

    def test_invalid_mode_returns_a_readable_error(self):
        response = Client().post(
            reverse("practice:exam-start", args=["ielts-listening-exam"]),
            {"mode": "teleportation", "difficulty": "intermediate"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, "Unknown examination mode", status_code=400)

    def test_runner_page_renders_without_exposing_answer_keys(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        response = client.get(reverse("practice:exam-runner", args=[attempt.pk]))
        self.assertEqual(response.status_code, 200)
        blob = response.content.decode().lower()
        self.assertNotIn("answer_spec", blob)
        self.assertNotIn("whitfield", blob)
        self.assertIn("exam-initial-state", blob)

    def test_malformed_json_returns_a_client_error(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        response = client.post(
            f"/api/exams/attempts/{attempt.pk}/answers/",
            data="{not valid json",
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("valid JSON", response.json()["error"])

    def test_login_and_register_pages_render(self):
        client = Client()
        self.assertEqual(client.get(reverse("practice:login")).status_code, 200)
        self.assertEqual(client.get(reverse("practice:register")).status_code, 200)

    def test_completed_runner_redirects_to_report(self):
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        client.post(
            f"/api/exams/attempts/{attempt.pk}/sections/listening/start/",
            data=json.dumps({}),
            content_type="application/json",
        )
        client.post(
            f"/api/exams/attempts/{attempt.pk}/sections/listening/submit/",
            data=json.dumps({}),
            content_type="application/json",
        )
        response = client.get(reverse("practice:exam-runner", args=[attempt.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"],
            reverse("practice:exam-report", args=[attempt.pk]),
        )


class CsrfTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_api_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        definition_page = client.get(
            reverse("practice:exam-definition", args=["ielts-listening-exam"])
        )
        token = definition_page.cookies.get("csrftoken")
        self.assertIsNotNone(token)
        start = client.post(
            reverse("practice:exam-start", args=["ielts-listening-exam"]),
            {"mode": "practice", "difficulty": "intermediate", "csrfmiddlewaretoken": token.value},
        )
        self.assertEqual(start.status_code, 302)
        from ..models import ExamAttempt

        attempt = ExamAttempt.objects.order_by("-started_at").first()
        response = client.post(
            f"/api/exams/attempts/{attempt.pk}/answers/",
            data=json.dumps({"section_key": "listening", "question_id": "1", "value": "x"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)