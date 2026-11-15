"""Unit tests for Learner Model, Adaptive Engine, Contrastive Pairs, SRS, Speaking, and API v1."""

from __future__ import annotations

import json
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from .adaptive import select_adaptive_blueprints
from .contrastive import explain_incorrect_answer
from .diagnostic import build_diagnostic_package, evaluate_diagnostic_results
from .learner_model import (
    canonical_skill,
    mastery_to_cefr_and_ielts,
    update_mastery_probability,
)
from .learning_plan import generate_learning_plan
from .models import (
    LearnerEvidenceLog,
    LearnerProfile,
    QuestionBankQuestion,
    QuestionTelemetry,
    SpeakingSubmission,
)
from .speaking import analyze_speaking
from .srs import compute_next_srs_state, is_due
from .vocab_engine import evaluate_learner_sentence, get_contextual_vocabulary


class LearnerProficiencyModelTests(TestCase):
    def test_bayesian_mastery_update_on_correct_and_incorrect(self) -> None:
        prior = 0.50
        # Correct answer should raise belief in mastery
        post_correct = update_mastery_probability(prior, is_correct=True)
        self.assertGreater(post_correct, prior)
        self.assertGreaterEqual(post_correct, 0.70)

        # Incorrect answer should lower belief in mastery
        post_incorrect = update_mastery_probability(prior, is_correct=False)
        self.assertLess(post_incorrect, prior)
        self.assertLessEqual(post_incorrect, 0.30)

    def test_cefr_and_ielts_mapping(self) -> None:
        low_mastery = {"articles": 0.20, "verb_tenses": 0.25}
        low_res = mastery_to_cefr_and_ielts(low_mastery)
        self.assertIn(low_res["cefr_level"], ["A1", "A2", "B1"])

        high_mastery = {"articles": 0.88, "verb_tenses": 0.92, "conditionals": 0.90}
        high_res = mastery_to_cefr_and_ielts(high_mastery)
        self.assertIn(high_res["cefr_level"], ["C1", "C2"])
        self.assertGreaterEqual(high_res["ielts_overall"], 7.5)

    def test_learner_profile_persistence_and_evidence_logging(self) -> None:
        profile = LearnerProfile.get_or_create_for_session("test-session-123")
        self.assertIn("articles", profile.grammar_mastery)

        # Record correct answer for articles
        res = profile.record_evidence(
            skill="articles",
            is_correct=True,
            subcategory="a_an",
            selected_answer="A",
            correct_answer="A",
            context_summary="The student bought a book.",
        )
        self.assertTrue(res["is_correct"])
        self.assertGreater(profile.grammar_mastery["articles"], 0.50)

        # Check evidence log creation
        logs = LearnerEvidenceLog.objects.filter(profile=profile)
        self.assertEqual(logs.count(), 1)
        self.assertEqual(logs.first().skill, "articles")


class SpacedRepetitionTests(TestCase):
    def test_srs_intervals_and_lapse_handling(self) -> None:
        # First good recall -> interval 1 day
        state_1 = compute_next_srs_state(None, "good")
        self.assertEqual(state_1["interval_days"], 1)
        self.assertEqual(state_1["repetitions"], 1)

        # Second good recall -> interval 3 days
        state_2 = compute_next_srs_state(state_1, "good")
        self.assertEqual(state_2["interval_days"], 3)
        self.assertEqual(state_2["repetitions"], 2)

        # Lapse / Again -> resets interval to 1
        state_lapse = compute_next_srs_state(state_2, "again")
        self.assertEqual(state_lapse["interval_days"], 1)
        self.assertEqual(state_lapse["repetitions"], 0)
        self.assertEqual(state_lapse["lapses"], 1)


class ContrastiveMisconceptionTests(TestCase):
    def test_past_perfect_contrastive_explanation(self) -> None:
        result = explain_incorrect_answer(
            question="Yesterday I [_____] to the library.",
            selected_answer="had gone",
            correct_answer="went",
            topic="verb_tenses",
        )
        self.assertIn("Yesterday I had gone", result["incorrect_sentence"])
        self.assertIn("Yesterday I went", result["correct_sentence"])
        self.assertIn("past perfect", result["why"].lower())
        self.assertIsNotNone(result["follow_up"])

    def test_mitigate_against_collocation_contrastive(self) -> None:
        result = explain_incorrect_answer(
            question="The city took measures to [_____] flood risk.",
            selected_answer="mitigate against",
            correct_answer="mitigate",
            topic="prepositions",
        )
        self.assertIn("mitigate against", result["incorrect_sentence"].lower())
        self.assertIn("mitigate", result["correct_sentence"].lower())


class AdaptiveEngineTests(TestCase):
    def test_select_adaptive_blueprints_prioritizes_weak_skills(self) -> None:
        QuestionBankQuestion.seed_from_static_bank()

        mastery = {
            "relative_clauses": 0.15,
            "prepositions": 0.20,
            "conditionals": 0.95,
            "participles": 0.95,
        }
        selected = select_adaptive_blueprints(
            count=6,
            grammar_mastery=mastery,
            due_skills=["relative_clauses"],
        )
        self.assertEqual(len(selected), 6)
        topics = [canonical_skill(bp.topic) for bp in selected]
        # Relative clauses or prepositions should appear prominently
        self.assertTrue("relative_clauses" in topics or "prepositions" in topics)


class ContextualVocabularyTests(TestCase):
    def test_vocabulary_sentence_evaluator(self) -> None:
        cards = get_contextual_vocabulary(limit=5)
        self.assertGreaterEqual(len(cards), 3)

        # Valid sentence with collocation
        valid = evaluate_learner_sentence("mitigate", "New policies help mitigate climate change across the continent.")
        self.assertTrue(valid["valid"])
        self.assertIsNotNone(valid["collocation_used"])

        # Sentence with common mistake
        mistake = evaluate_learner_sentence("mitigate", "The council voted to mitigate against traffic congestion.")
        self.assertFalse(mistake["valid"])
        self.assertIn("common_mistake", mistake)


class SpeakingAssessmentTests(TestCase):
    def test_speaking_metrics_calculation(self) -> None:
        sample_transcript = (
            "Well, in my hometown, the municipal council recently launched an environmental recycling program. "
            "Although some residents were hesitant at first, because it required sorting waste into four bins, "
            "it has substantially reduced landfill pollution. I believe this initiative is remarkably effective."
        )
        res = analyze_speaking(sample_transcript, duration_seconds=60.0, part=2)
        self.assertGreater(res["words_per_minute"], 30)
        self.assertIn("fluency", res["bands"])
        self.assertIn("lexical_resource", res["bands"])
        self.assertIn("grammatical_range", res["bands"])
        self.assertIn("pronunciation", res["bands"])
        self.assertGreaterEqual(res["overall_band"], 5.5)


class DiagnosticAndPlanTests(TestCase):
    def test_diagnostic_package_and_scoring(self) -> None:
        pkg = build_diagnostic_package()
        self.assertIn("grammar_items", pkg)
        self.assertIn("writing_task", pkg)

        answers = {"diag_gram_1": "C", "diag_gram_2": "B"}
        eval_res = evaluate_diagnostic_results(answers)
        self.assertIn("cefr_level", eval_res)
        self.assertIn("ielts_overall", eval_res)
        self.assertIn("priorities", eval_res)

    def test_learning_plan_generation(self) -> None:
        plan = generate_learning_plan(current_band=6.5, target_band=8.0, days_to_exam=90)
        self.assertEqual(plan["band_gap"], 1.5)
        self.assertGreaterEqual(len(plan["weekly_schedule"]), 5)
        self.assertGreaterEqual(len(plan["milestones"]), 3)


class APIv1Tests(TestCase):
    def test_api_v1_learner_profile(self) -> None:
        url = reverse("practice:api-v1-learner-profile")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["ok"])
        self.assertIn("profile", data)
        self.assertIn("cefr_level", data["profile"])

    def test_api_v1_diagnostic_flow(self) -> None:
        url = reverse("practice:api-v1-diagnostic")
        get_res = self.client.get(url)
        self.assertEqual(get_res.status_code, 200)

        post_res = self.client.post(
            url,
            data=json.dumps({"grammar_answers": {"diag_gram_1": "C"}}),
            content_type="application/json",
        )
        self.assertEqual(post_res.status_code, 200)
        self.assertTrue(post_res.json()["ok"])

    def test_api_v1_tutor_chat(self) -> None:
        url = reverse("practice:api-v1-tutor-chat")
        with mock.patch("practice.tutor.chat_completion_with_fallback") as mock_ai:
            mock_resp = mock.MagicMock()
            mock_resp.choices = [mock.MagicMock()]
            mock_resp.choices[0].message.content = "Here is an explanation of present perfect."
            mock_ai.return_value = (mock_resp, "openrouter/free")

            response = self.client.post(
                url,
                data=json.dumps({"message": "Explain when to use present perfect"}),
                content_type="application/json",
            )
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertTrue(data["ok"])
            self.assertIn("present perfect", data["reply"])
