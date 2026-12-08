import json

from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .engine import analyze
from .models import Brief
from .samples import SAMPLES
from .samples_fresh import FRESH


def group(result, key):
    return next(g for g in result["groups"] if g["key"] == key)


class EngineTests(TestCase):
    def test_problem_statement_example(self):
        r = analyze("Build a modern website quickly")
        self.assertEqual(group(r, "deliverable")["status"], "confirmed")
        design = group(r, "design")
        self.assertEqual(design["status"], "unclear")
        self.assertEqual(design["items"][0]["value"], "modern")
        self.assertIn("modern", design["items"][0]["quote"])
        self.assertEqual(group(r, "deadline")["status"], "unclear")
        for key in ("features", "pages", "budget", "content", "revisions", "platform", "done", "decision"):
            self.assertEqual(group(r, key)["status"], "missing", key)

    def test_missing_items_have_no_quote_and_confirmed_items_do(self):
        r = analyze("Need a logo within 5 days. Budget around $150.")
        for it in r["items"]:
            if it["status"] == "missing":
                self.assertEqual(it["quote"], "")
            else:
                self.assertTrue(it["quote"], it)

    def test_quote_text_exists_in_original(self):
        text = "We need a website with login and payment gateway. Deliver by 20 December 2026."
        r = analyze(text)
        flat = " ".join(r["text"].split())
        checked = 0
        for it in r["items"]:
            if it["status"] != "missing":
                checked += 1
                self.assertIn(it["quote"].rstrip("\u2026")[:40], flat)
                self.assertIn(it["value"].rstrip("\u2026")[:15].lower(), flat.lower())
        self.assertGreater(checked, 3)

    def test_brief_never_contains_unstated_values(self):
        r = analyze("Build a modern website quickly")
        brief = r["brief"]
        self.assertIn("Type: website", brief)
        self.assertIn("To be confirmed", brief)
        self.assertNotIn("Deadline: quickly", brief)
        self.assertNotIn("Design / branding: modern", brief)
        self.assertIn('(client wrote "quickly")', brief)

    def test_vague_terms_never_become_confirmed(self):
        r = analyze("It should be simple, modern, clean and ASAP. Cheap please.")
        vague = {"simple", "modern", "clean", "asap", "cheap"}
        confirmed = {i["value"].lower() for i in r["items"] if i["status"] == "confirmed"}
        self.assertFalse(vague & confirmed)
        unclear = {i["value"].lower() for i in r["items"] if i["status"] == "unclear"}
        self.assertTrue(vague <= unclear)

    def test_explicit_details_confirmed(self):
        r = analyze("5 pages. Budget is Rs 40,000. Due by Friday. 2 rounds of revisions. Built with Django.")
        for key in ("pages", "budget", "deadline", "revisions", "platform"):
            self.assertEqual(group(r, key)["status"], "confirmed", key)

    def test_client_supplied_logo_is_not_a_deliverable(self):
        r = analyze("I need a website. I will provide the logo and images.")
        types = [i["value"].lower() for i in group(r, "deliverable")["items"]]
        self.assertEqual(types, ["website"])
        self.assertEqual(group(r, "content")["status"], "confirmed")

    def test_questions_ordered_by_priority_and_copyable(self):
        r = analyze("Build a modern website quickly")
        tiers = [q["priority"] for q in r["questions"]]
        order = {"High": 0, "Medium": 1, "Low": 2}
        self.assertEqual(tiers, sorted(tiers, key=order.get))
        self.assertTrue(r["questions_text"].startswith("Hi!"))
        self.assertTrue(any("quickly" in q["text"] for q in r["questions"]))

    def test_no_questions_when_everything_confirmed(self):
        s = next(x for x in SAMPLES if x["title"] == "Detailed request")
        r = analyze(s["text"])
        self.assertLessEqual(len(r["questions"]), 2)

    def test_html_is_escaped(self):
        r = analyze('Build a <script>alert(1)</script> website quickly')
        self.assertNotIn("<script>", str(r["highlighted"]))
        self.assertIn("&lt;script&gt;", str(r["highlighted"]))

    def test_sample_set_matches_expected_labels(self):
        wrong = []
        total = 0
        for s in SAMPLES + FRESH:
            r = analyze(s["text"])
            for key, want in s["expect"].items():
                total += 1
                got = group(r, key)["status"]
                if got != want:
                    wrong.append((s["title"], key, want, got))
        self.assertEqual(wrong, [], f"{len(wrong)}/{total} labels differ")


# The suite must pass whether or not production HTTPS redirects are switched on in the environment.
@override_settings(SECURE_SSL_REDIRECT=False)
class ViewTests(TestCase):
    def setUp(self):
        self.c = Client()

    def test_home_page(self):
        r = self.c.get(reverse("reviewer:index"))
        self.assertContains(r, "Review request")

    def test_review_post_shows_original_and_labels(self):
        r = self.c.post(reverse("reviewer:review"), {"request_text": "Build a modern website quickly"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Original request")
        self.assertContains(r, "Confirmed")
        self.assertContains(r, "Unclear")
        self.assertContains(r, "Missing")
        self.assertContains(r, "To be confirmed")

    def test_review_get_redirects_home(self):
        self.assertRedirects(self.c.get(reverse("reviewer:review")), reverse("reviewer:index"))

    def test_empty_and_too_long_rejected(self):
        r = self.c.post(reverse("reviewer:review"), {"request_text": "  "})
        self.assertEqual(r.status_code, 400)
        r = self.c.post(reverse("reviewer:review"), {"request_text": "word " * 2000})
        self.assertEqual(r.status_code, 400)
        r = self.c.post(reverse("reviewer:review"), {"request_text": "12345 67890 !!!!"})
        self.assertEqual(r.status_code, 400)

    def _save(self, client, **extra):
        payload = {"text": "Build a modern website quickly", "brief": "my edited brief",
                   "checklist": "c", "questions": "q", **extra}
        return client.post(reverse("reviewer:save"), json.dumps(payload), content_type="application/json")

    def test_save_open_update_delete(self):
        r = self._save(self.c)
        self.assertEqual(r.status_code, 200)
        pk = r.json()["id"]
        page = self.c.get(reverse("reviewer:detail", args=[pk]))
        self.assertContains(page, "my edited brief")
        self._save(self.c, id=pk, brief="second edit")
        self.assertEqual(Brief.objects.count(), 1)
        self.assertEqual(Brief.objects.get().brief_text, "second edit")
        self.assertContains(self.c.get(reverse("reviewer:saved")), "Build a modern website quickly")
        self.c.post(reverse("reviewer:delete", args=[pk]))
        self.assertEqual(Brief.objects.count(), 0)

    def test_other_browser_cannot_open_or_delete(self):
        pk = self._save(self.c).json()["id"]
        other = Client()
        self.assertEqual(other.get(reverse("reviewer:detail", args=[pk])).status_code, 404)
        self.assertEqual(other.post(reverse("reviewer:delete", args=[pk])).status_code, 404)
        self.assertEqual(Brief.objects.count(), 1)
        # other browser saving with the same id creates its own copy, never overwrites
        self._save(other, id=pk, brief="hijack")
        self.assertEqual(Brief.objects.get(pk=pk).brief_text, "my edited brief")

    def test_save_validation(self):
        r = self.c.post(reverse("reviewer:save"), "not json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        r = self._save(self.c, text="x")
        self.assertEqual(r.status_code, 400)
        r = self._save(self.c, brief="a" * 30000)
        self.assertEqual(r.status_code, 400)

    def test_csrf_enforced_on_save(self):
        strict = Client(enforce_csrf_checks=True)
        r = strict.post(reverse("reviewer:save"), "{}", content_type="application/json")
        self.assertEqual(r.status_code, 403)

    def test_bad_id_and_nul_characters_do_not_crash(self):
        r = self._save(self.c, id="abc")
        self.assertEqual(r.status_code, 200)
        r = self._save(self.c, text="Build a website\x00 quickly", brief="a\x00b")
        self.assertEqual(r.status_code, 200)
        saved = Brief.objects.latest("pk")
        self.assertNotIn("\x00", saved.original_text + saved.brief_text)
        r = self.c.post(reverse("reviewer:review"), {"request_text": "Build a website\x00 quickly"})
        self.assertEqual(r.status_code, 200)



@override_settings(SECURE_SSL_REDIRECT=False)
class SessionStorageTests(TestCase):
    """Sessions live in the database (Neon in production), so each visitor's briefs stay separate."""

    def _save(self, client, text="Build a modern website quickly"):
        payload = {"text": text, "brief": "b", "checklist": "c", "questions": "q"}
        return client.post(reverse("reviewer:save"), json.dumps(payload), content_type="application/json")

    def test_session_row_is_stored_in_database_and_survives_a_new_client(self):
        from django.contrib.sessions.models import Session

        first = Client()
        pk = self._save(first).json()["id"]
        self.assertEqual(Session.objects.count(), 1)
        # A different Client object that presents the same cookie is the same visitor (new serverless instance).
        again = Client()
        again.cookies = first.cookies
        self.assertContains(again.get(reverse("reviewer:detail", args=[pk])), "Build a modern website quickly")
        self.assertContains(again.get(reverse("reviewer:saved")), "Build a modern website quickly")

    def test_two_visitors_never_see_each_others_briefs(self):
        a, b = Client(), Client()
        self._save(a, "Visitor A wants a bakery website")
        self._save(b, "Visitor B wants a gym app")
        self.assertContains(a.get(reverse("reviewer:saved")), "bakery")
        self.assertNotContains(a.get(reverse("reviewer:saved")), "gym app")
        self.assertContains(b.get(reverse("reviewer:saved")), "gym app")
        self.assertNotContains(b.get(reverse("reviewer:saved")), "bakery")

    def test_saved_briefs_per_session_are_capped(self):
        c = Client()
        with override_settings(MAX_SAVED_BRIEFS_PER_SESSION=2):
            self.assertEqual(self._save(c, "First website request").status_code, 200)
            self.assertEqual(self._save(c, "Second website request").status_code, 200)
            blocked = self._save(c, "Third website request")
            self.assertEqual(blocked.status_code, 400)
            self.assertIn("limit", blocked.json()["error"])
            # Updating an existing brief is still allowed at the cap.
            existing = Brief.objects.first().pk
            payload = {"id": existing, "text": "First website request", "brief": "edited", "checklist": "", "questions": ""}
            ok = c.post(reverse("reviewer:save"), json.dumps(payload), content_type="application/json")
            self.assertEqual(ok.status_code, 200)
        self.assertEqual(Brief.objects.count(), 2)
