import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .engine import analyze
from .models import Brief
from .samples import SAMPLES

MAX_EDIT_CHARS = 20000


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _validate(text):
    text = (text or "").replace("\x00", "").strip()
    if len(text) < settings.MIN_REQUEST_CHARS:
        return None, "Please paste a project request (at least a sentence)."
    if len(text) > settings.MAX_REQUEST_CHARS:
        return None, f"That is too long. Please keep the request under {settings.MAX_REQUEST_CHARS} characters."
    if not any(c.isalpha() for c in text):
        return None, "The text has no words to review. Please paste the client's request."
    return text, None


def _index_context(text="", error=None):
    return {
        "text": text,
        "error": error,
        "samples": [{"title": s["title"], "text": s["text"]} for s in SAMPLES],
        "max_chars": settings.MAX_REQUEST_CHARS,
    }


def index(request):
    return render(request, "index.html", _index_context())


def _render_review(request, text, brief=None):
    result = analyze(text)
    generated = {
        "brief": result["brief"],
        "checklist": result["checklist"],
        "questions": result["questions_text"],
    }
    ctx = {
        **result,
        "generated": generated,
        "original": {"text": result["text"]},
        "brief_id": brief.pk if brief else "",
        "brief_text": brief.brief_text if brief and brief.brief_text else result["brief"],
        "checklist_text": brief.checklist_text if brief and brief.checklist_text else result["checklist"],
        "questions_value": brief.questions_text if brief and brief.questions_text else result["questions_text"],
    }
    return render(request, "review.html", ctx)


def review(request):
    if request.method != "POST":
        return redirect("reviewer:index")
    text, error = _validate(request.POST.get("request_text"))
    if error:
        return render(request, "index.html", _index_context(request.POST.get("request_text", ""), error), status=400)
    return _render_review(request, text)


@require_POST
def save(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": "Invalid data."}, status=400)
    text, error = _validate(data.get("text"))
    if error:
        return JsonResponse({"error": error}, status=400)
    fields = {}
    for key in ("brief", "checklist", "questions"):
        value = str(data.get(key, "")).replace("\x00", "")
        if len(value) > MAX_EDIT_CHARS:
            return JsonResponse({"error": "One of the edited sections is too long to save."}, status=400)
        fields[key] = value
    session_key = _session_key(request)
    first_line = text.splitlines()[0] if text.splitlines() else text
    title = (first_line[:77] + "...") if len(first_line) > 80 else first_line
    brief = None
    try:
        brief_id = int(data.get("id") or 0)
    except (TypeError, ValueError):
        brief_id = 0
    if brief_id:
        brief = Brief.objects.filter(pk=brief_id, session_key=session_key).first()
    if brief is None:
        # Anonymous visitors can create briefs, so cap how many one session may hold.
        if Brief.objects.filter(session_key=session_key).count() >= settings.MAX_SAVED_BRIEFS_PER_SESSION:
            return JsonResponse(
                {"error": "You have reached the limit of saved briefs. Delete an old one to save a new one."},
                status=400,
            )
        brief = Brief(session_key=session_key)
    brief.title = title
    brief.original_text = text
    brief.brief_text = fields["brief"]
    brief.checklist_text = fields["checklist"]
    brief.questions_text = fields["questions"]
    brief.save()
    return JsonResponse({"id": brief.pk, "url": reverse("reviewer:detail", args=[brief.pk])})


def saved_list(request):
    briefs = Brief.objects.filter(session_key=_session_key(request))
    return render(request, "saved_list.html", {"briefs": briefs})


def saved_detail(request, pk):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    return _render_review(request, brief.original_text, brief)


@require_POST
def delete(request, pk):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    brief.delete()
    return redirect("reviewer:saved")
