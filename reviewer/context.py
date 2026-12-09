from .i18n import DEFAULT_LANG, LANGUAGES, tr
from .jsstrings import JS_STRINGS


def i18n(request):
    """Template variables for every page: current language, language menu and the strings JavaScript needs."""
    lang = getattr(request, "lang", DEFAULT_LANG)
    return {
        "lang": lang,
        "languages": [
            {"code": code, "name": name, "short": short, "active": code == lang} for code, name, short in LANGUAGES
        ],
        "current_language": next(n for c, n, _ in LANGUAGES if c == lang),
        "current_short": next(s for c, _, s in LANGUAGES if c == lang),
        "js_i18n": {key: tr(key, lang) for key in JS_STRINGS},
    }
