"""Find every English string the site can show, so tests can prove each one is translated.

Sources: {% t "..." %} in the templates, the engine's rule tables and tr() calls, the insights
module (flag rules, verdicts, message drafts), JavaScript strings, the views' error messages and
the sample titles. This module is used by the test suite only.
"""

import ast
import re
from pathlib import Path

from . import engine, insights, multilingual, scope, sharing
from .models import BriefVersion
from .jsstrings import JS_STRINGS
from .samples import SAMPLES
from .samples_ml import SAMPLES_ML

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
_T = re.compile(r"""\{%\s*t\s+(?:"((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)')""")


def _calls(path, names):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in names and node.args:
            first = node.args[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                yield node, first.value


def collect():
    """Return {english string: sorted list of where it comes from}."""
    found = {}

    def add(text, where):
        if text and text.strip():
            found.setdefault(text, set()).add(where)

    for path in sorted((ROOT / "templates").glob("*.html")):
        for m in _T.finditer(path.read_text(encoding="utf-8")):
            raw = m.group(1) if m.group(1) is not None else m.group(2)
            add(re.sub(r"\\(.)", r"\1", raw), f"template {path.name}")

    for g in engine.GROUPS:
        for field in ("name", "missing_title", "missing_why", "q_missing", "q_unclear", "tier"):
            add(g.get(field), f"engine group {g['key']}")
    for text in engine.VAGUE_DEFAULT_WHY.values():
        add(text, "engine vague default")
    for _pattern, _cat, why in engine.VAGUE:
        add(why, "engine vague")
    for _cat, (_pattern, why) in engine.MENTION.items():
        add(why, "engine mention")
    for text in engine.STATUS_LABEL.values():
        add(text, "engine status")
    for text in engine.CHECK_LABEL.values():
        add(text, "engine checklist label")
    add(engine.TBC, "engine")
    engine_path = APP_DIR / "engine.py"
    for _node, text in _calls(engine_path, {"tr"}):
        add(text, "engine tr()")
    tree = ast.parse(engine_path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "add" and len(node.args) == 8 and isinstance(node.args[6], ast.Constant):
                add(node.args[6].value, "engine add()")
            if node.func.id == "lines" and len(node.args) == 2 and isinstance(node.args[1], ast.Constant):
                add(node.args[1].value, "engine brief label")

    for _node, text in _calls(APP_DIR / "insights.py", {"tr"}):
        add(text, "insights tr()")
    for key, severity, category, _pattern, title, why, action in insights.FLAG_RULES:
        for text in (severity, category, title, why, action):
            add(text, f"insights flag {key}")
    for tier in insights.TIER_WEIGHT:
        add(tier, "insights tier")

    for text in [sharing.ERR_NO_QUESTIONS, sharing.ERR_TOO_MANY] + sharing.STATE_LABELS:
        add(text, "sharing")
    for text in list(scope.TITLES.values()) + list(scope.ADVICE.values()) + scope.SEVERITY_LABELS:
        add(text, "scope")
    for _kind, label in BriefVersion.KINDS:
        add(label, "version kind")
    for code, name in multilingual.LANG_NAMES.items():
        if code != "en":
            add(name, "multilingual language name")
    for text in JS_STRINGS:
        add(text, "javascript")
    for _node, text in _calls(APP_DIR / "views.py", {"tr"}):
        add(text, "views")
    for sample in SAMPLES + SAMPLES_ML:
        add(sample["title"], "sample title")
    return {k: sorted(v) for k, v in found.items()}


def placeholders(text):
    return sorted(re.findall(r"\{(\w+)\}", text))
