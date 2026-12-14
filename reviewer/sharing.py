"""Private client answer links (Improvement 2).

A freelancer turns the open questions of a saved brief into a link. The client opens it without an
account, sees only those questions and types answers. The answers are shown to the freelancer, and
"check the answers" adds them to the request as a client reply, so the normal review shows what they settled.
"""

import re
import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from . import insights
from .engine import analyze
from .models import Brief, ClientAnswer, ShareLink

LANGS = ("en", "hi", "mr")
EXPIRY_DAYS = (1, 3, 7, 14, 30)
DEFAULT_DAYS = 7
MAX_ACTIVE_LINKS_PER_BRIEF = 5
MAX_ANSWER_CHARS = 1000

# Short labels used when the answers are written into the thread as a client reply.
LABELS = {
    "en": {"deliverable": "Project", "features": "Features", "pages": "Pages", "deadline": "Deadline", "done": "Done when",
           "content": "Content", "budget": "Budget", "platform": "Platform", "design": "Design", "revisions": "Changes",
           "decision": "Final approval"},
    "hi": {"deliverable": "प्रोजेक्ट", "features": "फीचर्स", "pages": "पेज", "deadline": "डेडलाइन", "done": "काम पूरा कब माना जाए",
           "content": "कंटेंट", "budget": "बजट", "platform": "प्लेटफ़ॉर्म", "design": "डिज़ाइन", "revisions": "बदलाव",
           "decision": "फाइनल अप्रूवल"},
    "mr": {"deliverable": "प्रोजेक्ट", "features": "फीचर्स", "pages": "पाने", "deadline": "डेडलाइन", "done": "काम पूर्ण कधी",
           "content": "कंटेंट", "budget": "बजेट", "platform": "प्लॅटफॉर्म", "design": "डिझाइन", "revisions": "बदल",
           "decision": "अंतिम मंजुरी"},
}
# A bare number as the answer needs its unit so the review can read it ("3" -> "3 pages").
UNITS = {
    "pages": {"en": "{n} pages", "hi": "{n} पेज", "mr": "{n} पाने"},
    "revisions": {"en": "{n} rounds of changes", "hi": "{n} बार बदलाव", "mr": "{n} वेळा बदल"},
}

REVISION_WORD = {"en": "of changes", "hi": "बदलाव", "mr": "बदल"}

# One-tap answers. Every phrase here is checked by the test suite: added to a request that lacked the
# point, the review must mark it Confirmed in all three languages.
CHIPS = {
    "content": [
        {"en": "I will send the text and photos.", "hi": "फोटो और टेक्स्ट मैं भेज दूँगा।", "mr": "फोटो आणि मजकूर मी देईन."},
    ],
    "revisions": [
        {"en": "2 rounds of changes are included.", "hi": "2 बार बदलाव शामिल हैं।", "mr": "२ वेळा बदल समाविष्ट आहेत."},
        {"en": "3 rounds of changes are included.", "hi": "3 बार बदलाव शामिल हैं।", "mr": "३ वेळा बदल समाविष्ट आहेत."},
    ],
    "decision": [
        {"en": "I will give the final approval myself.", "hi": "फाइनल अप्रूवल मैं खुद दूँगा।", "mr": "अंतिम मंजुरी मी स्वतः देईन."},
        {"en": "My manager will give the final approval.", "hi": "हमारे मैनेजर फाइनल अप्रूवल देंगे।", "mr": "आमचे व्यवस्थापक अंतिम मंजुरी देतील."},
    ],
    "done": [
        {"en": "The work is done when I approve the final version in writing.",
         "hi": "काम तब पूरा माना जाएगा जब मैं फाइनल वर्ज़न लिखित में मंज़ूर कर दूँगा।",
         "mr": "काम तेव्हा पूर्ण मानले जाईल जेव्हा मी अंतिम आवृत्ती लेखी मंजूर करेन."},
    ],
    "design": [
        {"en": "We have a logo and brand colours. I will send them.",
         "hi": "हमारे पास लोगो और ब्रांड के रंग हैं, मैं भेज दूँगा।",
         "mr": "आमच्याकडे लोगो आणि ब्रँडचे रंग आहेत, मी पाठवतो."},
    ],
}


def _clean_answer(value):
    value = (value or "").replace("\x00", "").replace("\r\n", "\n").strip()
    return re.sub(r"\n{3,}", "\n\n", value)[:MAX_ANSWER_CHARS]


def snapshot_questions(text, only_high=False):
    """The open questions of a request in all three languages, so the client can switch language."""
    per_lang = {lang: analyze(text, lang)["questions"] for lang in LANGS}
    out = []
    for i, q in enumerate(per_lang["en"]):
        if only_high and q["priority"] != "High":
            continue
        out.append(
            {
                "key": q["key"], "priority": q["priority"],
                "name": {lang: per_lang[lang][i]["category"] for lang in LANGS},
                "text": {lang: per_lang[lang][i]["text"] for lang in LANGS},
            }
        )
    return out


ERR_NO_QUESTIONS = "There are no open questions to send. Every key point is already confirmed."
ERR_TOO_MANY = "This brief already has the maximum number of active client links. Revoke one first."
STATE_LABELS = ["Active", "Expired", "Revoked"]


class ShareError(Exception):
    """A problem the freelancer can fix; the message is an English string that views translate."""


def create_link(brief, days=DEFAULT_DAYS, lang="en", only_high=False):
    """Make (or reuse) a client link for the brief's current request. Returns (link, created)."""
    if days not in EXPIRY_DAYS:
        days = DEFAULT_DAYS
    if lang not in LANGS:
        lang = "en"
    questions = snapshot_questions(brief.original_text, only_high)
    if not questions:
        raise ShareError(ERR_NO_QUESTIONS)
    now = timezone.now()
    keys = [q["key"] for q in questions]
    with transaction.atomic():
        Brief.objects.select_for_update().get(pk=brief.pk)
        active = [s for s in brief.shares.all() if is_active(s, now)]
        for s in active:
            if [q["key"] for q in s.questions] == keys and s.lang == lang:
                return s, False
        if len(active) >= MAX_ACTIVE_LINKS_PER_BRIEF:
            raise ShareError(ERR_TOO_MANY)
        link = ShareLink.objects.create(
            brief=brief, token=secrets.token_urlsafe(24), lang=lang, questions=questions, expires_at=now + timedelta(days=days)
        )
    return link, True


def is_active(link, now=None):
    now = now or timezone.now()
    return link.revoked_at is None and link.expires_at > now


def link_state(link, now=None):
    now = now or timezone.now()
    if link.revoked_at is not None:
        return "revoked"
    if link.expires_at <= now:
        return "expired"
    return "active"


def find_link(token):
    """Return (link, state) for a token from a URL; link is None when the token is unknown."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{20,64}", token or ""):
        return None, "missing"
    link = ShareLink.objects.select_related("brief").filter(token=token).first()
    if link is None:
        return None, "missing"
    return link, link_state(link)


def save_answers(link, posted):
    """Store the client's answers. ``posted`` maps question key to text; a blank text removes that answer.

    Returns the number of answers now stored. Safe to call twice with the same data."""
    valid = {q["key"] for q in link.questions}
    with transaction.atomic():
        for key, raw in posted.items():
            if key not in valid:
                continue
            answer = _clean_answer(raw)
            if not answer:
                ClientAnswer.objects.filter(share=link, group_key=key).delete()
                continue
            try:
                ClientAnswer.objects.update_or_create(share=link, group_key=key, defaults={"answer": answer})
            except IntegrityError:
                ClientAnswer.objects.filter(share=link, group_key=key).update(answer=answer)
    return link.answers.count()


def answered_rows(link, lang="en"):
    """Questions with their answers, in the order of the link, for display."""
    answers = {a.group_key: a for a in link.answers.all()}
    rows = []
    for q in link.questions:
        a = answers.get(q["key"])
        rows.append(
            {
                "key": q["key"], "priority": q["priority"], "name": q["name"].get(lang) or q["name"]["en"],
                "text": q["text"].get(lang) or q["text"]["en"], "answer": a.answer if a else "",
                "chips": [c.get(lang) or c["en"] for c in CHIPS.get(q["key"], [])],
            }
        )
    return rows


def compose_reply(link, lang=None):
    """The answers as the text of a client reply, one short labelled line each."""
    lang = lang if lang in LANGS else link.lang
    labels = LABELS[lang]
    answers = {a.group_key: a.answer for a in link.answers.all()}
    lines = []
    for q in link.questions:
        text = answers.get(q["key"])
        if not text:
            continue
        flat = re.sub(r"\s*\n\s*", "; ", text).strip().rstrip(".。।")
        unit = UNITS.get(q["key"])
        if unit and re.fullmatch(r"\d+|[०-९]+", flat):
            flat = unit[lang].format(n=flat)
        elif q["key"] == "revisions" and not re.search(r"change|revision|बदल|रिवीज|रिव्हिज|round|support|सपोर्ट|maintenance", flat, re.I):
            flat = f"{flat} {REVISION_WORD[lang]}"
        lines.append(f"{labels.get(q['key'], q['key'])}: {flat}.")
    return "\n".join(lines)


def apply_answers(brief, link, lang=None):
    """Add the link's answers to the brief's request as a client reply.

    Returns (combined text, reply text) or (None, reply text) when those answers are already in the request."""
    reply = compose_reply(link, lang)
    if not reply:
        return None, reply
    if reply in brief.original_text:
        return None, reply
    return insights.add_reply(brief.original_text, reply), reply
