"""Seed or refresh the bundled IELTS-style examination content."""

from django.core.management.base import BaseCommand

from practice.examinations.content.selection import ensure_seed_content


class Command(BaseCommand):
    help = "Import the bundled examination packages and publish new versions when content changes."

    def handle(self, *args, **options):
        result = ensure_seed_content()
        self.stdout.write(
            self.style.SUCCESS(
                f"Examination content ready: {result['created']} created, "
                f"{result['reused']} unchanged."
            )
        )
        for version in result["versions"]:
            self.stdout.write(f"  - {version}")