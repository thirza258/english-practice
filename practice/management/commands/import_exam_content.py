"""Import and validate an examination content package from JSON."""

from __future__ import annotations

import json

from django.core.management.base import BaseCommand, CommandError

from practice.examinations.content.selection import import_package
from practice.examinations.content.validators import validate_package


class Command(BaseCommand):
    help = "Validate and import an examination content package from a JSON file."

    def add_arguments(self, parser):
        parser.add_argument("file", help="Path to the JSON content package.")
        parser.add_argument(
            "--draft",
            action="store_true",
            help="Import as a draft without publishing.",
        )

    def handle(self, *args, **options):
        try:
            with open(options["file"], encoding="utf-8") as handle:
                package = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise CommandError(f"Could not read the package: {exc}") from exc

        report = validate_package(package)
        if not report["valid"]:
            raise CommandError(
                "Validation failed:\n" + "\n".join(f"- {item}" for item in report["errors"])
            )
        version, created = import_package(package, publish=not options["draft"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Imported {package.get('slug')} version {version.version_number} "
                f"({'new' if created else 'reused'}, status={version.status})."
            )
        )
        for warning in report.get("warnings", []):
            self.stdout.write(self.style.WARNING(f"  warning: {warning}"))