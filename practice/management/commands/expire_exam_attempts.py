"""Finalise examination sections and attempts whose server deadline has passed."""

from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from practice.examinations.models import ExamAttempt
from practice.examinations.services.submission import expire_overdue


class Command(BaseCommand):
    help = "Submit expired sections and finalise expired examination attempts."

    def add_arguments(self, parser):
        parser.add_argument(
            "--limit",
            type=int,
            default=500,
            help="Maximum open attempts to inspect in this run.",
        )

    def handle(self, *args, **options):
        now = timezone.now()
        attempts = (
            ExamAttempt.objects.filter(status="in_progress")
            .filter(
                Q(deadline_at__lte=now)
                | Q(
                    section_attempts__deadline_at__lte=now,
                    section_attempts__status="in_progress",
                )
            )
            .distinct()
            .order_by("started_at")[: max(1, options["limit"])]
        )
        touched = 0
        for attempt in attempts:
            before = attempt.status
            expire_overdue(attempt)
            attempt.refresh_from_db()
            if attempt.status != before or attempt.section_attempts.filter(
                status="expired"
            ).exists():
                touched += 1
        self.stdout.write(
            self.style.SUCCESS(
                f"Inspected {len(attempts)} open attempt(s); updated {touched}."
            )
        )