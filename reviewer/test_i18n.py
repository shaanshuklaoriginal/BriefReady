"""Language and theme tests: nothing the site can show may be left untranslated in Hindi or Marathi."""

import json
import re
from html.parser import HTMLParser
from pathlib import Path

from django.contrib.staticfiles import finders
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from . import i18n, insights
from .engine import analyze
from .i18n_keys import ROOT, collect, placeholders
from .jsstrings import JS_STRINGS
from .models import Brief
from .samples import SAMPLES
from .samples_fresh import FRESH

OTHER = ("hi", "mr")
KEYS = collect()

# A request that triggers every risk rule, every category and several vague terms.
RICH = (
    "We want a modern website like Amazon, quickly, ASAP and cheap. Unlimited revisions are included, "
    "and this is a free trial project. We will pay you later, no advance. Ready by tomorrow, "
    "support 24/7. It should be easy, just a small site. Exact copy of a competitor. My team will also "
    "review it and requirements may change. We need AI and a chatbot. Content later. Pages: a few pages, "
    "login, payment gateway and admin panel. Budget around 5000 rupees. Deliver by 20 December 2026. "
    "Needs to work on all devices. Two rounds of changes. Final approval by Ravi."
)

# Latin-script tokens that are allowed to stay in the Hindi and Marathi pages: the product name, brand
# and technology names, units, and the example words the English-only engine understands.
ALLOWED_LATIN = {"English", "BriefReady", "WhatsApp", "AI", "KB", "txt", "Android", "iOS", "modern", "ASAP"}
EXAMPLE_PHRASE = "Build a modern website quickly"


class VisibleText(HTMLParser):
    """Collect text a visitor can read, skipping scripts, styles and client-written content."""

    SKIP = {"script", "style", "svg", "head", "title"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.attrs = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in ("br", "input", "meta", "link", "img", "path", "circle", "rect"):
            self.stack.append((tag, a.get("lang") == "en" or a.get("id") in ("original",) or tag == "blockquote"))
        for name in ("aria-label", "title", "placeholder", "alt"):
            if name in a and a[name] and not any(skip for _, skip in self.stack):
                self.attrs.append(a[name])

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if any(t in self.SKIP for t, _ in self.stack) or any(skip for _, skip in self.stack):
            return
        self.parts.append(data)


def visible(html):
    p = VisibleText()
    p.feed(html)
    return " ".join(p.parts + p.attrs)


def stray_latin(html, user_strings=()):
    text = visible(html).replace(EXAMPLE_PHRASE, " ")
    for s in sorted({u for u in user_strings if u}, key=len, reverse=True):
        text = re.sub(re.escape(s), " ", text, flags=re.I)
    words = re.findall(r"[A-Za-z][A-Za-z'.-]*", text)
    return sorted({w.strip(".-'") for w in words} - ALLOWED_LATIN - {""})


def user_strings_for(text, lang="en"):
    r = analyze(text, lang)
    out = [text, r["text"]]
    for it in r["items"]:
        out += [it["value"], it["quote"], it["title"] if it["kind"] != "missing" else ""]
    for f in insights.risk_flags(r["text"]):
        out += [f["phrase"], f["quote"]]
    return out


class Recorder(dict):
    """A translation table that remembers every lookup that found nothing."""

    def __init__(self, table):
        super().__init__(table)
        self.missing = set()

    def get(self, key, default=None):
        if key not in self:
            self.missing.add(key)
        return super().get(key, default)


@override_settings(SECURE_SSL_REDIRECT=False)
class CompletenessTests(TestCase):
    def test_every_english_string_is_translated(self):
        for lang in OTHER:
            table = i18n.messages(lang)
            missing = [k for k in KEYS if k not in table]
            self.assertEqual(missing, [], f"{lang}: {len(missing)} strings have no translation")

    def test_translations_are_not_left_in_english(self):
        # A translation that is still plain English text is almost certainly a copy and paste slip.
        short_ok = {"[Your name]", "Email", "Chatbot"}
        for lang in OTHER:
            table = i18n.messages(lang)
            for k, v in table.items():
                if k in short_ok:
                    continue
                self.assertTrue(re.search(r"[ऀ-ॿ]", v), f"{lang}: no Devanagari in translation of {k!r}")

    def test_no_stale_translations(self):
        for lang in OTHER:
            stale = [k for k in i18n.messages(lang) if k not in KEYS]
            self.assertEqual(stale, [], f"{lang}: translations for strings that are no longer used")

    def test_placeholders_match_english(self):
        for lang in OTHER:
            for k, v in i18n.messages(lang).items():
                self.assertEqual(placeholders(k), placeholders(v), f"{lang}: {k!r}")

    def test_translations_can_be_formatted(self):
        values = {n: "X" for k in KEYS for n in placeholders(k)}
        for lang in OTHER:
            for k, v in i18n.messages(lang).items():
                v.format(**values)

    def test_hindi_and_marathi_are_different_languages(self):
        hi, mr = i18n.messages("hi"), i18n.messages("mr")
        same = [k for k in KEYS if hi[k] == mr[k]]
        self.assertLess(len(same), len(KEYS) * 0.08, same[:10])
        self.assertEqual(hi["Confirmed"], "पुष्ट")
        self.assertEqual(mr["Missing"], "गहाळ")

    def test_js_strings_are_the_ones_the_scripts_use(self):
        used = set()
        for path in (ROOT / "static" / "js").glob("*.js"):
            src = path.read_text(encoding="utf-8")
            for m in re.finditer(r'\b[tT]\(\s*"((?:[^"\\]|\\.)*)"', src):
                used.add(re.sub(r"\\(.)", r"\1", m.group(1)))
            for m in re.finditer(r'\?\s*"((?:[^"\\]|\\.)*)"\s*:\s*"((?:[^"\\]|\\.)*)"', src):
                for s in (m.group(1), m.group(2)):
                    if s in JS_STRINGS:
                        used.add(s)
        self.assertEqual(sorted(used - set(JS_STRINGS)), [], "JavaScript uses text that is not in JS_STRINGS")
        self.assertEqual(sorted(set(JS_STRINGS) - used), [], "JS_STRINGS has text no script uses")

    def test_every_lookup_at_runtime_is_translated(self):
        texts = [RICH, "Build a modern website quickly", "hello", "Need a logo within 5 days. Budget around $150."]
        texts += [s["text"] for s in SAMPLES] + [s["text"] for s in FRESH]
        for lang in OTHER:
            rec = Recorder(i18n.messages(lang))
            saved = dict(i18n._cache)
            i18n._cache[lang] = rec
            try:
                t = i18n.translator(lang)
                for text in texts:
                    r = analyze(text, lang)
                    insights.readiness(r["groups"], t)
                    insights.risk_flags(r["text"], t)
                    insights.question_variants(r, t)
                    insights.compare(analyze(text, lang), analyze(insights.add_reply(text, "Budget is 500 dollars."), lang), t)
            finally:
                i18n._cache.clear()
                i18n._cache.update(saved)
            self.assertEqual(sorted(rec.missing), [], lang)


@override_settings(SECURE_SSL_REDIRECT=False)
class RenderedPageTests(TestCase):
    def setUp(self):
        self.client = Client()

    def _set(self, lang):
        self.client.post(reverse("reviewer:set_language"), {"lang": lang, "next": "/"})

    def _pages(self, lang):
        """Every kind of page the site can show, rendered in ``lang``."""
        self._set(lang)
        pages = {"home": self.client.get("/").content.decode()}
        resp = self.client.post(reverse("reviewer:review"), {"request_text": RICH})
        self.assertEqual(resp.status_code, 200)
        pages["review"] = resp.content.decode()
        resp = self.client.post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly"})
        pages["review_short"] = resp.content.decode()
        resp = self.client.post(reverse("reviewer:recheck"), {"request_text": RICH, "reply_text": "The budget is 800 dollars and the logo is ready."})
        pages["recheck"] = resp.content.decode()
        resp = self.client.post(reverse("reviewer:recheck"), {"request_text": RICH, "reply_text": "ok"})
        pages["recheck_error"] = resp.content.decode()
        resp = self.client.post(reverse("reviewer:review"), {"request_text": ""})
        pages["home_error"] = resp.content.decode()
        resp = self.client.post(reverse("reviewer:review"), {"request_text": "यह एक वेबसाइट बनाने का अनुरोध है जो आधुनिक दिखे"})
        pages["devanagari"] = resp.content.decode()
        pages["saved_empty"] = self.client.get("/saved/").content.decode()
        brief = self.client.post(
            reverse("reviewer:save"),
            data=json.dumps({"text": RICH, "brief": "संपादित ब्रीफ़", "checklist": "संपादित चेकलिस्ट", "questions": "संपादित सवाल"}),
            content_type="application/json",
        ).json()
        pages["saved"] = self.client.get("/saved/").content.decode()
        pages["detail"] = self.client.get(brief["url"]).content.decode()
        pages["404"] = self.client.get("/no-such-page/").content.decode()
        return pages

    def test_no_english_left_on_any_page(self):
        users = user_strings_for(RICH) + user_strings_for("Build a modern website quickly")
        users += ["Build a modern website quickly"] + [s["text"] for s in SAMPLES]
        reply = "The budget is 800 dollars and the logo is ready."
        users += user_strings_for(insights.add_reply(RICH, reply)) + [reply, "ok"]
        for lang in OTHER:
            for name, html in self._pages(lang).items():
                titles = list(Brief.objects.values_list("title", flat=True))  # saved briefs are titled by the client's own words
                left = stray_latin(html, users + titles)
                self.assertEqual(left, [], f"{lang} / {name}: English text left on the page")

    def test_pages_say_which_language_they_are_in(self):
        for lang in OTHER:
            self._set(lang)
            html = self.client.get("/").content.decode()
            self.assertIn(f'<html lang="{lang}"', html)

    def test_analysis_output_follows_the_language(self):
        self._set("hi")
        html = self.client.post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly"}).content.decode()
        self.assertIn("पुष्ट", html)
        self.assertIn("अस्पष्ट", html)
        self.assertIn("अनुपस्थित", html)
        self.assertIn("प्रोजेक्ट ब्रीफ़", html)
        self.assertNotIn("PROJECT BRIEF", html)
        self.assertNotIn("To be confirmed", html)
        self._set("mr")
        html = self.client.post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly"}).content.decode()
        self.assertIn("गहाळ", html)
        self.assertIn("प्रोजेक्ट ब्रीफ", html)
        self.assertNotIn("PROJECT BRIEF", html)

    def test_js_strings_reach_the_page_in_the_chosen_language(self):
        for lang in OTHER:
            self._set(lang)
            html = self.client.get("/").content.decode()
            data = json.loads(re.search(r'<script id="i18n-data" type="application/json">(.*?)</script>', html, re.S).group(1))
            self.assertEqual(set(data), set(JS_STRINGS))
            for k, v in data.items():
                self.assertEqual(v, i18n.messages(lang)[k])

    def test_english_is_unchanged(self):
        self._set("en")
        html = self.client.post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly"}).content.decode()
        self.assertIn("PROJECT BRIEF - DRAFT, verify with client", html)
        self.assertIn("To be confirmed", html)
        self.assertIn('<html lang="en"', html)


@override_settings(SECURE_SSL_REDIRECT=False)
class LanguageSwitchTests(TestCase):
    def test_cookie_is_set_and_remembered_on_every_page(self):
        c = Client()
        resp = c.post(reverse("reviewer:set_language"), {"lang": "mr", "next": "/saved/"})
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp["Location"], "/saved/")
        self.assertEqual(resp.cookies["br_lang"].value, "mr")
        for url in ("/", "/saved/", "/nowhere/"):
            self.assertIn('<html lang="mr"', c.get(url).content.decode(), url)

    def test_unknown_language_falls_back_to_english(self):
        c = Client()
        resp = c.post(reverse("reviewer:set_language"), {"lang": "fr", "next": "/"})
        self.assertEqual(resp.cookies["br_lang"].value, "en")

    def test_next_url_cannot_leave_the_site(self):
        c = Client()
        for bad in ("https://evil.example/", "//evil.example/", "javascript:alert(1)", "http://evil.example"):
            resp = c.post(reverse("reviewer:set_language"), {"lang": "hi", "next": bad})
            self.assertEqual(resp["Location"], "/", bad)

    def test_language_change_needs_post(self):
        self.assertEqual(Client().get(reverse("reviewer:set_language")).status_code, 405)

    def test_browser_language_is_the_default_and_the_cookie_wins(self):
        c = Client()
        html = c.get("/", HTTP_ACCEPT_LANGUAGE="hi-IN,hi;q=0.9,en;q=0.5").content.decode()
        self.assertIn('<html lang="hi"', html)
        html = c.get("/", HTTP_ACCEPT_LANGUAGE="fr-FR,fr;q=0.9").content.decode()
        self.assertIn('<html lang="en"', html)
        c.post(reverse("reviewer:set_language"), {"lang": "mr", "next": "/"})
        html = c.get("/", HTTP_ACCEPT_LANGUAGE="hi-IN").content.decode()
        self.assertIn('<html lang="mr"', html)

    def test_caches_vary_by_language(self):
        vary = Client().get("/")["Vary"].lower()
        self.assertIn("cookie", vary)
        self.assertIn("accept-language", vary)

    def test_changing_language_on_a_review_page_rebuilds_it(self):
        c = Client()
        resp = c.post(reverse("reviewer:set_language"), {"lang": "hi", "next": "/review/", "request_text": "Build a modern website quickly"})
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("पुष्ट", html)
        self.assertIn("Build a modern website quickly", html)

    def test_saved_brief_page_follows_the_language(self):
        c = Client()
        url = c.post(reverse("reviewer:save"), data=json.dumps({"text": "Build a modern website quickly"}), content_type="application/json").json()["url"]
        c.post(reverse("reviewer:set_language"), {"lang": "hi", "next": url})
        html = c.get(url).content.decode()
        self.assertIn('<html lang="hi"', html)
        self.assertIn("समीक्षा", html)

    def test_translated_errors_for_json_and_forms(self):
        c = Client()
        c.post(reverse("reviewer:set_language"), {"lang": "hi", "next": "/"})
        resp = c.post(reverse("reviewer:save"), data="not json", content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["error"], i18n.messages("hi")["Invalid data."])
        resp = c.post(reverse("reviewer:review"), {"request_text": " "})
        self.assertEqual(resp.status_code, 400)
        self.assertIn(i18n.messages("hi")["Please paste a project request (at least a sentence)."], resp.content.decode())

    @override_settings(MAX_SAVED_BRIEFS_PER_SESSION=1)
    def test_save_limit_message_is_translated(self):
        c = Client()
        c.post(reverse("reviewer:set_language"), {"lang": "mr", "next": "/"})
        body = json.dumps({"text": "Build a website"})
        c.post(reverse("reviewer:save"), data=body, content_type="application/json")
        resp = c.post(reverse("reviewer:save"), data=body, content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(
            resp.json()["error"],
            i18n.messages("mr")["You have reached the limit of saved briefs. Delete an old one to save a new one."],
        )

    def test_csrf_failure_page_is_translated(self):
        c = Client(enforce_csrf_checks=True)
        c.cookies["br_lang"] = "hi"
        resp = c.post(reverse("reviewer:review"), {"request_text": "Build a website"})
        self.assertEqual(resp.status_code, 403)
        self.assertIn(i18n.messages("hi")["Security check failed"], resp.content.decode())

    def test_dates_use_local_month_names(self):
        import datetime

        d = datetime.datetime(2026, 12, 8, 21, 5)
        self.assertEqual(i18n.format_datetime(d, "en"), "8 Dec 2026, 21:05")
        self.assertEqual(i18n.format_datetime(d, "hi"), "8 दिसंबर 2026, 21:05")
        self.assertEqual(i18n.format_datetime(d, "mr"), "8 डिसेंबर 2026, 21:05")
        self.assertEqual(i18n.format_date(d, "mr"), "8 डिसेंबर 2026")

    def test_normalize_and_accept_language_parsing(self):
        self.assertEqual(i18n.normalize_lang("HI-in"), "hi")
        self.assertEqual(i18n.normalize_lang("mr_IN"), "mr")
        self.assertEqual(i18n.normalize_lang(None), "en")
        self.assertEqual(i18n.lang_from_accept("de;q=0.9, mr;q=0.8"), "mr")
        self.assertEqual(i18n.lang_from_accept(""), "en")


@override_settings(SECURE_SSL_REDIRECT=False)
class ThemeAndAssetTests(TestCase):
    def test_every_page_has_the_theme_switch_and_the_early_theme_script(self):
        for url in ("/", "/saved/", "/missing/"):
            html = Client().get(url).content.decode()
            self.assertIn('id="theme-toggle"', html, url)
            self.assertIn("br_theme", html, url)
            self.assertIn("dataset.theme", html, url)
            self.assertIn('id="lang-form"', html, url)

    def test_both_themes_are_defined_in_the_stylesheet(self):
        css = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn(":root", css)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("@media print", css)

    def test_every_static_file_the_templates_use_exists(self):
        refs = set()
        for path in (ROOT / "templates").glob("*.html"):
            refs |= set(re.findall(r"""\{%\s*static\s+['"]([^'"]+)['"]""", path.read_text(encoding="utf-8")))
        self.assertGreater(len(refs), 4)
        for ref in refs:
            self.assertIsNotNone(finders.find(ref), ref)

    def test_every_font_the_stylesheet_names_exists_and_has_its_licence(self):
        css = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")
        fonts = set(re.findall(r"url\(['\"]?\.\./fonts/([^'\")]+)", css))
        self.assertGreaterEqual(len(fonts), 5)
        for name in fonts:
            self.assertTrue((ROOT / "static" / "fonts" / name).is_file(), name)
        self.assertTrue((ROOT / "static" / "fonts" / "LICENSE-OFL-1.1.txt").is_file())

    def test_devanagari_fonts_are_declared(self):
        css = (ROOT / "static" / "css" / "app.css").read_text(encoding="utf-8")
        self.assertIn("Noto Sans Devanagari", css)
        self.assertIn("U+0900", css)
