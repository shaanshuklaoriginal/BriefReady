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
