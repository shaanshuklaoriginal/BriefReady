import json

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from django.db.models import Count

from django.views.decorators.cache import never_cache

from . import insights, scope, sharing, versions
from .engine import analyze
from .i18n import CODES, DEFAULT_LANG, LANG_COOKIE, LANG_COOKIE_AGE, LANGUAGES, format_datetime, normalize_lang, tr, translator
from .models import Brief, BriefVersion, ShareLink
from .samples import SAMPLES
from .samples_ml import SAMPLES_ML

MAX_EDIT_CHARS = 20000


def _lang(request):
    return getattr(request, "lang", DEFAULT_LANG)


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def _owned_brief_or_none(request, raw_id):
    try:
        pk = int(raw_id or 0)
    except (TypeError, ValueError):
        return None
    if not pk:
        return None
    return Brief.objects.filter(pk=pk, session_key=_session_key(request)).first()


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
        "samples": [{"title": tr(s["title"], lang), "text": s["text"]} for s in SAMPLES + SAMPLES_ML],
        "max_chars": settings.MAX_REQUEST_CHARS,
    }


def index(request):
    return render(request, "index.html", _index_context(request))


def _last_change(brief, lang, t):
    """Scope warnings caused by the newest saved version (None when there is nothing to warn about)."""
    latest = list(brief.versions.all()[:2])
    if len(latest) < 2:
        return None
    new, old = latest
    result = scope.diff(analyze(old.original_text, lang), analyze(new.original_text, lang), t)
    if not result["guard"]:
        return None
    return {"number": new.number, "previous": old.number, "count": len(result["guard"]), "high": result["high"]}


def _render_review(request, text, brief=None, progress=None, status=200, fresh=False, extra=None):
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
    flags = insights.risk_flags(result["text"], t, result["input_lang"])
    ctx = {
        **result,
        "generated": generated,
        "variants": variants,
        "readiness": ready,
        "flags": flags,
        "progress": progress,
        "lang_note": insights.language_note(result["input_lang"], t),
        "high_count": sum(1 for q in result["questions"] if q["priority"] == "High"),
        "original": {"text": result["text"]},
        "brief_id": brief.pk if brief else "",
        "brief_text": brief.brief_text if brief and brief.brief_text and not fresh else result["brief"],
        "checklist_text": brief.checklist_text if brief and brief.checklist_text and not fresh else result["checklist"],
        "questions_value": brief.questions_text if brief and brief.questions_text and not fresh else result["questions_text"],
        "version_count": brief.versions.count() if brief else 0,
        "last_change": None if fresh or not brief else _last_change(brief, lang, t),
        "reply_max": settings.MAX_REQUEST_CHARS,
        "thread_max": settings.MAX_THREAD_CHARS,
        "shares": _share_rows(request, brief, lang, t) if brief else [],
        "share_days": sharing.EXPIRY_DAYS,
        "share_default_days": sharing.DEFAULT_DAYS,
        "share_langs": [(c, n) for c, n, _ in LANGUAGES],
        "share_open_questions": len(result["questions"]),
        "share_high_questions": sum(1 for q in result["questions"] if q["priority"] == "High"),
    }
    if extra:
        ctx.update(extra)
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
    brief = _owned_brief_or_none(request, request.POST.get("brief_id"))
    reply = (request.POST.get("reply_text") or "").replace("\x00", "").strip()
    if len(reply) < 3 or not any(c.isalpha() or c.isdigit() for c in reply):
        return _render_review(
            request, base, brief=brief, status=400,
            progress={"error": tr("Please paste the client's reply (at least a few words).", lang)},
        )
    combined = insights.add_reply(base, reply)
    if len(combined) > settings.MAX_THREAD_CHARS:
        return _render_review(
            request, base, brief=brief, status=400,
            progress={"error": tr("The request and reply together are too long. Please shorten the reply.", lang)},
        )
    before, after = analyze(base, lang), analyze(combined, lang)
    progress = insights.compare(before, after, t)
    progress["scope"] = scope.diff(before, after, t)
    return _render_review(request, combined, brief=brief, progress=progress, fresh=True)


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
    source = "answers" if data.get("source") == "answers" else ""
    version, created = versions.record(brief, source)
    return JsonResponse(
        {
            "id": brief.pk, "url": reverse("reviewer:detail", args=[brief.pk]),
            "version": version.number, "created": created,
            "versions_url": reverse("reviewer:versions", args=[brief.pk]),
        }
    )


def saved_list(request):
    lang = _lang(request)
    t = translator(lang)
    rows = []
    for b in Brief.objects.filter(session_key=_session_key(request)).annotate(n_versions=Count("versions")):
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
                "versions": b.n_versions,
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


# ---- Client answer links ----


def _share_rows(request, brief, lang, t):
    """Client links of a brief with their state and answers, for the panel on the review page."""
    now = timezone.now()
    rows = []
    for link in brief.shares.prefetch_related("answers"):
        state = sharing.link_state(link, now)
        url = request.build_absolute_uri(reverse("reviewer:client", args=[link.token]))
        answers = sharing.answered_rows(link, lang)
        answered = sum(1 for a in answers if a["answer"])
        message = tr("Hi! Please answer a few quick questions about your project here:", lang) + " " + url
        rows.append(
            {
                "link": link, "state": state, "state_label": t({"active": "Active", "expired": "Expired", "revoked": "Revoked"}[state]),
                "url": url, "expires": format_datetime(timezone.localtime(link.expires_at), lang),
                "lang_name": next((n for c, n, _ in LANGUAGES if c == link.lang), "English"),
                "answers": [a for a in answers if a["answer"]], "answered": answered, "total": len(answers),
                "opened": link.opened_at is not None, "wa_message": message,
            }
        )
    return rows


def _share_brief(request, pk):
    return get_object_or_404(Brief, pk=pk, session_key=_session_key(request))


@require_POST
def share_create(request, pk):
    brief = _share_brief(request, pk)
    lang = _lang(request)
    days = _int_or_none(request.POST.get("days")) or sharing.DEFAULT_DAYS
    link_lang = request.POST.get("lang") if request.POST.get("lang") in sharing.LANGS else lang
    try:
        link, _created = sharing.create_link(brief, days, link_lang, request.POST.get("only_high") == "on")
    except sharing.ShareError as exc:
        return _render_review(request, brief.original_text, brief, status=400, extra={"share_error": tr(str(exc), lang)})
    return redirect(f"{reverse('reviewer:detail', args=[brief.pk])}?link={link.pk}#client-link")


@require_POST
def share_revoke(request, pk, link_id):
    brief = _share_brief(request, pk)
    link = get_object_or_404(ShareLink, pk=link_id, brief=brief)
    if link.revoked_at is None:
        link.revoked_at = timezone.now()
        link.save(update_fields=["revoked_at"])
    return redirect(f"{reverse('reviewer:detail', args=[brief.pk])}#client-link")


@require_POST
def share_check(request, pk, link_id):
    """Add the client's answers to the request as a reply and show what they settled."""
    brief = _share_brief(request, pk)
    link = get_object_or_404(ShareLink, pk=link_id, brief=brief)
    lang = _lang(request)
    t = translator(lang)
    combined, reply = sharing.apply_answers(brief, link, lang if lang in sharing.LANGS else None)
    if combined is None:
        message = tr("These answers are already part of the request.", lang) if reply else tr("The client has not answered yet.", lang)
        return _render_review(request, brief.original_text, brief, extra={"share_notice": message})
    if len(combined) > settings.MAX_THREAD_CHARS:
        return _render_review(
            request, brief.original_text, brief, status=400,
            progress={"error": tr("The request and reply together are too long. Please shorten the reply.", lang)},
        )
    before, after = analyze(brief.original_text, lang), analyze(combined, lang)
    progress = insights.compare(before, after, t)
    progress["scope"] = scope.diff(before, after, t)
    progress["answers"] = True
    return _render_review(request, combined, brief, progress=progress, fresh=True, extra={"source": "answers"})


def _client_lang(request, link):
    cookie = request.COOKIES.get(LANG_COOKIE)
    return cookie if cookie in CODES else link.lang


def _client_response(request, template, ctx, status=200):
    response = render(request, template, {**ctx, "client_mode": True}, status=status)
    response["Cache-Control"] = "no-store, private"
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    response["Referrer-Policy"] = "same-origin"
    return response


def client_error(request, status, kind):
    request.lang = _client_lang_or_default(request)
    return _client_response(request, "client_error.html", {"code": status, "kind": kind}, status=status)


def _client_lang_or_default(request):
    cookie = request.COOKIES.get(LANG_COOKIE)
    return cookie if cookie in CODES else getattr(request, "lang", DEFAULT_LANG)


@never_cache
def client_page(request, token):
    """The page a client opens from a link: only the open questions, no account, no other part of the site."""
    link, state = sharing.find_link(token)
    if state == "missing":
        return client_error(request, 404, "missing")
    if state in ("expired", "revoked"):
        return client_error(request, 410, state)
    lang = _client_lang(request, link)
    request.lang = lang
    error = None
    if request.method == "POST":
        posted = {q["key"]: request.POST.get("a_" + q["key"], "") for q in link.questions}
        if not any(sharing._clean_answer(v) for v in posted.values()):
            error = tr("Please answer at least one question.", lang)
        else:
            sharing.save_answers(link, posted)
            return redirect(f"{reverse('reviewer:client', args=[token])}?sent=1")
    elif link.opened_at is None:
        link.opened_at = timezone.now()
        link.save(update_fields=["opened_at"])
    rows = sharing.answered_rows(link, lang)
    if error:
        for row in rows:
            row["answer"] = sharing._clean_answer(request.POST.get("a_" + row["key"], ""))
    ctx = {
        "rows": rows, "expires": format_datetime(timezone.localtime(link.expires_at), lang), "sent": request.GET.get("sent") == "1" and not error,
        "error": error, "max_chars": sharing.MAX_ANSWER_CHARS, "token": token,
    }
    return _client_response(request, "client.html", ctx, status=400 if error else 200)


# ---- Version history ----

STATUS_RANK = {"missing": 0, "unclear": 1, "confirmed": 2}


def _int_or_none(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def version_list(request, pk):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    lang = _lang(request)
    t = translator(lang)
    all_versions = list(brief.versions.all())
    rows = []
    for v in all_versions:
        result = analyze(v.original_text, lang)
        ready = insights.readiness(result["groups"], t)
        rows.append(
            {
                "v": v, "kind_label": t(dict(BriefVersion.KINDS)[v.kind]), "score": ready["score"],
                "verdict": ready["verdict"], "counts": result["counts"],
                "when": format_datetime(timezone.localtime(v.created_at), lang),
                "is_latest": v is all_versions[0],
            }
        )
    ctx = {"brief": brief, "rows": rows, "compare": None, "choice_error": None}
    numbers = {v.number: v for v in all_versions}
    a, b = _int_or_none(request.GET.get("a")), _int_or_none(request.GET.get("b"))
    if "a" not in request.GET and "b" not in request.GET and len(all_versions) >= 2:
        a, b = all_versions[1].number, all_versions[0].number
    if "a" in request.GET or "b" in request.GET or a is not None:
        if a not in numbers or b not in numbers:
            ctx["choice_error"] = tr("Choose two versions of this brief to compare.", lang)
        elif a == b:
            ctx["choice_error"] = tr("Choose two different versions to compare.", lang)
        else:
            lo, hi = sorted((a, b))
            old, new = numbers[lo], numbers[hi]
            ra, rb = analyze(old.original_text, lang), analyze(new.original_text, lang)
            sa, sb = insights.readiness(ra["groups"], t), insights.readiness(rb["groups"], t)
            status_changes = []
            before = {g["key"]: g for g in ra["groups"]}
            for g in rb["groups"]:
                o = before[g["key"]]
                if o["status"] != g["status"]:
                    status_changes.append(
                        {"name": g["name"], "from": o["status"], "from_label": o["status_label"], "to": g["status"],
                         "to_label": g["status_label"], "better": STATUS_RANK[g["status"]] > STATUS_RANK[o["status"]]}
                    )
            ctx["compare"] = {
                "old": old, "new": new, "scope": scope.diff(ra, rb, t),
                "before_score": sa["score"], "after_score": sb["score"], "status_changes": status_changes,
                "text_changes": scope.text_changes(old.original_text, new.original_text),
                "brief_changes": scope.line_changes(old.brief_text, new.brief_text),
            }
            ctx["a"], ctx["b"] = lo, hi
    ctx["a"] = ctx.get("a", all_versions[1].number if len(all_versions) > 1 else "")
    ctx["b"] = ctx.get("b", all_versions[0].number if all_versions else "")
    return render(request, "versions.html", ctx)


@require_POST
def version_restore(request, pk, number):
    brief = get_object_or_404(Brief, pk=pk, session_key=_session_key(request))
    version = get_object_or_404(BriefVersion, brief=brief, number=number)
    versions.restore(brief, version)
    return redirect("reviewer:detail", pk=brief.pk)


# ---- Error pages (translated, with the normal page layout) ----


def not_found(request, exception=None):
    return render(request, "error.html", {"code": 404, "kind": "not_found"}, status=404)


def server_error(request):
    return render(request, "error.html", {"code": 500, "kind": "server"}, status=500)


def csrf_failure(request, reason=""):
    return render(request, "error.html", {"code": 403, "kind": "csrf"}, status=403)
