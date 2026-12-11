from __future__ import annotations

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from ..models import ExamAttempt, ExamVersion
from ..services import analytics
from .helpers import (
    answer_correctly,
    seed_content,
    start_attempt,
    start_section,
    submit_section,
)


class AnalyticsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def _completed_attempt(self, client, limit=5):
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        start_section(client, attempt, "listening")
        answer_correctly(client, attempt, "listening", limit=limit)
        submit_section(client, attempt, "listening")
        attempt.refresh_from_db()
        return attempt

    def test_dashboard_and_history(self):
        client = Client()
        first = self._completed_attempt(client)
        second = self._completed_attempt(client)
        session_key = client.session.session_key
        data = analytics.dashboard_data(None, session_key)
        self.assertEqual(data["attempt_count"], 2)
        self.assertEqual(data["best_overall"], 2.5)
        self.assertEqual(data["average_overall"], 2.5)
        self.assertEqual(data["streak"], 1)
        self.assertEqual(data["latest"].pk, second.pk)

        rows = client.get(reverse("practice:exam-history"))
        self.assertEqual(rows.status_code, 200)
        self.assertContains(rows, "Examination history")
        self.assertContains(rows, "Report")

        centre = client.get(reverse("practice:exam-centre"))
        self.assertEqual(centre.status_code, 200)
        self.assertContains(centre, "Skill progression")
        self.assertContains(centre, "Best overall")

    def test_analytics_aggregates_question_types_and_recurring_weaknesses(self):
        client = Client()
        first = self._completed_attempt(client)
        second = self._completed_attempt(client)
        session_key = client.session.session_key
        data = analytics.analytics_data(None, session_key)
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["progression"]), 2)
        self.assertTrue(data["question_types"])
        self.assertTrue(data["sections"])
        self.assertTrue(data["recurring_weaknesses"])
        self.assertIsNotNone(data["improvement"])

        report = analytics.build_report(second)
        recommendations = report.recommendations
        self.assertTrue(recommendations["recurring_weaknesses"])
        self.assertIn("lesson_url", recommendations["recurring_weaknesses"][0])
        self.assertTrue(recommendations["steps"])

    def test_compare_attempts(self):
        client = Client()
        first = self._completed_attempt(client, limit=2)
        second = self._completed_attempt(client, limit=32)
        comparison = analytics.compare_attempts(first, second)
        self.assertGreater(comparison["overall_change"], 0)
        skills = {row["skill"]: row for row in comparison["skill_changes"]}
        self.assertEqual(skills["listening"]["before"], 1.5)
        self.assertEqual(skills["listening"]["after"], 7.5)

        page = client.get(
            f"{reverse('practice:exam-compare')}?a={first.pk}&b={second.pk}"
        )
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Overall change")

    def test_target_band_planner(self):
        client = Client()
        self._completed_attempt(client)
        target_date = (timezone.localdate() + timedelta(days=60)).isoformat()
        response = client.post(
            reverse("practice:exam-analytics"),
            {"target_band": "7.5", "target_date": target_date},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "week plan")
        self.assertContains(response, "Milestones")

    def test_analytics_page_renders(self):
        client = Client()
        self._completed_attempt(client)
        response = client.get(reverse("practice:exam-analytics"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Question-type accuracy")
        self.assertContains(response, "Target band planner")


class HistoryIsolationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_attempts_are_scoped_to_the_session_then_to_the_user(self):
        first = Client()
        attempt = start_attempt(first, "ielts-listening-exam", mode="practice")
        start_section(first, attempt, "listening")
        submit_section(first, attempt, "listening")

        second = Client()
        state = second.get("/api/exams/history/")
        self.assertEqual(state.status_code, 200)
        self.assertEqual(state.json()["attempts"], [])

        register = first.post(
            "/accounts/register/",
            {
                "username": "history-user",
                "password1": "a-long-password-123",
                "password2": "a-long-password-123",
            },
        )
        self.assertIn(register.status_code, {302, 303})
        attempt.refresh_from_db()
        self.assertIsNotNone(attempt.user_id)
        history = first.get("/api/exams/history/").json()["attempts"]
        self.assertEqual(len(history), 1)
        self.assertEqual(history[0]["attempt_id"], str(attempt.pk))

        other = Client()
        other.post(
            "/accounts/register/",
            {
                "username": "other-user",
                "password1": "another-long-password-123",
                "password2": "another-long-password-123",
            },
        )
        self.assertEqual(other.get("/api/exams/history/").json()["attempts"], [])


class AccountFlowTests(TestCase):
    def test_login_claims_anonymous_attempts_before_session_rotation(self):
        User.objects.create_user(username="claiming-learner", password="secret-password-123")
        client = Client()
        attempt = start_attempt(client, "ielts-listening-exam", mode="practice")
        self.assertIsNone(attempt.user_id)
        response = client.post(
            "/accounts/login/",
            {"username": "claiming-learner", "password": "secret-password-123"},
        )
        self.assertIn(response.status_code, {302, 303})
        attempt.refresh_from_db()
        self.assertIsNotNone(attempt.user_id)
        self.assertEqual(attempt.user.username, "claiming-learner")

    def test_login_and_logout(self):
        User.objects.create_user(username="learner", password="secret-password-123")
        client = Client()
        response = client.post(
            "/accounts/login/", {"username": "learner", "password": "secret-password-123"}
        )
        self.assertIn(response.status_code, {302, 303})
        self.assertTrue(client.session.get("_auth_user_id"))
        page = client.get(reverse("practice:exam-centre"))
        self.assertContains(page, "learner")
        response = client.post("/accounts/logout/")
        self.assertIn(response.status_code, {302, 303})
        self.assertFalse(client.session.get("_auth_user_id"))


class ContentManagementTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()
        cls.staff = User.objects.create_superuser(
            username="staff", password="staff-password-123", email="staff@example.com"
        )

    def test_staff_can_open_content_management(self):
        client = Client()
        client.force_login(self.staff)
        response = client.get(reverse("practice:exam-content-manage"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Examination content management")
        self.assertContains(response, "Publish")

    def test_staff_can_preview_questions_and_answer_keys(self):
        client = Client()
        client.force_login(self.staff)
        version = ExamVersion.objects.filter(status="published").first()
        response = client.get(
            reverse("practice:exam-content-preview", args=[version.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Staff preview")
        self.assertContains(response, "Answer:")
        self.assertContains(response, "whitfield")

    def test_anonymous_cannot_open_content_management(self):
        response = Client().get(reverse("practice:exam-content-manage"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response["Location"])