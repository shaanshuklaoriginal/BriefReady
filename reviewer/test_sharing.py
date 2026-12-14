"""Tests for the private client answer link (Improvement 2)."""

import json
import re
from datetime import timedelta

from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse
from django.utils import timezone

from . import insights, multilingual as ml, sharing
from .engine import analyze
from .models import Brief, BriefVersion, ClientAnswer, ShareLink
from .test_i18n import stray_latin

REQUEST = "We need a website for our school with an admission form. It should look modern."


def save_brief(client, text=REQUEST):
    res = client.post(
        reverse("reviewer:save"),
        json.dumps({"id": "", "text": text, "brief": "b", "checklist": "c", "questions": "q"}),
        content_type="application/json",
    )
    return res.json()["id"]


def token_of(link_url):
    return re.search(r"/c/([A-Za-z0-9_-]+)/", link_url).group(1)


@override_settings(SECURE_SSL_REDIRECT=False)
class LinkLifecycleTests(TestCase):
    def setUp(self):
        self.owner = Client()
        self.bid = save_brief(self.owner)

    def make(self, **data):
        payload = {"days": 7, "lang": "en"}
        payload.update(data)
        return self.owner.post(reverse("reviewer:share_create", args=[self.bid]), payload)

    def test_create_redirects_to_the_brief_and_shows_a_copyable_link(self):
        res = self.make()
        self.assertEqual(res.status_code, 302)
        html = self.owner.get(res["Location"]).content.decode()
        self.assertIn('id="share-list"', html)
        url = re.search(r'id="share-url-\d+" value="([^"]+)"', html).group(1)
        self.assertIn("/c/", url)
        link = ShareLink.objects.get()
        self.assertEqual(link.brief_id, int(self.bid))
        self.assertGreater(len(link.token), 30)
        self.assertGreater(link.expires_at, timezone.now() + timedelta(days=6))
        self.assertIn("Not opened yet", html)

    def test_double_submit_reuses_the_same_link(self):
        self.make()
        self.make()
        self.assertEqual(ShareLink.objects.count(), 1)

    def test_different_language_or_questions_make_a_new_link_up_to_a_limit(self):
        self.make(lang="en")
        self.make(lang="hi")
        self.make(lang="mr")
        self.make(lang="en", only_high="on")
        self.assertEqual(ShareLink.objects.count(), 4)
        self.make(lang="hi", only_high="on")
        self.assertEqual(ShareLink.objects.count(), 5)
        res = self.make(lang="mr", only_high="on")
        self.assertEqual(res.status_code, 400)
        self.assertIn("maximum number of active client links", res.content.decode())
        self.assertEqual(ShareLink.objects.count(), 5)

    def test_bad_days_fall_back_to_the_default(self):
        self.make(days="999")
        self.assertLess(ShareLink.objects.get().expires_at, timezone.now() + timedelta(days=8))

    def test_nothing_to_ask_when_everything_is_confirmed(self):
        full = (
            "We need a website with login and online payment, 5 pages: home, shop, about, contact, blog. "
            "Needed by 15 March 2027. Done when the owner approves it in writing. We will send all text and photos. "
            "Budget is 50000 rupees. Hosted on Vercel with Django. We have a logo and brand colours. "
            "Two rounds of changes are included. The owner gives the final approval."
        )
        bid = save_brief(self.owner, full)
        res = self.owner.post(reverse("reviewer:share_create", args=[bid]), {"days": 7, "lang": "en"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("no open questions", res.content.decode())

    def test_revoke_stops_the_link(self):
        self.make()
        link = ShareLink.objects.get()
        res = self.owner.post(reverse("reviewer:share_revoke", args=[self.bid, link.pk]))
        self.assertEqual(res.status_code, 302)
        link.refresh_from_db()
        self.assertIsNotNone(link.revoked_at)
        gone = Client().get(reverse("reviewer:client", args=[link.token]))
        self.assertEqual(gone.status_code, 410)
        self.assertIn("cancelled", gone.content.decode())
        self.owner.post(reverse("reviewer:share_revoke", args=[self.bid, link.pk]))  # twice is fine

    def test_creating_requires_post_and_a_brief_of_your_own(self):
        self.assertEqual(self.owner.get(reverse("reviewer:share_create", args=[self.bid])).status_code, 405)
        stranger = Client()
        self.assertEqual(stranger.post(reverse("reviewer:share_create", args=[self.bid]), {"days": 7}).status_code, 404)
        self.make()
        link = ShareLink.objects.get()
        self.assertEqual(stranger.post(reverse("reviewer:share_revoke", args=[self.bid, link.pk])).status_code, 404)
        self.assertEqual(stranger.post(reverse("reviewer:share_check", args=[self.bid, link.pk])).status_code, 404)
        link.refresh_from_db()
        self.assertIsNone(link.revoked_at)

    def test_deleting_the_brief_deletes_links_and_answers(self):
        self.make()
        link = ShareLink.objects.get()
        sharing.save_answers(link, {"deadline": "15 March"})
        self.owner.post(reverse("reviewer:delete", args=[self.bid]))
        self.assertEqual((ShareLink.objects.count(), ClientAnswer.objects.count()), (0, 0))
        self.assertEqual(Client().get(reverse("reviewer:client", args=[link.token])).status_code, 404)


@override_settings(SECURE_SSL_REDIRECT=False)
class ClientPageTests(TestCase):
    def setUp(self):
        self.owner = Client()
        self.bid = save_brief(self.owner)
        self.owner.post(reverse("reviewer:share_create", args=[self.bid]), {"days": 7, "lang": "en"})
        self.link = ShareLink.objects.get()
        self.url = reverse("reviewer:client", args=[self.link.token])
        self.client_browser = Client()  # a different browser: no session, no login

    def test_client_opens_without_an_account_and_sees_only_the_questions(self):
        res = self.client_browser.get(self.url)
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertIn("A few questions before the work starts", html)
        for q in self.link.questions:
            self.assertIn(f'name="a_{q["key"]}"', html)
        self.assertNotIn("admission form", html)  # the request text is never shown
        self.assertNotIn(reverse("reviewer:saved"), html)  # no way into the rest of the site
        self.assertNotIn('href="/"', html)
        self.assertNotIn("sessionid", self.client_browser.cookies)

    def test_privacy_headers(self):
        res = self.client_browser.get(self.url)
        self.assertIn("no-store", res["Cache-Control"])
        self.assertIn("noindex", res["X-Robots-Tag"])
        self.assertEqual(res["Referrer-Policy"], "same-origin")  # not "no-referrer": that makes browsers send Origin: null and Django rejects the form
        self.assertIn('name="robots"', res.content.decode())

    def test_opening_is_recorded_once(self):
        self.client_browser.get(self.url)
        first = ShareLink.objects.get().opened_at
        self.assertIsNotNone(first)
        self.client_browser.get(self.url)
        self.assertEqual(ShareLink.objects.get().opened_at, first)

    def test_unknown_malformed_and_foreign_tokens(self):
        for token in ("x" * 32, "short", "a" * 70, "a-b_c" * 6):
            res = self.client_browser.get(reverse("reviewer:client", args=[token]))
            self.assertEqual(res.status_code, 404, token)
            self.assertIn("not valid", res.content.decode())
        self.assertEqual(self.client_browser.post(reverse("reviewer:client", args=["x" * 32]), {"a_deadline": "1 May"}).status_code, 404)

    def test_expired_link_is_gone_but_answers_stay_with_the_freelancer(self):
        sharing.save_answers(self.link, {"deadline": "15 March"})
        ShareLink.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        res = self.client_browser.get(self.url)
        self.assertEqual(res.status_code, 410)
        self.assertIn("expired", res.content.decode())
        self.assertEqual(self.client_browser.post(self.url, {"a_deadline": "20 March"}).status_code, 410)
        self.assertEqual(ClientAnswer.objects.get().answer, "15 March")
        html = self.owner.get(reverse("reviewer:detail", args=[self.bid])).content.decode()
        self.assertIn("Expired", html)
        self.assertIn("15 March", html)

    def test_answers_are_saved_and_shown_again(self):
        res = self.client_browser.post(self.url, {"a_deadline": "15 March", "a_budget": " $500 ", "a_unknown": "ignored"})
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res["Location"].endswith("?sent=1"))
        answers = dict(ClientAnswer.objects.values_list("group_key", "answer"))
        self.assertEqual(answers, {"deadline": "15 March", "budget": "$500"})
        page = self.client_browser.get(res["Location"]).content.decode()
        self.assertIn("Thank you", page)
        self.assertIn("15 March", page)

    def test_sending_twice_never_duplicates_and_blank_removes(self):
        data = {"a_deadline": "15 March"}
        self.client_browser.post(self.url, data)
        self.client_browser.post(self.url, data)
        self.assertEqual(ClientAnswer.objects.count(), 1)
        self.client_browser.post(self.url, {"a_deadline": "", "a_budget": "$300"})
        self.assertEqual(dict(ClientAnswer.objects.values_list("group_key", "answer")), {"budget": "$300"})

    def test_an_empty_form_is_rejected_and_keeps_existing_answers(self):
        self.client_browser.post(self.url, {"a_deadline": "15 March"})
        res = self.client_browser.post(self.url, {"a_deadline": "  ", "a_budget": ""})
        self.assertEqual(res.status_code, 400)
        self.assertIn("at least one question", res.content.decode())
        self.assertEqual(ClientAnswer.objects.count(), 1)

    def test_long_answers_are_cut_and_markup_is_escaped_everywhere(self):
        evil = "<script>alert(1)</script>" + "x" * 3000
        self.client_browser.post(self.url, {"a_deadline": evil})
        stored = ClientAnswer.objects.get().answer
        self.assertEqual(len(stored), sharing.MAX_ANSWER_CHARS)
        for page in (
            self.client_browser.get(self.url).content.decode(),
            self.owner.get(reverse("reviewer:detail", args=[self.bid])).content.decode(),
        ):
            self.assertNotIn("<script>alert(1)", page)
            self.assertIn("&lt;script&gt;alert(1)", page)

    def test_csrf_is_enforced_on_the_client_form(self):
        strict = Client(enforce_csrf_checks=True)
        res = strict.post(self.url, {"a_deadline": "1 May"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(ClientAnswer.objects.count(), 0)

    def test_page_language_follows_the_link_and_the_client_can_switch(self):
        hi = Client()
        self.owner.post(reverse("reviewer:share_create", args=[self.bid]), {"days": 7, "lang": "hi"})
        link = ShareLink.objects.get(lang="hi")
        html = hi.get(reverse("reviewer:client", args=[link.token])).content.decode()
        self.assertIn("काम शुरू होने से पहले कुछ सवाल", html)
        self.assertEqual(stray_latin(html, ["website", "modern"]), [])
        hi.post(reverse("reviewer:set_language"), {"lang": "mr", "next": reverse("reviewer:client", args=[link.token])})
        html = hi.get(reverse("reviewer:client", args=[link.token])).content.decode()
        self.assertIn("काम सुरू होण्यापूर्वी काही प्रश्न", html)
        self.assertEqual(stray_latin(html, ["website", "modern"]), [])

    def test_questions_are_the_ones_from_when_the_link_was_made(self):
        keys_before = [q["key"] for q in self.link.questions]
        brief = Brief.objects.get(pk=self.bid)
        brief.original_text = REQUEST + " Budget is $500. Needed by 3 March."
        brief.save()
        html = self.client_browser.get(self.url).content.decode()
        for key in keys_before:
            self.assertIn(f'name="a_{key}"', html)

    def test_quick_answer_buttons_are_offered_for_questions_that_have_them(self):
        html = self.client_browser.get(self.url).content.decode()
        self.assertIn('class="chip"', html)
        self.assertIn("I will send the text and photos.", html)


@override_settings(SECURE_SSL_REDIRECT=False)
class AnswersFlowTests(TestCase):
    def setUp(self):
        self.owner = Client()
        self.bid = save_brief(self.owner)
        self.owner.post(reverse("reviewer:share_create", args=[self.bid]), {"days": 7, "lang": "en"})
        self.link = ShareLink.objects.get()
        self.client_browser = Client()
        self.client_browser.post(
            reverse("reviewer:client", args=[self.link.token]),
            {"a_deadline": "15 March", "a_budget": "$500", "a_content": "I will send the text and photos.", "a_revisions": "2"},
        )

    def check(self):
        return self.owner.post(reverse("reviewer:share_check", args=[self.bid, self.link.pk]))

    def test_checking_answers_shows_what_they_settled_and_the_scope_guard_stays_quiet(self):
        res = self.check()
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertIn("settled", html)
        self.assertIn("Deadline: 15 March.", html)
        self.assertIn("Changes: 2 rounds of changes.", html)
        self.assertIn('data-source="answers"', html)
        self.assertIn(f'name="brief_id" value="{self.bid}"', html)

    def test_saving_after_checking_makes_a_new_version_of_the_same_brief(self):
        res = self.check()
        text = re.search(r'id="original-data"[^>]*>(.*?)</script>', res.content.decode(), re.S).group(1)
        original = json.loads(text)
        self.assertIn(insights.REPLY_MARKER, original["text"])
        saved = self.owner.post(
            reverse("reviewer:save"),
            json.dumps({"id": self.bid, "text": original["text"], "brief": "b2", "checklist": "c2", "questions": "q2", "source": "answers"}),
            content_type="application/json",
        ).json()
        self.assertEqual((saved["id"], saved["version"], saved["created"]), (int(self.bid), 2, True))
        self.assertEqual(BriefVersion.objects.get(brief_id=self.bid, number=2).kind, "answers")
        self.assertEqual(Brief.objects.count(), 1)

    def test_answers_already_in_the_request_are_not_added_twice(self):
        brief = Brief.objects.get(pk=self.bid)
        brief.original_text = insights.add_reply(brief.original_text, sharing.compose_reply(self.link, "en"))
        brief.save()
        res = self.check()
        self.assertIn("already part of the request", res.content.decode())

    def test_checking_with_no_answers_says_so(self):
        ClientAnswer.objects.all().delete()
        self.assertIn("has not answered yet", self.check().content.decode())

    def test_a_conflicting_answer_triggers_the_scope_guard(self):
        brief = Brief.objects.get(pk=self.bid)
        brief.original_text = REQUEST + " Needed by 1 February. Budget is $900."
        brief.save()
        html = self.check().content.decode()
        self.assertIn("Scope guard", html)
        self.assertIn("1 February", html)
        self.assertIn("15 March", html)

    def test_composed_reply_is_in_the_page_language(self):
        self.assertIn("Deadline: 15 March.", sharing.compose_reply(self.link, "en"))
        self.assertIn("डेडलाइन: 15 March.", sharing.compose_reply(self.link, "hi"))
        self.assertIn("डेडलाइन: 15 March.", sharing.compose_reply(self.link, "mr"))

    def test_bare_numbers_get_their_unit(self):
        ClientAnswer.objects.update_or_create(share=self.link, group_key="pages", defaults={"answer": "5"})
        self.assertIn("Pages: 5 pages.", sharing.compose_reply(self.link, "en"))
        self.assertIn("पेज: 5 पेज.", sharing.compose_reply(self.link, "hi"))
        self.assertIn("पाने: 5 पाने.", sharing.compose_reply(self.link, "mr"))


class QuickAnswerPhraseTests(SimpleTestCase):
    """Every one-tap answer must be understood by the review in the language it is written in."""

    BASE = {"en": "We need a project for our school.", "hi": "हमें अपने स्कूल के लिए एक प्रोजेक्ट चाहिए।", "mr": "आम्हाला आमच्या शाळेसाठी एक प्रोजेक्ट हवा."}

    def test_each_chip_confirms_its_check(self):
        for key, chips in sharing.CHIPS.items():
            for chip in chips:
                for lang, phrase in chip.items():
                    for base in (self.BASE[lang], self.BASE["en"]):
                        result = analyze(insights.add_reply(base, phrase))
                        status = next(g["status"] for g in result["groups"] if g["key"] == key)
                        self.assertEqual(status, "confirmed", f"{key} / {lang}: {phrase}")

    def test_chips_exist_in_all_three_languages(self):
        for chips in sharing.CHIPS.values():
            for chip in chips:
                self.assertEqual(set(chip), {"en", "hi", "mr"})

    def test_typical_labelled_answers_are_understood(self):
        cases = [
            ("en", "deadline", "15 March"), ("en", "budget", "$500"), ("en", "revisions", "three rounds"),
            ("en", "pages", "5"), ("en", "decision", "our principal"), ("en", "features", "login, payment and admin panel"),
            ("hi", "deadline", "15 मार्च"), ("hi", "budget", "50,000 रुपये"), ("hi", "pages", "5"),
            ("hi", "decision", "हमारे प्रिंसिपल"), ("hi", "features", "लॉगिन, पेमेंट और एडमिन पैनल"),
            ("mr", "deadline", "१५ मार्च"), ("mr", "budget", "५०,००० रुपये"), ("mr", "pages", "५"),
            ("mr", "decision", "आमचे मुख्याध्यापक"), ("mr", "features", "लॉगिन, पेमेंट आणि अॅडमिन पॅनल"),
        ]
        for lang, key, answer in cases:
            link = ShareLink(lang=lang, questions=[{"key": key, "priority": "High", "name": {}, "text": {}}])
            flat = answer
            unit = sharing.UNITS.get(key)
            if unit and re.fullmatch(r"\d+|[०-९]+", flat):
                flat = unit[lang].format(n=flat)
            line = f"{sharing.LABELS[lang][key]}: {flat}."
            result = analyze(insights.add_reply(self.BASE[lang], line))
            status = next(g["status"] for g in result["groups"] if g["key"] == key)
            self.assertEqual(status, "confirmed", line)

    def test_reply_marker_is_shared_between_modules(self):
        self.assertEqual(insights.REPLY_MARKER, ml.REPLY_MARKER)

    def test_a_hindi_reply_to_an_english_request_is_read_as_hindi(self):
        text = insights.add_reply("We need a website for a school.", "बजट 50,000 रुपये है और 15 मार्च तक चाहिए।")
        result = analyze(text)
        self.assertEqual(result["input_lang"], "hi")
        self.assertEqual(next(g["status"] for g in result["groups"] if g["key"] == "budget"), "confirmed")
        self.assertEqual(analyze("We need a website for a school. Budget 500 dollars.")["input_lang"], "en")
