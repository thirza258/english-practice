from __future__ import annotations

import copy

from django.core.exceptions import ValidationError
from django.test import TestCase

from ..content.listening import listening_section
from ..content.packages import COMMON_DEFINITION_FIELDS
from ..content.selection import import_package, ensure_seed_content
from ..content.validators import validate_package
from ..content.versioning import package_checksum
from ..models import (
    ExamDefinition,
    ExamQuestion,
    ExamSection,
    ExamVersion,
)
from .helpers import seed_content


def minimal_package(slug: str = "mini-listening") -> dict:
    section = copy.deepcopy(listening_section())
    group = section["groups"][0]
    group["questions"] = group["questions"][:2]
    for index, question in enumerate(group["questions"], start=1):
        question["number"] = index
    section["groups"] = [group]
    section["duration_minutes"] = 5
    return {
        "slug": slug,
        "title": "Mini Listening Examination",
        "description": "A small package used by tests.",
        "exam_type": "single_skill",
        "skill": "listening",
        "skills": ["listening"],
        "section_config": [
            {"skill": "listening", "key": "listening", "duration_minutes": 5, "question_count": 2}
        ],
        **COMMON_DEFINITION_FIELDS,
        "sections": [section],
    }


class SeedContentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        seed_content()

    def test_all_bundled_definitions_are_published(self):
        slugs = set(
            ExamDefinition.objects.exclude(slug="custom-exam").values_list(
                "slug", flat=True
            )
        )
        self.assertEqual(
            slugs,
            {
                "ielts-academic-full",
                "ielts-general-full",
                "ielts-diagnostic",
                "ielts-listening-exam",
                "ielts-academic-reading-exam",
                "ielts-general-reading-exam",
                "ielts-academic-writing-exam",
                "ielts-general-writing-exam",
                "ielts-speaking-exam",
            },
        )
        for definition in ExamDefinition.objects.exclude(slug="custom-exam"):
            self.assertIsNotNone(definition.latest_published_version)
            self.assertEqual(definition.latest_published_version.status, "published")

    def test_full_exams_have_authentic_question_counts(self):
        academic = ExamDefinition.objects.get(slug="ielts-academic-full")
        sections = {
            section["key"]: section
            for section in academic.latest_published_version.content_snapshot["sections"]
        }
        listening_questions = sum(
            len(group["questions"]) for group in sections["listening"]["groups"]
        )
        reading_questions = sum(
            len(group["questions"])
            for passage in sections["reading"]["passages"]
            for group in passage["groups"]
        )
        self.assertEqual(listening_questions, 40)
        self.assertEqual(reading_questions, 40)
        self.assertEqual(len(sections["writing"]["content"]["tasks"]), 2)
        self.assertEqual(len(sections["speaking"]["content"]["parts"]), 3)

    def test_general_training_uses_different_reading_content(self):
        academic = ExamDefinition.objects.get(slug="ielts-academic-full")
        general = ExamDefinition.objects.get(slug="ielts-general-full")
        academic_reading = next(
            section
            for section in academic.latest_published_version.content_snapshot["sections"]
            if section["key"] == "reading"
        )
        general_reading = next(
            section
            for section in general.latest_published_version.content_snapshot["sections"]
            if section["key"] == "reading"
        )
        self.assertNotEqual(
            academic_reading["passages"][0]["body"],
            general_reading["passages"][0]["body"],
        )

    def test_seeding_is_idempotent(self):
        before = ExamVersion.objects.count()
        result = ensure_seed_content()
        self.assertEqual(result["created"], 0)
        self.assertEqual(result["reused"], 9)
        self.assertEqual(ExamVersion.objects.count(), before)

    def test_published_sections_are_immutable(self):
        section = ExamSection.objects.filter(
            version__status="published"
        ).first()
        section.instructions = "Changed after publication"
        with self.assertRaises(ValidationError):
            section.save()

    def test_published_questions_are_immutable(self):
        question = ExamQuestion.objects.filter(
            group__section__version__status="published"
        ).first()
        question.prompt = "Changed after publication"
        with self.assertRaises(ValidationError):
            question.save()

    def test_new_sections_cannot_be_added_to_published_versions(self):
        published = ExamVersion.objects.filter(status="published").first()
        with self.assertRaises(ValidationError):
            ExamSection.objects.create(
                version=published,
                key="extra",
                skill="listening",
                title="Extra",
                duration_minutes=5,
            )

    def test_published_snapshot_checksum_matches(self):
        version = ExamVersion.objects.filter(status="published").first()
        self.assertEqual(version.checksum, version.content_snapshot["checksum"])
        self.assertEqual(len(version.checksum), 64)


class ContentValidationTests(TestCase):
    def test_valid_minimal_package(self):
        report = validate_package(minimal_package())
        self.assertTrue(report["valid"], report["errors"])

    def test_missing_answer_key_is_invalid(self):
        package = minimal_package()
        package["sections"][0]["groups"][0]["questions"][0]["answer"] = {
            "kind": "text",
            "accept": [],
        }
        report = validate_package(package)
        self.assertFalse(report["valid"])
        self.assertTrue(any("accepted answer" in error for error in report["errors"]))

    def test_duplicate_question_numbers_are_invalid(self):
        package = minimal_package()
        package["sections"][0]["groups"][0]["questions"][1]["number"] = 1
        report = validate_package(package)
        self.assertFalse(report["valid"])

    def test_unsupported_question_type_is_invalid(self):
        package = minimal_package()
        package["sections"][0]["groups"][0]["questions"][0]["type"] = "telepathy"
        report = validate_package(package)
        self.assertFalse(report["valid"])
        self.assertTrue(any("unsupported question type" in error for error in report["errors"]))

    def test_choice_answer_must_exist_in_options(self):
        package = minimal_package()
        question = package["sections"][0]["groups"][0]["questions"][1]
        question["type"] = "multiple_choice"
        question["options"] = [{"label": "A", "text": "One"}, {"label": "B", "text": "Two"}]
        question["answer"] = {"kind": "choice", "value": "C"}
        report = validate_package(package)
        self.assertFalse(report["valid"])

    def test_duplicate_prompts_are_reported_as_warnings(self):
        package = minimal_package()
        first, second = package["sections"][0]["groups"][0]["questions"]
        second["prompt"] = first["prompt"]
        report = validate_package(package)
        self.assertTrue(report["valid"])
        self.assertTrue(any("repeated question" in warning for warning in report["warnings"]))

    def test_listening_group_requires_transcript(self):
        package = minimal_package()
        package["sections"][0]["groups"][0]["content"]["transcript"] = ""
        report = validate_package(package)
        self.assertFalse(report["valid"])

    def test_checksum_changes_when_content_changes(self):
        package = minimal_package()
        before = package_checksum(package)
        package["sections"][0]["groups"][0]["questions"][0]["prompt"] = "Changed prompt"
        self.assertNotEqual(before, package_checksum(package))


class ContentImportTests(TestCase):
    def test_import_publishes_and_is_idempotent(self):
        package = minimal_package("import-test")
        version, created = import_package(package)
        self.assertTrue(created)
        self.assertEqual(version.status, "published")
        self.assertEqual(
            version.definition.latest_published_version_id,
            version.pk,
        )
        snapshot = version.content_snapshot
        self.assertEqual(len(snapshot["sections"]), 1)

        same_version, created_again = import_package(package)
        self.assertFalse(created_again)
        self.assertEqual(same_version.pk, version.pk)

    def test_changed_package_creates_a_new_version(self):
        package = minimal_package("version-test")
        first, _ = import_package(package)
        package["sections"][0]["groups"][0]["questions"][0]["prompt"] = "A changed prompt"
        second, created = import_package(package)
        self.assertTrue(created)
        self.assertEqual(second.version_number, first.version_number + 1)
        self.assertNotEqual(second.pk, first.pk)
        self.assertEqual(first.status, "published")

    def test_invalid_package_is_rejected_before_database_import(self):
        package = minimal_package("invalid-test")
        package["sections"][0]["groups"][0]["questions"][0]["answer"] = {
            "kind": "text",
            "accept": [],
        }
        with self.assertRaises(ValueError):
            import_package(package)
        self.assertFalse(
            ExamDefinition.objects.filter(slug="invalid-test").exists()
        )

class AiGenerationSchemaTests(TestCase):
    def test_reading_generation_builds_a_valid_package(self):
        from unittest import mock

        from ..content.generation import generate_reading_package

        payload = {
            "passage": {
                "title": "A Test Passage",
                "body": "A. This is an original test passage with enough detail to answer the question.",
            },
            "groups": [
                {
                    "title": "Questions 1",
                    "instructions": "Choose the correct letter.",
                    "question_type": "multiple_choice",
                    "skill_tag": "reading_multiple_choice",
                    "difficulty": "intermediate",
                    "content": {},
                    "questions": [
                        {
                            "type": "multiple_choice",
                            "prompt": "What is the passage about?",
                            "options": [
                                {"label": "A", "text": "A test passage"},
                                {"label": "B", "text": "A weather report"},
                            ],
                            "answer": {"kind": "choice", "value": "A"},
                            "explanation": "The passage describes itself as an original test passage.",
                            "skill_tag": "reading_multiple_choice",
                            "difficulty": "intermediate",
                        }
                    ],
                }
            ],
        }
        with mock.patch(
            "practice.examinations.content.generation._chat", return_value=payload
        ):
            package = generate_reading_package(
                slug="generated-reading-set",
                title="Generated Reading Set",
                difficulty="intermediate",
                question_count=1,
                exam_type="academic",
            )
        self.assertTrue(package["validation"]["valid"], package["validation"])
        self.assertEqual(package["sections"][0]["passages"][0]["title"], "A Test Passage")
        self.assertEqual(
            package["sections"][0]["passages"][0]["groups"][0]["questions"][0]["number"],
            1,
        )
        self.assertTrue(package["generation_metadata"]["review_required"])
