"""Scope-change guard and version comparison (Improvement 3).

``diff(before, after)`` compares two engine results for the same request and reports confirmed
details that CHANGED (a new value next to an already confirmed one), were ADDED, or were REMOVED.
Everything shows the client's own quoted words from both sides. It is rule-based, like the engine:
nothing is guessed, and a detail only counts as changed when the two values really differ after
dates, amounts and counts are normalised ("15 January" and "January 15th" are the same date).
"""

import difflib
import re

from .i18n import identity
from .multilingual import fold

# Groups that hold one agreed value: a second, different value is a conflict.
SINGLE = {"deadline", "budget", "revisions", "pages"}
# What each kind of change means for the freelancer.
HIGH_WHEN_CHANGED = {"deadline", "budget", "revisions", "pages", "deliverable", "platform", "decision"}
GROWTH = {"features", "pages", "deliverable", "platform", "content"}

MONTHS = {
    1: ["jan", "जनवरी", "जानेवारी"], 2: ["feb", "फरवरी", "फेब्रुवारी"], 3: ["mar", "मार्च"], 4: ["apr", "अप्रैल", "एप्रिल"],
    5: ["may", "मई", "मे"], 6: ["jun", "जून"], 7: ["jul", "जुलाई", "जुलै"], 8: ["aug", "अगस्त", "ऑगस्ट"],
    9: ["sep", "सितंबर", "सप्टेंबर"], 10: ["oct", "अक्टूबर", "ऑक्टोबर"], 11: ["nov", "नवंबर", "नोव्हेंबर"], 12: ["dec", "दिसंबर", "डिसेंबर"],
}
_MONTH_LOOKUP = [(name, num) for num, names in MONTHS.items() for name in names]
NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "एक": 1, "दो": 2, "दोन": 2, "तीन": 3, "चार": 4, "पाँच": 5, "पांच": 5, "पाच": 5, "छह": 6, "छः": 6, "सहा": 6, "सात": 7,
    "आठ": 8, "नौ": 9, "नऊ": 9, "दस": 10, "दहा": 10,
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10,
}
MULTIPLIER = {
    "k": 1_000, "thousand": 1_000, "hazaar": 1_000, "hazar": 1_000, "हज़ार": 1_000, "हजार": 1_000,
    "lakh": 100_000, "lac": 100_000, "lakhs": 100_000, "लाख": 100_000,
    "crore": 10_000_000, "cr": 10_000_000, "करोड़": 10_000_000, "करोड": 10_000_000, "कोटी": 10_000_000,
    "million": 1_000_000, "m": 1_000_000,
}
STOP = {
    "by", "on", "before", "till", "until", "the", "a", "an", "of", "in", "within", "is", "are", "be", "at", "to", "we", "i",
    "need", "needed", "want", "budget", "deadline", "tak", "se", "pehle", "me", "mein", "hai", "hain", "तक", "से", "पहले", "में", "है", "हैं",
    "पर्यंत", "पूर्वी", "आहे", "rs", "inr", "rupees", "rupaye", "रुपये", "रुपए", "रु", "usd", "dollars",
}

_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WORD_CLASS = "A-Za-z\u0900-\u0963\u0971-\u097F"
_WORD = re.compile(f"[{_WORD_CLASS}]+")


def _strip_marks(text):
    return text.replace("़", "")


def _words(text):
    return [w.lower() for w in _WORD.findall(_strip_marks(fold(text)))]


def _numbers(text):
    out = []
    for raw in _NUM.findall(fold(text)):
        try:
            out.append(float(raw.replace(",", "")))
        except ValueError:
            pass
    return out


def canon(group, value):
    """A comparable form of a value, so different spellings of the same thing are equal."""
    text = fold(value)
    words = _words(value)
    if group == "budget":
        amounts = set()
        for m in re.finditer(rf"(\d[\d,]*(?:\.\d+)?)\s*([{_WORD_CLASS}]+)?", text):
            try:
                n = float(m.group(1).replace(",", ""))
            except ValueError:
                continue
            unit = _strip_marks((m.group(2) or "").lower())
            amounts.add(round(n * MULTIPLIER.get(unit, 1)))
        if amounts:
            return frozenset(f"#{a}" for a in amounts)
    if group in ("revisions", "pages"):
        nums = {f"#{int(n)}" for n in _numbers(value) if n == int(n)}
        nums |= {f"#{NUMBER_WORDS[w]}" for w in words if w in NUMBER_WORDS}
        if nums:
            return frozenset(nums)
    if group == "deadline":
        tokens = set()
        for n in _numbers(value):
            if n == int(n):
                tokens.add(f"#{int(n)}")
        for w in words:
            for name, num in _MONTH_LOOKUP:
                if w == name or (len(name) >= 3 and w.startswith(name)):
                    tokens.add(f"m{num}")
                    break
            else:
                if w in NUMBER_WORDS:
                    tokens.add(f"#{NUMBER_WORDS[w]}")
                elif w not in STOP and not re.fullmatch(r"(st|nd|rd|th)", w):
                    tokens.add(w)
        if tokens:
            return frozenset(tokens)
    return frozenset(w for w in words if w not in STOP) or frozenset({value.strip().lower()})


def _values(result, key):
    """Confirmed values of one check, as {canonical: (value, quote)}; the first occurrence wins."""
    out = {}
    for item in result["items"]:
        if item["group"] == key and item["status"] == "confirmed" and item["value"]:
            out.setdefault(canon(key, item["value"]), (item["value"], item["quote"]))
    return out


def _same_set(c1, c2):
    return c1 == c2


def diff(before, after, tr=identity):
    """Confirmed details that changed between two engine results of the same request."""
    names = {g["key"]: g["name"] for g in after["groups"]}
    changes = []
    for key in names:
        b, a = _values(before, key), _values(after, key)
        added = [v for c, v in a.items() if c not in b]
        removed = [v for c, v in b.items() if c not in a]
        if not added and not removed:
            continue
        if key in SINGLE and b and added:
            kind = "changed"
            old = [v for v in b.values()]
            new = added
        elif added and not removed and not b:
            kind, old, new = "added", [], added
        elif added and not removed:
            kind, old, new = "added", [], added
        elif removed and not added:
            kind, old, new = "removed", removed, []
        else:
            kind, old, new = "changed", removed, added
        if kind == "changed" and key not in SINGLE and key not in HIGH_WHEN_CHANGED:
            kind = "added" if not removed else "changed"
        # A first confirmation of something that was not stated before is good news, not a scope change.
        if kind == "added" and not b:
            severity = "Info"
        elif kind == "changed" and key in HIGH_WHEN_CHANGED:
            severity = "High"
        elif kind == "added" and key in GROWTH:
            severity = "Medium"
        else:
            severity = "Low"
        changes.append(
            {
                "group": key, "name": names[key], "kind": kind, "severity": severity, "severity_label": tr(severity),
                "old": [{"value": v, "quote": q} for v, q in old],
                "new": [{"value": v, "quote": q} for v, q in new],
                "title": tr(TITLES[kind]).replace("{name}", names[key]),
                "advice": tr(ADVICE[(kind, severity == "Info")]),
            }
        )
    order = {"High": 0, "Medium": 1, "Low": 2, "Info": 3}
    changes.sort(key=lambda c: (order[c["severity"]], c["kind"] != "changed"))
    guard = [c for c in changes if c["severity"] in ("High", "Medium")]
    return {"changes": changes, "guard": guard, "high": sum(1 for c in guard if c["severity"] == "High"), "count": len(changes)}


TITLES = {"changed": "Changed: {name}", "added": "Added: {name}", "removed": "No longer stated: {name}"}
SEVERITY_LABELS = ["High", "Medium", "Low", "Info"]
ADVICE = {
    ("changed", False): "This differs from what was already confirmed. Agree the new value in writing and adjust the price, deadline and checklist if needed.",
    ("added", False): "This adds to the agreed scope. Decide whether it is included in the price or is extra work, and tell the client.",
    ("removed", False): "This is no longer stated in the newer text. Check with the client that it was dropped on purpose.",
    ("added", True): "Newly confirmed. It is now part of the brief.",
    ("removed", True): "No longer stated in the newer text.",
    ("changed", True): "Changed.",
}


# --------------------------------------------------------------------------
# Plain text comparison (request text and brief)
# --------------------------------------------------------------------------

_SPLIT = re.compile(r"(?<=[.!?।])\s+|\n+")


def sentences(text):
    return [s.strip() for s in _SPLIT.split((text or "").replace("\r\n", "\n")) if s.strip()]


def text_changes(old, new, limit=60):
    """Sentences removed and added between two texts, in reading order."""
    a, b = sentences(old), sentences(new)
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for s in a[i1:i2]:
            out.append({"op": "removed", "text": s})
        for s in b[j1:j2]:
            out.append({"op": "added", "text": s})
    return out[:limit]


def line_changes(old, new, limit=80):
    a = (old or "").replace("\r\n", "\n").split("\n")
    b = (new or "").replace("\r\n", "\n").split("\n")
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        for s in a[i1:i2]:
            if s.strip():
                out.append({"op": "removed", "text": s})
        for s in b[j1:j2]:
            if s.strip():
                out.append({"op": "added", "text": s})
    return out[:limit]
