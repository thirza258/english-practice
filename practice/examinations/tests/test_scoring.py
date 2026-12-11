from __future__ import annotations

from django.test import SimpleTestCase

from ..engines import scoring


class BandConversionTests(SimpleTestCase):
    def test_listening_conversion(self):
        self.assertEqual(scoring.raw_to_band(39, 40, skill="listening"), 9.0)
        self.assertEqual(scoring.raw_to_band(35, 40, skill="listening"), 8.0)
        self.assertEqual(scoring.raw_to_band(30, 40, skill="listening"), 7.0)
        self.assertEqual(scoring.raw_to_band(23, 40, skill="listening"), 6.0)
        self.assertEqual(scoring.raw_to_band(0, 40, skill="listening"), 0.0)

    def test_academic_and_general_reading_tables_differ(self):
        academic = scoring.raw_to_band(
            34, 40, skill="reading", exam_type="academic"
        )
        general = scoring.raw_to_band(
            34, 40, skill="reading", exam_type="general_training"
        )
        self.assertEqual(academic, 7.5)
        self.assertEqual(general, 7.0)
        self.assertEqual(
            scoring.raw_to_band(15, 40, skill="reading", exam_type="academic"), 5.0
        )
        self.assertEqual(
            scoring.raw_to_band(15, 40, skill="reading", exam_type="general_training"),
            4.0,
        )

    def test_non_standard_totals_are_scaled_and_labelled_as_estimates(self):
        self.assertEqual(scoring.scaled_raw_score(5, 10), 20.0)
        self.assertEqual(
            scoring.raw_to_band(5, 10, skill="reading", exam_type="academic"), 5.5
        )

    def test_overall_band_rounding(self):
        self.assertEqual(
            scoring.overall_band(
                {"listening": 8.0, "reading": 7.5, "writing": 7.0, "speaking": 7.5}
            ),
            7.5,
        )
        self.assertEqual(
            scoring.overall_band(
                {"listening": 6.5, "reading": 6.5, "writing": 6.0, "speaking": 6.0}
            ),
            6.5,
        )
        self.assertEqual(
            scoring.overall_band(
                {"listening": 6.0, "reading": 6.5, "writing": 6.0, "speaking": 6.0}
            ),
            6.0,
        )

    def test_missing_skill_makes_overall_pending(self):
        self.assertIsNone(
            scoring.overall_band(
                {"listening": 7.0, "reading": 7.0, "writing": None, "speaking": 7.0}
            )
        )

    def test_single_skill_overall_is_that_skill(self):
        self.assertEqual(scoring.overall_band({"listening": 7.5}), 7.5)

    def test_average_criteria(self):
        self.assertEqual(scoring.average_criteria([7.0, 7.5, 7.0, 6.5]), 7.0)
        self.assertIsNone(scoring.average_criteria([None, None]))


class AnswerGradingTests(SimpleTestCase):
    def test_text_answer_normalization(self):
        question = {
            "id": 1,
            "number": 1,
            "type": "form_completion",
            "answer_spec": {
                "kind": "text",
                "accept": ["24 Ashford Road"],
                "word_limit": 3,
            },
        }
        self.assertTrue(scoring.grade_question(question, "24 ashford road")["is_correct"])
        self.assertTrue(scoring.grade_question(question, "24 ASHFORD ROAD")["is_correct"])
        self.assertFalse(scoring.grade_question(question, "Ashford Road")["is_correct"])

    def test_hyphen_and_punctuation_variants(self):
        question = {
            "id": 1,
            "number": 1,
            "answer_spec": {"kind": "text", "accept": ["two-thirds"], "word_limit": 2},
        }
        self.assertTrue(scoring.grade_question(question, "two thirds")["is_correct"])
        self.assertTrue(scoring.grade_question(question, "two-thirds.")["is_correct"])

    def test_word_limit_makes_answer_incorrect(self):
        question = {
            "id": 1,
            "number": 1,
            "answer_spec": {
                "kind": "text",
                "accept": ["bare ground here"],
                "word_limit": 2,
            },
        }
        result = scoring.grade_question(question, "bare ground here")
        self.assertFalse(result["is_correct"])
        self.assertTrue(result["over_word_limit"])

    def test_choice_accepts_label_or_text(self):
        question = {
            "id": 1,
            "number": 1,
            "options": [
                {"label": "A", "text": "A rooftop climbing wall"},
                {"label": "B", "text": "An outdoor pool"},
            ],
            "answer_spec": {"kind": "choice", "value": "A"},
        }
        self.assertTrue(scoring.grade_question(question, "A")["is_correct"])
        self.assertTrue(
            scoring.grade_question(question, "a rooftop climbing wall")["is_correct"]
        )
        self.assertFalse(scoring.grade_question(question, "B")["is_correct"])

    def test_empty_answer_is_incorrect(self):
        question = {
            "id": 1,
            "number": 1,
            "answer_spec": {"kind": "text", "accept": ["free"], "word_limit": 1},
        }
        self.assertFalse(scoring.grade_question(question, "")["is_correct"])
        self.assertFalse(scoring.grade_question(question, None)["is_correct"])

    def test_grade_objective_section_counts_points(self):
        section = {
            "groups": [
                {
                    "questions": [
                        {
                            "id": 11,
                            "number": 1,
                            "type": "short_answer",
                            "answer_spec": {"kind": "text", "accept": ["yes"], "word_limit": 1},
                            "points": 1,
                        },
                        {
                            "id": 12,
                            "number": 2,
                            "type": "short_answer",
                            "answer_spec": {"kind": "text", "accept": ["no"], "word_limit": 1},
                            "points": 1,
                        },
                    ]
                }
            ]
        }
        result = scoring.grade_objective_section(section, {"11": {"text": "yes"}})
        self.assertEqual(result["raw_score"], 1)
        self.assertEqual(result["total"], 2)
        self.assertFalse(result["details"][1]["answered"])