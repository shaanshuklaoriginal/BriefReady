"""Tests for version history and the scope-change guard (Improvement 3)."""

import json

from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse

from . import insights, scope, versions
from .engine import analyze
from .models import Brief, BriefVersion

BASE = (
    "We need an online store for my bakery with login, cart and online payment. 5 pages: home, shop, about, contact, blog. "
    "Budget is $800. Needed by 15 January. WordPress. Two rounds of changes. Photos from us. Blue and white colours. "
    "I approve everything."
)


def changes_by_group(before, after):
    result = scope.diff(analyze(before), analyze(after))
    return {c["group"]: c for c in result["changes"]}, result


class ScopeDiffTests(SimpleTestCase):
    def test_a_later_message_that_changes_confirmed_details_is_flagged_with_both_quotes(self):
        after = insights.add_reply(BASE, "Sorry, we now need it by 1 February and the budget is $1200. Also add chat support, three rounds of changes.")
        by_group, result = changes_by_group(BASE, after)
        for key in ("deadline", "budget", "revisions"):
            self.assertEqual(by_group[key]["kind"], "changed", key)
            self.assertEqual(by_group[key]["severity"], "High", key)
            self.assertTrue(by_group[key]["old"] and by_group[key]["new"], key)
        self.assertIn("15 January", by_group["deadline"]["old"][0]["quote"])
        self.assertIn("1 February", by_group["deadline"]["new"][0]["quote"])
        self.assertEqual(by_group["features"]["kind"], "added")
        self.assertEqual(by_group["features"]["severity"], "Medium")
        self.assertEqual(result["high"], 3)

    def test_same_value_written_differently_is_not_a_change(self):
        after = insights.add_reply(BASE, "Just confirming: January 15th is fine, a budget of $800 and 2 rounds of changes.")
        by_group, result = changes_by_group(BASE, after)
        self.assertEqual(result["guard"], [])
        self.assertNotIn("deadline", by_group)
        self.assertNotIn("budget", by_group)

    def test_something_newly_confirmed_is_information_not_a_warning(self):
        before = "We need a website for my shop with a contact form."
        after = insights.add_reply(before, "The budget is $500 and we need it by 3 March.")
        by_group, result = changes_by_group(before, after)
        self.assertEqual(by_group["budget"]["kind"], "added")
        self.assertEqual(by_group["budget"]["severity"], "Info")
        self.assertEqual(result["guard"], [])

    def test_removed_details_are_reported(self):
        by_group, _ = changes_by_group(BASE, "We need an online store for my bakery with login and cart. Budget is $800.")
        self.assertEqual(by_group["features"]["kind"], "removed")

    def test_amounts_dates_and_counts_are_normalised(self):
        self.assertEqual(scope.canon("budget", "Rs 80,000"), scope.canon("budget", "80 hazaar rupaye"))
        self.assertEqual(scope.canon("budget", "₹८०,०००"), scope.canon("budget", "80k"))
        self.assertEqual(scope.canon("deadline", "15 January"), scope.canon("deadline", "January 15th"))
        self.assertEqual(scope.canon("deadline", "१५ जानेवारीपर्यंत"), scope.canon("deadline", "15 जनवरी तक"))
        self.assertNotEqual(scope.canon("deadline", "15 January"), scope.canon("deadline", "16 January"))
        self.assertEqual(scope.canon("revisions", "Two rounds of changes"), scope.canon("revisions", "2 वेळा बदल"))

    def test_works_for_hindi(self):
        before = "मुझे वेबसाइट चाहिए। बजट 30000 रुपये है और 15 जनवरी तक चाहिए।"
        after = insights.add_reply(before, "अब बजट 50000 रुपये है और 1 फरवरी तक चाहिए।")
        by_group, result = changes_by_group(before, after)
        self.assertEqual(by_group["budget"]["kind"], "changed")
        self.assertEqual(by_group["deadline"]["kind"], "changed")
        self.assertEqual(result["high"], 2)

    def test_text_and_line_changes(self):
        changes = scope.text_changes("One. Two. Three.", "One. Three. Four.")
        self.assertEqual([(c["op"], c["text"]) for c in changes], [("removed", "Two."), ("added", "Four.")])
        self.assertEqual(scope.text_changes("Same.", "Same."), [])
        lines = scope.line_changes("a\nb\nc", "a\nc\nd")
        self.assertEqual([(c["op"], c["text"]) for c in lines], [("removed", "b"), ("added", "d")])


@override_settings(SECURE_SSL_REDIRECT=False)
class RecordTests(TestCase):
    def make(self, **kw):
        defaults = dict(session_key="s1", title="t", original_text=BASE, brief_text="b", checklist_text="c", questions_text="q")
        defaults.update(kw)
        return Brief.objects.create(**defaults)

    def test_first_save_is_version_one_and_an_identical_save_adds_nothing(self):
        brief = self.make()
        v, created = versions.record(brief)
        self.assertEqual((v.number, created, v.kind), (1, True, "saved"))
        v2, created2 = versions.record(brief)
        self.assertEqual((v2.number, created2), (1, False))
        self.assertEqual(brief.versions.count(), 1)

    def test_kinds_follow_what_changed(self):
        brief = self.make()
        versions.record(brief)
        brief.brief_text = "edited brief"
        brief.save()
        self.assertEqual(versions.record(brief)[0].kind, "edited")
        brief.original_text = insights.add_reply(BASE, "Budget is $900.")
        brief.save()
        self.assertEqual(versions.record(brief)[0].kind, "reply")
        brief.original_text = insights.add_reply(brief.original_text, "Deadline is 3 March.")
        brief.save()
        self.assertEqual(versions.record(brief, "answers")[0].kind, "answers")

    def test_line_endings_and_trailing_space_do_not_create_versions(self):
        brief = self.make(brief_text="a\nb")
        versions.record(brief)
        brief.brief_text = "a\r\nb  "
        brief.save()
        self.assertFalse(versions.record(brief)[1])

    def test_old_versions_are_pruned(self):
        brief = self.make()
        for i in range(versions.MAX_VERSIONS_PER_BRIEF + 5):
            brief.brief_text = f"edit {i}"
            brief.save()
            versions.record(brief)
        self.assertEqual(brief.versions.count(), versions.MAX_VERSIONS_PER_BRIEF)
        self.assertEqual(brief.versions.first().number, versions.MAX_VERSIONS_PER_BRIEF + 5)

    def test_restore_copies_an_old_version_and_keeps_the_current_one(self):
        brief = self.make()
        v1, _ = versions.record(brief)
        brief.original_text = insights.add_reply(BASE, "Budget is $900.")
        brief.save()
        versions.record(brief)
        v, created = versions.restore(brief, v1)
        brief.refresh_from_db()
        self.assertTrue(created)
        self.assertEqual(v.kind, "restored")
        self.assertEqual(brief.original_text, BASE)
        self.assertEqual(brief.versions.count(), 3)

    def test_deleting_a_brief_deletes_its_versions(self):
        brief = self.make()
        versions.record(brief)
        brief.delete()
        self.assertEqual(BriefVersion.objects.count(), 0)


@override_settings(SECURE_SSL_REDIRECT=False)
class VersionViewTests(TestCase):
    def setUp(self):
        self.client = Client()

    def save(self, client=None, **data):
        payload = {"id": "", "text": BASE, "brief": "brief", "checklist": "check", "questions": "q"}
        payload.update(data)
        return (client or self.client).post(reverse("reviewer:save"), json.dumps(payload), content_type="application/json")

    def test_save_reports_the_version_and_a_repeat_save_changes_nothing(self):
        first = self.save().json()
        self.assertEqual((first["version"], first["created"]), (1, True))
        again = self.save(id=first["id"]).json()
        self.assertEqual((again["version"], again["created"]), (1, False))
        edited = self.save(id=first["id"], brief="new brief").json()
        self.assertEqual((edited["version"], edited["created"]), (2, True))
        self.assertTrue(edited["versions_url"].endswith(f"/b/{first['id']}/versions/"))

    def test_recheck_of_a_saved_brief_warns_about_changes_and_saves_as_a_new_version(self):
        bid = self.save().json()["id"]
        reply = "Sorry, we now need it by 1 February and the budget is $1200."
        res = self.client.post(reverse("reviewer:recheck"), {"request_text": BASE, "reply_text": reply, "brief_id": bid})
        html = res.content.decode()
        self.assertEqual(res.status_code, 200)
        self.assertIn("Scope guard", html)
        self.assertIn("15 January", html)
        self.assertIn("1 February", html)
        self.assertIn(f'name="brief_id" value="{bid}"', html)
        self.assertIn("Save to keep this as a new version", html)
        combined = insights.add_reply(BASE, reply)
        saved = self.save(id=bid, text=combined).json()
        self.assertEqual((saved["id"], saved["version"], saved["created"]), (bid, 2, True))
        self.assertEqual(Brief.objects.count(), 1)

    def test_recheck_of_an_unsaved_review_still_shows_the_guard(self):
        reply = "Actually the budget is $2000."
        html = self.client.post(reverse("reviewer:recheck"), {"request_text": BASE, "reply_text": reply}).content.decode()
        self.assertIn("Scope guard", html)
        self.assertIn("Save to keep this updated review as a new saved brief", html)

    def test_recheck_ignores_someone_elses_brief_id(self):
        other = Client()
        bid = self.save(client=other).json()["id"]
        html = self.client.post(reverse("reviewer:recheck"), {"request_text": BASE, "reply_text": "The budget is $2000.", "brief_id": bid}).content.decode()
        self.assertIn('name="brief_id" value=""', html)

    def test_recheck_rejects_an_empty_reply_but_keeps_the_brief(self):
        bid = self.save().json()["id"]
        res = self.client.post(reverse("reviewer:recheck"), {"request_text": BASE, "reply_text": " ", "brief_id": bid})
        self.assertEqual(res.status_code, 400)
        self.assertIn(f'name="brief_id" value="{bid}"', res.content.decode())

    def test_version_history_page_lists_and_compares(self):
        bid = self.save().json()["id"]
        newer = insights.add_reply(BASE, "Now the budget is $1200 and we need it by 1 February.")
        self.save(id=bid, text=newer, source="answers")
        page = self.client.get(reverse("reviewer:versions", args=[bid]))
        html = page.content.decode()
        self.assertEqual(page.status_code, 200)
        self.assertIn('id="compare-result"', html)
        self.assertIn("Scope guard", html)
        self.assertIn("Link answers added", html)
        self.assertIn("Version 2", html)
        self.assertEqual(html.count('class="btn sm" type="submit">Use this version'), 1)

    def test_compare_checks_its_inputs(self):
        bid = self.save().json()["id"]
        self.save(id=bid, brief="other")
        url = reverse("reviewer:versions", args=[bid])
        self.assertIn("two different versions", self.client.get(url, {"a": 1, "b": 1}).content.decode())
        self.assertIn("two versions of this brief", self.client.get(url, {"a": 1, "b": 99}).content.decode())
        self.assertIn("two versions of this brief", self.client.get(url, {"a": "x", "b": "y"}).content.decode())
        self.assertEqual(self.client.get(url, {"a": 2, "b": 1}).status_code, 200)

    def test_single_version_page_explains_how_versions_appear(self):
        bid = self.save().json()["id"]
        html = self.client.get(reverse("reviewer:versions", args=[bid])).content.decode()
        self.assertIn("A new version is stored each time", html)
        self.assertNotIn('id="compare-form"', html)

    def test_diff_output_is_escaped(self):
        bid = self.save().json()["id"]
        self.save(id=bid, text=BASE + "\n\n<script>alert(1)</script> Budget is $5.")
        html = self.client.get(reverse("reviewer:versions", args=[bid])).content.decode()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)", html)

    def test_restore_is_post_only_and_creates_a_new_version(self):
        bid = self.save().json()["id"]
        self.save(id=bid, text=insights.add_reply(BASE, "Budget is $900."))
        url = reverse("reviewer:restore", args=[bid, 1])
        self.assertEqual(self.client.get(url).status_code, 405)
        res = self.client.post(url)
        self.assertEqual(res.status_code, 302)
        brief = Brief.objects.get(pk=bid)
        self.assertEqual(brief.original_text, BASE)
        self.assertEqual(brief.versions.count(), 3)
        self.assertEqual(self.client.post(reverse("reviewer:restore", args=[bid, 99])).status_code, 404)

    def test_other_sessions_cannot_see_or_restore_versions(self):
        bid = self.save().json()["id"]
        self.save(id=bid, brief="changed")
        other = Client()
        other.get(reverse("reviewer:index"))
        self.assertEqual(other.get(reverse("reviewer:versions", args=[bid])).status_code, 404)
        self.assertEqual(other.post(reverse("reviewer:restore", args=[bid, 1])).status_code, 404)

    def test_saved_brief_page_warns_when_the_newest_version_changed_details(self):
        bid = self.save().json()["id"]
        self.save(id=bid, text=insights.add_reply(BASE, "Now the budget is $1200."))
        html = self.client.get(reverse("reviewer:detail", args=[bid])).content.decode()
        self.assertIn('id="last-change"', html)
        self.assertIn("Version 2 changed", html)
        calm = self.save(text="We need a landing page for our dentist clinic.").json()["id"]
        self.assertNotIn('id="last-change"', self.client.get(reverse("reviewer:detail", args=[calm])).content.decode())

    def test_saved_list_shows_version_counts(self):
        bid = self.save().json()["id"]
        self.save(id=bid, brief="second")
        html = self.client.get(reverse("reviewer:saved")).content.decode()
        self.assertIn("2 versions", html)
        self.assertIn(f"/b/{bid}/versions/", html)

    def test_pages_work_in_hindi_and_marathi(self):
        bid = self.save().json()["id"]
        self.save(id=bid, text=insights.add_reply(BASE, "Now the budget is $1200."))
        for code, word in (("hi", "संस्करण"), ("mr", "आवृत्ती")):
            self.client.cookies["br_lang"] = code
            html = self.client.get(reverse("reviewer:versions", args=[bid])).content.decode()
            self.assertIn(word, html)
            self.assertNotIn("Version history", html)
