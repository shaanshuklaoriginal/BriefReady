"""Extra analysis built on top of the engine's result: readiness score, risk flags,
client-message drafts, before/after comparison and a language notice.

Everything here is rule-based and deterministic, like the engine: no AI model, no network calls.
The engine itself is not changed by this module.
"""

import re

from . import multilingual as ml
from .engine import F, Segments, clean
from .i18n import identity

# --------------------------------------------------------------------------
# Readiness score
# --------------------------------------------------------------------------

TIER_WEIGHT = {"High": 3, "Medium": 2, "Low": 1}
STATUS_CREDIT = {"confirmed": 1.0, "unclear": 0.25, "missing": 0.0}
READY_MIN = 80
ALMOST_MIN = 50


RING_CIRCUMFERENCE = 163.36  # 2 * pi * 26, the radius used by the gauge in the page


def readiness(groups, tr=identity):
    """Weighted share of the 11 checks that are confirmed.

    High-tier checks count 3, Medium 2, Low 1. A vague answer earns a quarter of the points,
    a missing one earns none. "Ready" also needs every High-tier check to be at least mentioned.
    """
    total = earned = 0.0
    rows = []
    high_missing = False
    for g in groups:
        w = TIER_WEIGHT[g["tier"]]
        got = w * STATUS_CREDIT[g["status"]]
        total += w
        earned += got
        if g["tier"] == "High" and g["status"] == "missing":
            high_missing = True
        rows.append(
            {
                "key": g["key"], "name": g["name"], "tier": g["tier"], "tier_label": tr(g["tier"]),
                "status": g["status"], "status_label": g["status_label"], "weight": w, "earned": got,
            }
        )
    score = int(round(100 * earned / total)) if total else 0
    if score >= READY_MIN and not high_missing:
        key = "ready"
        label, advice = tr("Ready to quote"), tr("The key decisions are stated. Send your quote and the brief for approval.")
    elif score >= ALMOST_MIN:
        key = "almost"
        label, advice = tr("Almost there"), tr("Most points are clear. Ask the open questions before you quote.")
    else:
        key = "not_ready"
        label, advice = tr("Not ready yet"), tr("Too much is undecided. Send the questions first and do not quote yet.")
    offset = round(RING_CIRCUMFERENCE * (1 - score / 100), 2)
    return {"score": score, "verdict": key, "label": label, "advice": advice, "rows": rows, "offset": offset}


# --------------------------------------------------------------------------
# Risk flags
# --------------------------------------------------------------------------

SEVERITY_ORDER = {"High": 0, "Medium": 1, "Low": 2}


def _r(pattern):
    return re.compile(pattern, F)


# key, severity, category, pattern, title, why it matters, what to do
FLAG_RULES = [
    ("unlimited", "High", "Scope",
     r"\bunlimited\s+(?:revisions?|changes|edits|modifications|support|rounds?)\b|\b(?:changes|edits|revisions|modifications)\s+(?:any\s*time|anytime|whenever|at\s+any\s+time)\b|\bas\s+many\s+(?:revisions|changes|edits)\s+as\b",
     "Unlimited changes",
     "With no limit on changes the project can never be finished or priced.",
     "Agree a fixed number of revision rounds in writing and price extra rounds separately."),
    ("unpaid", "High", "Payment",
     r"\bfree\s+(?:trial|sample|test|demo|work|of\s+charge)\b|\bfor\s+free\b|\bunpaid\b|\bwithout\s+(?:any\s+)?payment\b|\bfirst\s+(?:project|work|one)\s+(?:is\s+)?free\b|\btest\s+project\b|\bsample\s+work\s+first\b",
     "Unpaid or trial work",
     "Work done before any payment is agreed is easy to lose.",
     "Quote even small trials, or limit the trial to a clearly small, fixed piece."),
    ("future_income", "High", "Payment",
     r"\bexposure\b|\bequity\b|\brevenue[-\s]shar(?:e|ing)\b|\bprofit[-\s]shar(?:e|ing)\b|\bpay\s+(?:you\s+)?(?:from|out\s+of)\s+(?:the\s+)?(?:profits?|revenue|sales)\b|\bonce\s+(?:the\s+)?(?:app|site|website|business)\s+(?:makes|earns|gets)\b",
     "Payment depends on future income",
     "Pay that depends on how the product performs later may never arrive.",
     "Ask for a fixed fee, or an advance plus any share you both agree."),
    ("pay_later", "Medium", "Payment",
     r"\bpay(?:ment)?\s+(?:later|after\s+(?:launch|completion|delivery|approval))\b|\bwill\s+pay\s+(?:you\s+)?(?:later|after)\b|\bno\s+advance\b|\bwithout\s+(?:an\s+)?advance\b|\bfull\s+payment\s+(?:after|on)\s+(?:delivery|completion)\b",
     "No advance payment",
     "If everything is paid at the end, you carry all the risk during the work.",
     "Ask for an advance or split the payment by milestones."),
    ("rush", "Medium", "Timeline",
     r"\bby\s+(?:tonight|tomorrow(?:\s+(?:morning|evening))?|today|end\s+of\s+(?:the\s+)?day)\b|\bovernight\b|\bwithin\s+(?:a|one|1)\s+(?:day|hours?)\b|\b24\s*hours?\b|\bright\s+now\b",
     "Very short deadline",
     "A deadline of hours or one day leaves no time for questions or testing.",
     "Confirm the real deadline, or cut the scope to what can be done in that time."),
    ("always_on", "Medium", "Timeline",
     r"\b24\s*/\s*7\b|\bround[-\s]the[-\s]clock\b|\balways\s+available\b|\bavailable\s+(?:any\s*time|whenever)\b|\bany\s*time\s+support\b",
     "Always-available support",
     "Support at any hour is a long-term commitment, not part of building the product.",
     "State support hours and response time, and price support separately."),
    ("understated", "Medium", "Scope",
     r"\bjust\s+(?:a\s+|an\s+|one\s+)?(?:small|simple|quick|minor|little)\b|\bshould\s+be\s+(?:easy|quick|simple)\b|\bit(?:'s|\s+is)\s+(?:easy|simple|quick|not\s+(?:much|hard|difficult))\b|\bnothing\s+(?:much|complex|big)\b",
     "Effort described as small",
     "The client expects little work, so a normal price may feel too high.",
     "List the steps behind the request so the real effort is visible before you quote."),
    ("clone", "Medium", "Scope",
     r"\bclone\b|\b(?:exact|identical)\s+(?:copy|replica)\b|\bcopy\s+(?:of\s+)?(?:the\s+)?(?:\w+\s+){0,2}?(?:site|website|app|design)\b|\bsame\s+as\s+(?:\w+\s+){0,2}?(?:site|website|app)\b",
     "Copy of an existing product",
     "A copy has the size of the original product, and copying can cause legal trouble.",
     "Ask which exact parts to build and avoid copying brand names, logos or text."),
    ("many_approvers", "Medium", "Scope",
     r"\bmy\s+(?:team|partners?|friends?|family)\s+(?:will|may|might)\s+(?:also\s+)?(?:review|check|decide|approve|give\s+(?:feedback|suggestions?))\b|\beveryone\s+(?:will|has\s+to|needs?\s+to)\s+(?:approve|agree|review)\b|\bseveral\s+people\s+will\b",
     "Many people will give opinions",
     "Feedback from many people usually means more revisions and conflicting changes.",
     "Name one person who gives the final approval and collects the feedback."),
    ("not_final", "Medium", "Scope",
     r"\b(?:requirements?|features?|scope)\s+(?:may|might|can|will)\s+change\b|\b(?:we\s+)?(?:may|might|will)\s+(?:change|add|modify)\s+(?:the\s+)?(?:requirements?|features?|scope)\b|\bwill\s+(?:share|give|send|tell\s+you)\s+(?:the\s+)?(?:details?|content|requirements?|rest)\s+later\b|\bdetails?\s+later\b",
     "Requirements are not final",
     "If the scope will change, the price and date you give now may stop being true.",
     "Freeze a first version in writing and handle later changes as separate change requests."),
    ("tech_buzzword", "Low", "Quality",
     r"\b(?:ai|artificial\s+intelligence|machine\s+learning|blockchain|chatbot)\b",
     "Advanced technology named",
     "Names like AI or blockchain can hide a lot of work, and the request does not say what it must do.",
     "Ask what exactly the feature must do, with one or two examples."),
]
FLAGS = [(k, s, c, _r(p), t, w, a) for k, s, c, p, t, w, a in FLAG_RULES]
MAX_PER_RULE = 2


def risk_flags(text, tr=identity, lang=None):
    """Find risky wording. English rules always run; for Hindi, Marathi and Hinglish requests the extra
    rules in multilingual.FLAG_ML run too, on a folded copy of the text that has the same length, so the
    phrases and positions still point into the text the person pasted."""
    if lang is None:
        lang = ml.detect(text)
    extra = ml.active(lang)
    folded = ml.fold(text) if extra else text
    segs = Segments(text)
    found = []
    seen = set()
    for key, severity, category, pat, title, why, action in FLAGS:
        n = 0
        pats = [(pat, text)]
        if extra:
            pats += [(p, folded) for p in ml.FLAG_ML.get(key, [])]
        spans = []
        for rx_, subject in pats:
            for m in rx_.finditer(subject):
                if any(m.start() < b and a < m.end() for a, b in spans):
                    continue
                phrase = clean(text[m.start(): m.end()])
                ident = (key, phrase.lower())
                if ident in seen or not phrase:
                    continue
                seen.add(ident)
                spans.append((m.start(), m.end()))
                found.append(
                    {
                        "key": key, "severity": severity, "severity_label": tr(severity),
                        "category": category, "category_label": tr(category),
                        "title": tr(title), "why": tr(why), "action": tr(action),
                        "phrase": text[m.start(): m.end()], "quote": segs.sentence_at(m.start()), "start": m.start(),
                    }
                )
                n += 1
                if n >= MAX_PER_RULE:
                    break
            if n >= MAX_PER_RULE:
                break
    found.sort(key=lambda f: (SEVERITY_ORDER[f["severity"]], f["start"]))
    for i, f in enumerate(found, 1):
        f["id"] = f"r{i}"
    return found


# --------------------------------------------------------------------------
# Client message drafts (standard / email / chat, with or without lower-priority questions)
# --------------------------------------------------------------------------


def _numbered(qs):
    return "\n".join(f"{n}. {q['text']}" for n, q in enumerate(qs, 1))


def question_variants(result, tr=identity):
    """Return {style: {"all": {...}, "high": {...}}} where each leaf is {"text", "subject"}.

    "standard" is exactly the engine's own questions text, so nothing changes for existing users.
    """
    from .engine import questions_text

    deliverable = tr("project")
    for g in result["groups"]:
        if g["key"] == "deliverable":
            for i in g["items"]:
                if i["status"] == "confirmed":
                    deliverable = i["value"].lower()
                    break
    out = {}
    for scope, qs in (("all", result["questions"]), ("high", [q for q in result["questions"] if q["priority"] == "High"])):
        if not result["questions"]:
            body = tr("No open questions - every key point is confirmed in the request.")
            std = chat = mail = body
            subject = tr("Your {deliverable}: details confirmed").format(deliverable=deliverable)
        elif not qs:
            body = tr("No high-priority questions are open.")
            std = chat = mail = body
            subject = tr("Your {deliverable}: quick questions").format(deliverable=deliverable)
        else:
            std = questions_text(qs, tr)
            chat = "\n".join(
                [tr("Hi! A few quick questions before I start:"), "", _numbered(qs), "", tr("Please reply to each point. Thank you!")]
            )
            mail = "\n".join(
                [
                    tr("Hello,"), "",
                    tr("Thank you for sharing your project details. Before I start, could you please confirm the points below so I can give you an accurate plan and quote?"),
                    "", _numbered(qs), "",
                    tr("Once I have your answers, I will send you the final brief for approval."), "",
                    tr("Thank you,"), tr("[Your name]"),
                ]
            )
            subject = tr("Your {deliverable}: quick questions").format(deliverable=deliverable)
        for style, text in (("standard", std), ("chat", chat), ("email", mail)):
            out.setdefault(style, {})[scope] = {"text": text, "subject": subject}
    return out


# --------------------------------------------------------------------------
# Before / after comparison (client replied)
# --------------------------------------------------------------------------

RANK = {"missing": 0, "unclear": 1, "confirmed": 2}


def compare(before, after, tr=identity):
    """What the client's reply changed. ``before`` and ``after`` are engine results (same language)."""
    b = {g["key"]: g for g in before["groups"]}
    changes = []
    for g in after["groups"]:
        old = b[g["key"]]
        if RANK[g["status"]] > RANK[old["status"]]:
            changes.append(
                {"name": g["name"], "from": old["status"], "from_label": old["status_label"],
                 "to": g["status"], "to_label": g["status_label"]}
            )
    r0 = readiness(before["groups"], tr)
    r1 = readiness(after["groups"], tr)
    open_after = sum(1 for g in after["groups"] if g["unresolved"])
    return {
        "before_score": r0["score"], "after_score": r1["score"], "delta": r1["score"] - r0["score"],
        "changes": changes, "open_after": open_after,
        "resolved": sum(1 for c in changes if c["to"] == "confirmed"),
    }


REPLY_MARKER = ml.REPLY_MARKER


def add_reply(base_text, reply_text):
    return f"{base_text.rstrip()}\n\n{REPLY_MARKER}\n{reply_text.strip()}"


# --------------------------------------------------------------------------
# Language notice
# --------------------------------------------------------------------------



def language_note(lang, tr=identity):
    """A short caution when the request is not in English: which language it was read as."""
    if lang not in ml.LANG_NAMES or lang == "en":
        return None
    name = tr(ml.LANG_NAMES[lang])
    return {"lang": lang, "name": name, "text": tr("This request looks like {lang}. The review reads common {lang} wording, but unusual phrases can show as Missing, so check the quoted phrases. The text you paste is never changed.").replace("{lang}", name)}
