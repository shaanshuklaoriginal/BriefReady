"""Version history for saved briefs (Improvement 3).

Every Save that changes something stores a new version; a Save that changes nothing stores nothing,
so a double click or a repeated request never creates duplicates.
"""

from django.db import IntegrityError, transaction

from .models import Brief, BriefVersion

MAX_VERSIONS_PER_BRIEF = 50
FIELDS = ("original_text", "brief_text", "checklist_text", "questions_text")


def _clean(value):
    return (value or "").replace("\r\n", "\n").strip()


def same_content(version, brief):
    return all(_clean(getattr(version, f)) == _clean(getattr(brief, f)) for f in FIELDS)


def record(brief, source=""):
    """Store the brief's current content as a new version unless it equals the latest one.

    Returns (version, created). ``source`` can be "answers" when the new text came from the client's
    answer link; otherwise the kind is worked out from what changed.
    """
    for attempt in range(2):
        try:
            with transaction.atomic():
                Brief.objects.select_for_update().get(pk=brief.pk)
                latest = brief.versions.first()
                if latest and same_content(latest, brief):
                    return latest, False
                if latest is None:
                    kind = BriefVersion.KIND_SAVED
                elif _clean(latest.original_text) != _clean(brief.original_text):
                    kind = BriefVersion.KIND_ANSWERS if source == "answers" else BriefVersion.KIND_REPLY
                else:
                    kind = BriefVersion.KIND_EDITED
                if source == "restored":
                    kind = BriefVersion.KIND_RESTORED
                version = BriefVersion.objects.create(
                    brief=brief, number=(latest.number + 1) if latest else 1, kind=kind,
                    original_text=brief.original_text, brief_text=brief.brief_text,
                    checklist_text=brief.checklist_text, questions_text=brief.questions_text,
                )
                extra = list(brief.versions.values_list("pk", flat=True)[MAX_VERSIONS_PER_BRIEF:])
                if extra:
                    BriefVersion.objects.filter(pk__in=extra).delete()
                return version, True
        except IntegrityError:
            if attempt:
                raise
    raise RuntimeError("unreachable")


def restore(brief, version):
    """Make an older version the current content of the brief (stored as a new version)."""
    for f in FIELDS:
        setattr(brief, f, getattr(version, f))
    brief.save()
    return record(brief, "restored")
