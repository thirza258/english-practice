"""Generate original examination content with the configured AI provider.

Generated content is written to a JSON file and validated. It is never
published automatically; use --import-draft to stage it and publish it from the
content-management screens after review.
"""

from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from practice.examinations.content.generation import generate_package
from practice.examinations.content.selection import import_package


class Command(BaseCommand):
    help = "Generate an original IELTS-style content package with OpenRouter for human review."

    def add_arguments(self, parser):
        parser.add_argument(
            "--kind",
            required=True,
            choices=["reading", "listening", "writing", "speaking"],
        )
        parser.add_argument("--slug", required=True)
        parser.add_argument("--title", default="")
        parser.add_argument(
            "--difficulty",
            default="intermediate",
            choices=["beginner", "intermediate", "advanced"],
        )
        parser.add_argument("--questions", type=int, default=10)
        parser.add_argument(
            "--exam-type",
            default="academic",
            choices=["academic", "general_training"],
        )
        parser.add_argument("--output", default="")
        parser.add_argument(
            "--import-draft",
            action="store_true",
            help="Import the generated package as an unpublished draft.",
        )
        parser.add_argument(
            "--publish",
            action="store_true",
            help="With --import-draft, publish if validation passes.",
        )

    def handle(self, *args, **options):
        title = options["title"] or options["slug"].replace("-", " ").title()
        try:
            package = generate_package(
                kind=options["kind"],
                slug=options["slug"],
                title=title,
                difficulty=options["difficulty"],
                question_count=max(1, options["questions"]),
                exam_type=options["exam_type"],
            )
        except Exception as exc:
            raise CommandError(f"Generation failed: {type(exc).__name__}: {exc}") from exc

        output = Path(
            options["output"]
            or settings.DATA_DIR
            / "exam-drafts"
            / f"{options['slug']}-{options['kind']}.json"
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(package, indent=2, ensure_ascii=False), encoding="utf-8")
        self.stdout.write(self.style.SUCCESS(f"Wrote draft package to {output}"))

        validation = package.get("validation") or {}
        for warning in validation.get("warnings", []):
            self.stdout.write(self.style.WARNING(f"  warning: {warning}"))
        if not validation.get("valid"):
            for error in validation.get("errors", []):
                self.stdout.write(self.style.ERROR(f"  error: {error}"))
            raise CommandError(
                "Generated content failed validation. Review the JSON file before importing."
            )

        if options["import_draft"]:
            version, created = import_package(
                package,
                publish=bool(options["publish"]),
                notes="AI-generated content, reviewed before import.",
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Imported version {version.version_number} "
                    f"({'new' if created else 'reused'}, status={version.status})."
                )
            )
            if not options["publish"]:
                self.stdout.write(
                    "Draft only. Validate and publish it from /exams/manage/ or the admin."
                )