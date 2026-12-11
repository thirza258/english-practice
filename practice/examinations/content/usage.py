"""Content-management summaries for the staff screens."""

from __future__ import annotations

from ..models import ExamVersion
from .validators import content_usage


def version_management_rows() -> list[dict]:
    rows = []
    for version in (
        ExamVersion.objects.select_related("definition")
        .order_by("definition__title", "-version_number")[:200]
    ):
        usage = content_usage(version)
        rows.append(
            {
                "version": version,
                "definition": version.definition,
                "status": version.status,
                "checksum": version.checksum[:12],
                "validation": version.validation_report or {},
                "usage": usage,
                "published_at": version.published_at,
            }
        )
    return rows