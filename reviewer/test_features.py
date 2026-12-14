"""Tests for the added features: readiness score, risk flags, message drafts, reply check and pages."""

import json

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from . import insights
from .engine import analyze, questions_text
from .models import Brief
from .samples import SAMPLES
from .samples_fresh import FRESH

ALL_TEXTS = [s["text"] for s in SAMPLES] + [s["text"] for s in FRESH] + ["Build a modern website quickly", "hello there"]


@override_settings(SECURE_SSL_REDIRECT=False)
class ReadinessTests(TestCase):
    def test_score_is_between_0_and_100_for_every_sample(self):
        for text in ALL_TEXTS:
            r = insights.readiness(analyze(text)["groups"])
            self.assertTrue(0 <= r["score"] <= 100, text)
            self.assertEqual(len(r["rows"]), 11)

    def test_problem_statement_example_is_not_ready(self):
        r = insights.readiness(analyze("Build a modern website quickly")["groups"])
        self.assertEqual(r["verdict"], "not_ready")
        self.assertEqual(r["label"], "Not ready yet")
        self.assertEqual(r["score"], 17)

    def test_detailed_request_scores_higher_than_a_vague_one(self):
        detailed = next(s["text"] for s in SAMPLES if s["title"] == "Detailed request")
        a = insights.readiness(analyze(detailed)["groups"])
        b = insights.readiness(analyze("Need an app. Cheap and simple.")["groups"])
        self.assertGreater(a["score"], b["score"])
        self.assertEqual(a["verdict"], "ready")

    def test_ready_needs_every_high_check_to_be_mentioned(self):
        groups = analyze(next(s["text"] for s in SAMPLES if s["title"] == "Detailed request"))["groups"]
        for g in groups:
            if g["key"] == "deadline":
                g["status"] = "missing"
        self.assertNotEqual(insights.readiness(groups)["verdict"], "ready")

    def test_a_vague_answer_earns_less_than_a_confirmed_one(self):
        self.assertGreater(insights.STATUS_CREDIT["confirmed"], insights.STATUS_CREDIT["unclear"])
        self.assertGreater(insights.STATUS_CREDIT["unclear"], insights.STATUS_CREDIT["missing"])

    def test_ring_offset_matches_the_score(self):
        r = insights.readiness(analyze("Build a modern website quickly")["groups"])
        self.assertAlmostEqual(r["offset"], insights.RING_CIRCUMFERENCE * (1 - 0.17), places=1)


@override_settings(SECURE_SSL_REDIRECT=False)
class RiskFlagTests(TestCase):
    CASES = {
        "unlimited": "I want unlimited revisions.",
        "unpaid": "The first project is free, then we will see.",
        "future_income": "I can give you equity in the company.",
        "pay_later": "Payment after delivery, no advance.",
        "rush": "We need it by tomorrow morning.",
        "always_on": "Support must be available 24/7.",
        "understated": "It is just a small site, should be easy.",
        "clone": "Make an exact copy of the Airbnb site.",
        "many_approvers": "My team will also review the design.",
        "not_final": "The requirements may change later.",
        "tech_buzzword": "Use AI and blockchain for it.",
    }

    def test_every_rule_fires_on_its_own_example(self):
        for key, text in self.CASES.items():
            keys = {f["key"] for f in insights.risk_flags(text)}
            self.assertIn(key, keys, text)
        self.assertEqual(set(self.CASES), {r[0] for r in insights.FLAG_RULES})

    def test_each_flag_quotes_the_clients_own_words(self):
        for text in self.CASES.values():
            for f in insights.risk_flags(text):
                self.assertIn(f["phrase"].lower(), text.lower())
                self.assertIn(f["phrase"].lower()[:10], f["quote"].lower())

    def test_a_calm_request_has_no_flags(self):
        text = "We need a 5 page website for our shop. Budget Rs 40,000. Deliver by 15 January 2027."
        self.assertEqual(insights.risk_flags(text), [])

    def test_flags_are_sorted_high_first_and_capped_per_rule(self):
        text = "Unlimited revisions. Unlimited changes. Unlimited edits. Use AI. It is just a small site."
        flags = insights.risk_flags(text)
        order = [insights.SEVERITY_ORDER[f["severity"]] for f in flags]
        self.assertEqual(order, sorted(order))
        self.assertLessEqual(sum(1 for f in flags if f["key"] == "unlimited"), insights.MAX_PER_RULE)
        self.assertEqual([f["id"] for f in flags], [f"r{i}" for i in range(1, len(flags) + 1)])


@override_settings(SECURE_SSL_REDIRECT=False)
class MessageDraftTests(TestCase):
    def test_standard_style_is_exactly_the_engine_text(self):
        for text in ALL_TEXTS:
            r = analyze(text)
            v = insights.question_variants(r)
            self.assertEqual(v["standard"]["all"]["text"], r["questions_text"], text)

    def test_high_only_keeps_only_high_priority_questions(self):
        r = analyze("Need an app. Cheap and simple.")
        v = insights.question_variants(r)
        high = [q for q in r["questions"] if q["priority"] == "High"]
        self.assertEqual(v["standard"]["high"]["text"], questions_text(high))
        self.assertLess(len(high), len(r["questions"]))

    def test_email_and_chat_contain_every_question(self):
        r = analyze("Build a modern website quickly")
        v = insights.question_variants(r)
        for style in ("email", "chat"):
            body = v[style]["all"]["text"]
            for q in r["questions"]:
                self.assertIn(q["text"], body, style)
        self.assertTrue(v["email"]["all"]["text"].startswith("Hello,"))
        self.assertIn("[Your name]", v["email"]["all"]["text"])
        self.assertIn("website", v["email"]["all"]["subject"])

    def test_nothing_open_gives_a_plain_message(self):
        r = analyze("Build a modern website quickly")
        r["questions"] = []
        v = insights.question_variants(r)
        self.assertIn("No open questions", v["email"]["all"]["text"])
        self.assertIn("details confirmed", v["email"]["all"]["subject"])


@override_settings(SECURE_SSL_REDIRECT=False)
class ReplyCheckTests(TestCase):
    def test_marker_and_reply_do_not_change_the_original_analysis_rules(self):
        base = "We need a website. It should look modern."
        combined = insights.add_reply(base, "The budget is 500 dollars.")
        self.assertIn(insights.REPLY_MARKER, combined)
        self.assertTrue(combined.startswith(base))

    def test_a_useful_reply_raises_the_score_and_resolves_checks(self):
        base = "We need a website. It should look modern."
        before = analyze(base)
        after = analyze(insights.add_reply(base, "Budget is Rs 20,000. Deadline is 10 January 2027. We will provide the logo."))
        p = insights.compare(before, after)
        self.assertGreater(p["delta"], 0)
        self.assertGreaterEqual(p["resolved"], 2)
        self.assertEqual(p["after_score"] - p["before_score"], p["delta"])
        names = {c["name"] for c in p["changes"]}
        self.assertIn("Budget", names)
        self.assertIn("Deadline", names)

    def test_a_reply_that_says_nothing_changes_nothing(self):
        base = "We need a website."
        p = insights.compare(analyze(base), analyze(insights.add_reply(base, "Thanks, will think about it.")))
        self.assertEqual(p["changes"], [])
        self.assertEqual(p["delta"], 0)

    def test_the_view_shows_what_changed(self):
        c = Client()
        resp = c.post(reverse("reviewer:recheck"), {"request_text": "We need a website.", "reply_text": "Budget is Rs 20,000."})
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode()
        self.assertIn("The client&#x27;s reply changed this", html)
        self.assertIn("Readiness went from", html)

    def test_too_short_or_empty_replies_are_refused(self):
        c = Client()
        for reply in ("", " ", "ok", "..."):
            resp = c.post(reverse("reviewer:recheck"), {"request_text": "We need a website.", "reply_text": reply})
            self.assertEqual(resp.status_code, 400, repr(reply))
            self.assertIn("Please paste the client", resp.content.decode())

    @override_settings(MAX_THREAD_CHARS=300)
    def test_the_combined_thread_is_length_limited(self):
        resp = Client().post(reverse("reviewer:recheck"), {"request_text": "We need a website. " * 10, "reply_text": "Budget is 5000. " * 20})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("together are too long", resp.content.decode())

    def test_recheck_needs_post_and_a_request(self):
        c = Client()
        self.assertEqual(c.get(reverse("reviewer:recheck")).status_code, 405)
        self.assertEqual(c.post(reverse("reviewer:recheck"), {"reply_text": "Budget is 5000."}).status_code, 400)


@override_settings(SECURE_SSL_REDIRECT=False)
class LanguageNoticeTests(TestCase):
    def test_note_names_the_language_the_request_was_read_as(self):
        self.assertIsNone(insights.language_note("en"))
        self.assertIn("Hindi", insights.language_note("hi")["text"])
        self.assertIn("Marathi", insights.language_note("mr")["text"])
        self.assertIn("Hinglish", insights.language_note("hinglish")["text"])

    def test_note_is_shown_and_the_text_is_not_changed(self):
        text = "मुझे एक वेबसाइट चाहिए जो आधुनिक दिखे और जल्दी बन जाए"
        html = Client().post(reverse("reviewer:review"), {"request_text": text}).content.decode()
        self.assertIn('id="lang-note"', html)
        self.assertIn("This request looks like Hindi", html)
        self.assertIn(text, html)

    def test_no_note_for_english(self):
        html = Client().post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly for my shop"}).content.decode()
        self.assertNotIn('id="lang-note"', html)


@override_settings(SECURE_SSL_REDIRECT=False)
class PageTests(TestCase):
    def setUp(self):
        self.client = Client()

    def review(self, text="Build a modern website quickly"):
        return self.client.post(reverse("reviewer:review"), {"request_text": text})

    def test_review_page_has_all_tabs_and_controls(self):
        html = self.review().content.decode()
        for needle in (
            'id="tab-review"', 'id="tab-risks"', 'id="tab-brief"', 'id="tab-checklist"', 'id="tab-questions"',
            'id="only-high"', 'id="subject-row"', 'id="wa-btn"', 'id="mail-btn"', 'id="print-btn"', 'id="reply-form"',
            'id="original-fold"', 'id="save-btn"', 'data-group-link=', 'id="variants-data"', 'id="generated-data"', 'id="original-data"',
        ):
            self.assertIn(needle, html, needle)

    def test_ids_the_script_needs_exist_in_the_page(self):
        import re
        from pathlib import Path

        js = (Path(__file__).resolve().parent.parent / "static" / "js" / "review.js").read_text(encoding="utf-8")
        html = self.review("We need a website with login. Budget is Rs 5000.").content.decode()
        for ident in set(re.findall(r'getElementById\("([\w-]+)"\)', js)):
            self.assertIn(f'id="{ident}"', html, ident)

    def test_every_group_section_the_strip_links_to_exists(self):
        import re

        html = self.review().content.decode()
        for key in re.findall(r'data-group-link="(\w+)"', html):
            self.assertIn(f'id="group-{key}"', html, key)

    def test_risks_tab_lists_flags_and_the_empty_message(self):
        html = self.review("I want unlimited revisions, and it is free work first.").content.decode()
        self.assertIn("Unlimited changes", html)
        self.assertIn("What to do", html)
        html = self.review("We need a 5 page website. Budget Rs 40,000. Deliver by 15 January 2027.").content.decode()
        self.assertIn("No risk phrases were found in this request.", html)

    def test_user_text_is_escaped_everywhere(self):
        evil = '<script>alert(1)</script> Build a "website" & <img src=x onerror=alert(2)>'
        html = self.review(evil).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x", html)
        # the JSON blocks must not be closable from inside the text either
        evil2 = "Build a website </script><script>alert(3)</script>"
        html = self.review(evil2).content.decode()
        self.assertNotIn("</script><script>alert(3)", html)

    def test_original_text_survives_exactly_in_the_json_block(self):
        text = "Build a modern website quickly.\n\nBudget: $50 & more <b>please</b>"
        html = self.review(text).content.decode()
        import re

        blob = re.search(r'<script id="original-data" type="application/json">(.*?)</script>', html, re.S).group(1)
        self.assertEqual(json.loads(blob)["text"], text)

    def test_saved_list_search_rows_and_empty_state(self):
        html = self.client.get(reverse("reviewer:saved")).content.decode()
        self.assertIn("Nothing saved yet.", html)
        for text in ("We need a website. Budget is Rs 5000.", "Need a logo within 5 days."):
            self.client.post(reverse("reviewer:save"), data=json.dumps({"text": text}), content_type="application/json")
        html = self.client.get(reverse("reviewer:saved")).content.decode()
        self.assertIn("We need a website.", html)
        self.assertIn("Need a logo within 5 days.", html)
        self.assertIn('data-confirm="Delete this saved brief?"', html)
        self.assertNotIn("Nothing saved yet.", html)

    def test_saved_pages_stay_private_to_the_browser(self):
        url = self.client.post(reverse("reviewer:save"), data=json.dumps({"text": "Build a website"}), content_type="application/json").json()["url"]
        other = Client()
        self.assertEqual(other.get(url).status_code, 404)
        self.assertEqual(other.post(url + "delete/").status_code, 404)
        self.assertEqual(Brief.objects.count(), 1)

    def test_saved_brief_keeps_edits_and_can_be_updated(self):
        data = {"text": "Build a website", "brief": "EDITED BRIEF", "checklist": "EDITED LIST", "questions": "EDITED Q"}
        out = self.client.post(reverse("reviewer:save"), data=json.dumps(data), content_type="application/json").json()
        html = self.client.get(out["url"]).content.decode()
        for s in ("EDITED BRIEF", "EDITED LIST", "EDITED Q"):
            self.assertIn(s, html)
        data.update(id=out["id"], brief="SECOND EDIT")
        again = self.client.post(reverse("reviewer:save"), data=json.dumps(data), content_type="application/json").json()
        self.assertEqual(again["id"], out["id"])
        self.assertEqual(Brief.objects.count(), 1)
        self.assertIn("SECOND EDIT", self.client.get(out["url"]).content.decode())

    def test_error_pages_use_the_site_layout(self):
        resp = self.client.get("/definitely/not/here/")
        self.assertEqual(resp.status_code, 404)
        html = resp.content.decode()
        self.assertIn("Page not found", html)
        self.assertIn('id="theme-toggle"', html)
        self.assertIn("Go to the home page", html)

    def test_language_menu_only_resends_the_text_for_unsaved_reviews(self):
        html = self.review("Build a website").content.decode()
        self.assertIn('name="request_text"', html.split('id="lang-form"')[1].split("</form>")[0])
        url = self.client.post(reverse("reviewer:save"), data=json.dumps({"text": "Build a website"}), content_type="application/json").json()["url"]
        html = self.client.get(url).content.decode()
        self.assertNotIn('name="request_text"', html.split('id="lang-form"')[1].split("</form>")[0])

    def test_edits_in_a_saved_brief_are_not_lost_to_the_language_switch(self):
        url = self.client.post(
            reverse("reviewer:save"),
            data=json.dumps({"text": "Build a website", "brief": "MY EDIT"}),
            content_type="application/json",
        ).json()["url"]
        self.client.post(reverse("reviewer:set_language"), {"lang": "hi", "next": url})
        self.assertIn("MY EDIT", self.client.get(url).content.decode())
