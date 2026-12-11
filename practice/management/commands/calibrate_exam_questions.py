"""Record observed question difficulty for published examination versions."""

from django.core.management.base import BaseCommand, CommandError

from practice.examinations.content.calibration import calibrate_version
from practice.examinations.models import ExamDefinition


class Command(BaseCommand):
    help = "Record empirical accuracy for examination questions with enough attempts."

    def add_arguments(self, parser):
        parser.add_argument("--slug", default="")
        parser.add_argument("--minimum-attempts", type=int, default=5)

    def handle(self, *args, **options):
        definitions = ExamDefinition.objects.exclude(latest_published_version=None)
        if options["slug"]:
            definitions = definitions.filter(slug=options["slug"])
        if not definitions.exists():
            raise CommandError("No published examination definitions matched.")
        for definition in definitions:
            version = definition.latest_published_version
            result = calibrate_version(
                version, minimum_attempts=max(1, options["minimum_attempts"])
            )
            self.stdout.write(
                f"{definition.slug} v{version.version_number}: "
                f"{result['calibrated']} of {result['questions']} question(s) calibrated."
            )
            for row in result["rows"][:20]:
                self.stdout.write(
                    f"  Q{row['number']} authored={row['authored']} "
                    f"accuracy={row['accuracy']:.2f} suggested={row['suggested']}"
                )