from django.db import models


class Brief(models.Model):
    """A saved review. Tied to a browser session, no login needed."""

    session_key = models.CharField(max_length=40, db_index=True)
    title = models.CharField(max_length=80)
    original_text = models.TextField()
    brief_text = models.TextField(blank=True)
    checklist_text = models.TextField(blank=True)
    questions_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class BriefVersion(models.Model):
    """One saved state of a brief. A new version is stored whenever a Save changes anything."""

    KIND_SAVED = "saved"
    KIND_REPLY = "reply"
    KIND_ANSWERS = "answers"
    KIND_EDITED = "edited"
    KIND_RESTORED = "restored"
    KINDS = [
        (KIND_SAVED, "Saved"),
        (KIND_REPLY, "Client reply added"),
        (KIND_ANSWERS, "Link answers added"),
        (KIND_EDITED, "Edited"),
        (KIND_RESTORED, "Restored"),
    ]

    brief = models.ForeignKey(Brief, on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    kind = models.CharField(max_length=12, choices=KINDS, default=KIND_SAVED)
    original_text = models.TextField()
    brief_text = models.TextField(blank=True)
    checklist_text = models.TextField(blank=True)
    questions_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["brief", "number"], name="uniq_brief_version_number")]

    def __str__(self):
        return f"{self.brief_id} v{self.number}"


class ShareLink(models.Model):
    """A private link that lets a client answer the open questions of a brief without an account."""

    brief = models.ForeignKey(Brief, on_delete=models.CASCADE, related_name="shares")
    token = models.CharField(max_length=64, unique=True)
    lang = models.CharField(max_length=2, default="en")
    # The questions as they were when the link was made, in all three languages:
    # [{"key": "deadline", "priority": "High", "name": {"en": ..., "hi": ..., "mr": ...}, "text": {...}}]
    questions = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"link {self.pk} for brief {self.brief_id}"


class ClientAnswer(models.Model):
    """One answer a client typed on a client link (one per question)."""

    share = models.ForeignKey(ShareLink, on_delete=models.CASCADE, related_name="answers")
    group_key = models.CharField(max_length=20)
    answer = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]
        constraints = [models.UniqueConstraint(fields=["share", "group_key"], name="uniq_answer_per_question")]

    def __str__(self):
        return f"{self.share_id}:{self.group_key}"
