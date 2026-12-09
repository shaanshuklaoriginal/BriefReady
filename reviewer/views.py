import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import insights
from .engine import analyze
from .i18n import DEFAULT_LANG, LANG_COOKIE, LANG_COOKIE_AGE, format_datetime, normalize_lang, tr, translator
from .models import Brief
from .samples import SAMPLES

MAX_EDIT_CHARS = 20000


def _lang(request):
    return getattr(request, "lang", DEFAULT_LANG)


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _validate(request, text, limit=None):
    """Clean and check a pasted request. Returns (text, error message in the visitor's language)."""
    lang = _lang(request)
    limit = limit or settings.MAX_REQUEST_CHARS
    text = (text or "").replace("\x00", "").strip()
    if len(text) < settings.MIN_REQUEST_CHARS:
        return None, tr("Please paste a project request (at least a sentence).", lang)
    if len(text) > limit:
        return None, tr("That is too long. Please keep the request under {limit} characters.", lang, limit=limit)
    if not any(c.isalpha() for c in text):
        return None, tr("The text has no words to review. Please paste the client's request.", lang)
    return text, None


def _index_context(request, text="", error=None):
    lang = _lang(request)
    return {
        "text": text,
        "error": error,
        "samples": [{"title": tr(s["title"], lang), "text": s["text"]} for s in SAMPLES],
        "max_chars": settings.MAX_REQUEST_CHARS,
    }


def index(request):
    return render(request, "index.html", _index_context(request))


def _render_review(request, text, brief=None, progress=None, status=200):
    lang = _lang(request)
    t = translator(lang)
    result = analyze(text, lang)
    generated = {
        "brief": result["brief"],
        "checklist": result["checklist"],
        "questions": result["questions_text"],
    }
    variants = insights.question_variants(result, t)
    ready = insights.readiness(result["groups"], t)
    flags = insights.risk_flags(result["text"], t)
    ctx = {
        **result,
        "generated": generated,
        "variants": variants,
        "readiness": ready,
        "flags": flags,
        "progress": progress,
        "devanagari_note": insights.mostly_devanagari(result["text"]),
        "high_count": sum(1 for q in result["questions"] if q["priority"] == "High"),
        "original": {"text": result["text"]},
        "brief_id": brief.pk if brief else "",
        "brief_text": brief.brief_text if brief and brief.brief_text else result["brief"],
        "checklist_text": brief.checklist_text if brief and brief.checklist_text else result["checklist"],
        "questions_value": brief.questions_text if brief and brief.questions_text else result["questions_text"],
        "reply_max": settings.MAX_REQUEST_CHARS,
        "thread_max": settings.MAX_THREAD_CHARS,
    }
    return render(request, "review.html", ctx, status=status)


def review(request):
    if request.method != "POST":
        return redirect("reviewer:index")
    text, error = _validate(request, request.POST.get("request_text"), settings.MAX_REQUEST_CHARS)
    if error:
        return render(request, "index.html", _index_context(request, request.POST.get("request_text", ""), error), status=400)
    return _render_review(request, text)


@require_POST
def recheck(request):
    """The client answered: add their reply to the request and show what changed."""
    lang = _lang(request)
    t = translator(lang)
    base, error = _validate(request, request.POST.get("request_text"), settings.MAX_THREAD_CHARS)
    if error:
        return render(request, "index.html", _index_context(request, request.POST.get("request_text", ""), error), status=400)
    reply = (request.POST.get("reply_text") or "").replace("\x00", "").strip()
    if len(reply) < 3 or not any(c.isalpha() or c.isdigit() for c in reply):
        return _render_review(
            request, base, status=400,
            progress={"error": tr("Please paste the client's reply (at least a few words).", lang)},
        )
    combined = insights.add_reply(base, reply)
    if len(combined) > settings.MAX_THREAD_CHARS:
        return _render_review(
            request, base, status=400,
            progress={"error": tr("The request and reply together are too long. Please shorten the reply.", lang)},
        )
    progress = insights.compare(analyze(base, lang), analyze(combined, lang), t)
    return _render_review(request, combined, progress=progress)


@require_POST
def set_language(request):
    """Remember the chosen language in a cookie; show the same page again in that language."""
    lang = normalize_lang(request.POST.get("lang"))
    request.lang = lang
    next_url = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = "/"
    text, error = _validate(request, request.POST.get("request_text"), settings.MAX_THREAD_CHARS)
    if text and not error:
        response = _render_review(request, text)
    else:
        response = redirect(next_url)
    response.set_cookie(
        LANG_COOKIE, lang, max_age=LANG_COOKIE_AGE, samesite="Lax", secure=settings.SESSION_COOKIE_SECURE, path="/"
    )
    return response


@require_POST
def save(request):
    lang = _lang(request)
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"error": tr("Invalid data.", lang)}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({"error": tr("Invalid data.", lang)}, status=400)
    text, error = _validate(request, data.get("text"), settings.MAX_THREAD_CHARS)
    if error:
        return JsonResponse({"error": error}, status=400)
    fields = {}
    for key in ("brief", "checklist", "questions"):
        value = str(data.get(key, "")).replace("\x00", "")
        if len(value) > MAX_EDIT_CHARS:
            return JsonResponse({"error": tr("One of the edited sections is too long to save.", lang)}, status=400)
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
                {"error": tr("You have reached the limit of saved briefs. Delete an old one to save a new one.", lang)},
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
    lang = _lang(request)
    t = translator(lang)
    rows = []
    for b in Brief.objects.filter(session_key=_session_key(request)):
        result = analyze(b.original_text, lang)
        ready = insights.readiness(result["groups"], t)
        rows.append(
            {
                "brief": b,
                "counts": result["counts"],
                "score": ready["score"],
                "verdict": ready["verdict"],
                "verdict_label": ready["label"],
                "when": format_datetime(timezone.localtime(b.updated_at), lang),
            }
        )
    return render(request, "saved_list.html", {"rows": rows})


def saved_detail(request, pk):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    return _render_review(request, brief.original_text, brief)


@require_POST
def delete(request, pk):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    brief.delete()
    return redirect("reviewer:saved")


# ---- Error pages (translated, with the normal page layout) ----


def not_found(request, exception=None):
    return render(request, "error.html", {"code": 404, "kind": "not_found"}, status=404)


def server_error(request):
    return render(request, "error.html", {"code": 500, "kind": "server"}, status=500)


def csrf_failure(request, reason=""):
    return render(request, "error.html", {"code": 403, "kind": "csrf"}, status=403)
