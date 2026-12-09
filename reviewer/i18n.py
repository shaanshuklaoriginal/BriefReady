"""Language support for BriefReady: English, Hindi and Marathi.

Every visible string is looked up by its English text, so English needs no table and the other
languages live in plain dictionaries (reviewer/translations/hi.py and mr.py). A missing entry
falls back to English; the test suite fails if any entry is missing, so nothing is left behind.
"""

from importlib import import_module

DEFAULT_LANG = "en"
LANG_COOKIE = "br_lang"
LANG_COOKIE_AGE = 60 * 60 * 24 * 365

# code, name written in its own script, short label for the menu button
LANGUAGES = [
    ("en", "English", "EN"),
    ("hi", "हिन्दी", "हि"),
    ("mr", "मराठी", "मरा"),
]
CODES = [c for c, _, _ in LANGUAGES]

MONTHS = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "mr": ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"],
}

_cache = {}


def normalize_lang(code):
    code = (code or "").strip().lower().replace("_", "-").split("-")[0]
    return code if code in CODES else DEFAULT_LANG


def lang_from_accept(header):
    """Pick the first supported language from an Accept-Language header, ignoring q-values."""
    for part in (header or "").split(","):
        code = part.split(";")[0].strip().lower().split("-")[0]
        if code in CODES:
            return code
    return DEFAULT_LANG


def messages(lang):
    lang = normalize_lang(lang)
    if lang == DEFAULT_LANG:
        return {}
    if lang not in _cache:
        _cache[lang] = import_module(f"reviewer.translations.{lang}").MESSAGES
    return _cache[lang]


def identity(text):
    return text


def translator(lang):
    """Return a function that turns an English string into ``lang`` (English stays unchanged)."""
    table = messages(lang)
    if not table:
        return identity
    return lambda text: table.get(text, text)


def tr(text, lang=DEFAULT_LANG, **values):
    out = translator(lang)(text)
    return out.format(**values) if values else out


def format_datetime(value, lang):
    month = MONTHS[normalize_lang(lang)][value.month - 1]
    return f"{value.day} {month} {value.year}, {value:%H:%M}"


def format_date(value, lang):
    month = MONTHS[normalize_lang(lang)][value.month - 1]
    return f"{value.day} {month} {value.year}"
