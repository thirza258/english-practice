from datetime import date
from django.test import Client, TestCase
from django.urls import reverse
import json

from practice.daily_challenges import challenge_for_day
from practice.gamification import learning_day


class MobileApiTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_mobile_session_creation(self):
        url = reverse("practice:api-v1-mobile-session")
        payload = {
            "device_id": "test_device_unit_1",
            "onboarding_data": {
                "cefr_level": "B2",
                "learning_goal": "Ace IELTS",
                "daily_practice_target": 20,
            },
        }
        resp = self.client.post(url, data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["access_token"].startswith("ep_acc_"))
        self.assertEqual(data["profile"]["cefr_level"], "B2")

    def test_token_refresh(self):
        url = reverse("practice:api-v1-token-refresh")
        resp = self.client.post(url, data=json.dumps({"refresh_token": "ep_ref_dummy"}), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["access_token"].startswith("ep_acc_"))

    def test_courses_list_api(self):
        url = reverse("practice:api-v1-courses-list")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertGreater(len(data["courses"]), 0)

    def test_course_lesson_detail_api(self):
        url = reverse("practice:api-v1-course-lesson-detail", args=["participles", "present-and-past-participles"])
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["lesson"]["slug"], "present-and-past-participles")
        self.assertGreater(len(data["lesson"]["questions"]), 0)

    def test_course_lesson_submit_api(self):
        url = reverse("practice:api-v1-course-lesson-submit", args=["participles", "present-and-past-participles"])
        payload = {
            "draft": "This is a detailed writing sample using present and past participle clauses effectively across multiple paragraphs for language testing.",
            "answers": {"question_0": "1", "question_1": "0"},
            "reviewed": True,
            "practised_aloud": True,
        }
        resp = self.client.post(url, data=json.dumps(payload), content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertIn("word_count", data)

    def test_daily_challenge_api(self):
        url = reverse("practice:api-v1-daily-challenge")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertIn("word", data["challenge"])

    def test_daily_challenge_submit_api(self):
        today = learning_day()
        ch = challenge_for_day(today)
        url = reverse("practice:api-v1-daily-challenge-submit")
        resp = self.client.post(
            url,
            data=json.dumps({"date": today.isoformat(), "answer": ch.question.correct}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertTrue(data["correct"])
        self.assertEqual(data["xp_earned"], 15)

    def test_listening_exercises_api(self):
        url = reverse("practice:api-v1-listening-exercises")
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertGreater(len(data["exercises"]), 0)

    def test_offline_sync_api(self):
        url = reverse("practice:api-v1-offline-sync")
        payload = {
            "device_id": "test_device_sync",
            "actions": [
                {
                    "type": "RECORD_SRS_REVIEW",
                    "payload": {"skill": "articles", "rating": "good"},
                }
            ],
        }
        resp = self.client.post(
            url,
            data=json.dumps(payload),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer ep_acc_test_sync_token",
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["processed_count"], 1)
