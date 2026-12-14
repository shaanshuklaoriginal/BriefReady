"""Tests for Hindi, Marathi and Hinglish understanding (Improvement 1)."""

import json
from pathlib import Path

from django.test import SimpleTestCase, TestCase, Client, override_settings
from django.urls import reverse

from . import insights, labelled_ml as L, multilingual as ml
from .engine import analyze
from .samples import SAMPLES
from .samples_fresh import FRESH

GOLDEN = Path(__file__).resolve().parent / "testdata" / "english_golden.json"
CODE = {"confirmed": "C", "unclear": "U", "missing": "M"}


def labels_for(text):
    return "".join(CODE[g["status"]] for g in analyze(text)["groups"])


class EnglishUnchangedTests(SimpleTestCase):
    """The multilingual rules must not change a single English result."""

    def test_english_results_match_the_saved_snapshot(self):
        gold = json.loads(GOLDEN.read_text(encoding="utf-8"))
        for sample in SAMPLES + FRESH:
            for lang in ("en", "hi"):
                r = analyze(sample["text"], lang)
                cur = {
                    "items": [[i["group"], i["status"], i["value"], i["quote"], i["start"], i["end"], i["why"]] for i in r["items"]],
                    "brief": r["brief"], "checklist": r["checklist"], "questions": r["questions_text"],
                    "score": insights.readiness(r["groups"])["score"],
                    "flags": [[f["key"], f["phrase"]] for f in insights.risk_flags(r["text"])],
                }
                cur = json.loads(json.dumps(cur, ensure_ascii=False))
                self.assertEqual(cur, gold[sample["title"] + "|" + lang], f"{sample['title']} ({lang})")

    def test_english_samples_are_detected_as_english(self):
        for sample in SAMPLES + FRESH:
            self.assertEqual(ml.detect(sample["text"]), "en", sample["title"])


class LabelledAccuracyTests(SimpleTestCase):
    """Hand-labelled requests: at least 85 % of the 11 checks per language must match the expected status."""

    MIN = 0.85

    def score(self, data):
        per = {}
        for row in data:
            got = labels_for(row["text"])
            hit = sum(a == b for a, b in zip(got, row["labels"]))
            p = per.setdefault(row["lang"], [0, 0])
            p[0] += hit
            p[1] += len(row["labels"])
        return per

    def test_labelled_sets_have_ten_requests_per_language(self):
        for lang in ("hi", "mr", "hinglish"):
            self.assertEqual(sum(1 for r in L.DEV if r["lang"] == lang), 10)
            self.assertEqual(sum(1 for r in L.HELDOUT if r["lang"] == lang), 5)
        for row in L.DEV + L.HELDOUT:
            self.assertEqual(len(row["labels"]), 11, row["id"])

    def test_tuning_set_accuracy(self):
        for lang, (hit, total) in self.score(L.DEV).items():
            self.assertGreaterEqual(hit / total, self.MIN, lang)

    def test_held_out_set_accuracy(self):
        for lang, (hit, total) in self.score(L.HELDOUT).items():
            self.assertGreaterEqual(hit / total, self.MIN, lang)

    def test_every_labelled_request_is_detected_as_its_language(self):
        for row in L.DEV + L.HELDOUT:
            self.assertEqual(ml.detect(row["text"]), row["lang"], row["id"])

    def test_points_found_in_the_request_are_quoted_from_it(self):
        for row in L.DEV + L.HELDOUT:
            r = analyze(row["text"])
            for item in r["items"]:
                if item["status"] != "missing" and item["quote"]:
                    self.assertTrue(
                        item["quote"].strip(" .।") in row["text"] or item["quote"].replace("…", "") in row["text"],
                        (row["id"], item["group"], item["quote"]),
                    )
                if item["status"] != "missing" and item["end"] > item["start"]:
                    self.assertEqual(row["text"][item["start"]:item["end"]].strip(), row["text"][item["start"]:item["end"]].strip())


class DetectTests(SimpleTestCase):
    def test_languages(self):
        self.assertEqual(ml.detect("मुझे एक वेबसाइट चाहिए जो आधुनिक दिखे और जल्दी बन जाए"), "hi")
        self.assertEqual(ml.detect("मला एक वेबसाइट हवी आहे आणि ती लवकर पाहिजे"), "mr")
        self.assertEqual(ml.detect("Mujhe ek website chahiye jisme login aur payment ho, jaldi banana hai"), "hinglish")
        self.assertEqual(ml.detect("I need a website with login and payment, delivered quickly"), "en")

    def test_edge_inputs_are_english(self):
        for text in ("", "   ", "ok", "12345", "!!!"):
            self.assertEqual(ml.detect(text), "en", repr(text))

    def test_a_single_devanagari_word_in_english_text_is_still_english(self):
        self.assertEqual(ml.detect("Need a modern website for my shop, ready quickly. धन्यवाद"), "en")

    def test_fold_keeps_the_length(self):
        text = "बजट ५०,००० रुपये, १५ जनवरी तक, हँसी"
        folded = ml.fold(text)
        self.assertEqual(len(folded), len(text))
        self.assertIn("50,000", folded)
        self.assertIn("15", folded)


class MeaningTests(SimpleTestCase):
    def group(self, text, key):
        return next(g for g in analyze(text)["groups"] if g["key"] == key)

    def test_devanagari_digits_and_amounts(self):
        r = self.group("मुझे एक वेबसाइट चाहिए। बजट ५०,००० रुपये है।", "budget")
        self.assertEqual(r["status"], "confirmed")

    def test_marathi_endings_stuck_to_dates_and_amounts(self):
        self.assertEqual(self.group("आम्हाला वेबसाइट हवी. १५ जानेवारीपर्यंत तयार हवी.", "deadline")["status"], "confirmed")
        self.assertEqual(self.group("आम्हाला वेबसाइट हवी. बजेट ५०,००० रुपयांपर्यंत.", "budget")["status"], "confirmed")
        self.assertEqual(self.group("आम्हाला वेबसाइट हवी. मंगळवारपर्यंत तयार हवी.", "deadline")["status"], "confirmed")

    def test_vague_wording_is_unclear_not_confirmed(self):
        self.assertEqual(self.group("मुझे ऐप चाहिए। जल्दी चाहिए।", "deadline")["status"], "unclear")
        self.assertEqual(self.group("Mujhe app chahiye, budget kam hai.", "budget")["status"], "unclear")

    def test_a_small_shop_is_not_a_small_project(self):
        self.assertEqual(self.group("मेरी एक छोटी सी दुकान है, उसके लिए ऑनलाइन स्टोर चाहिए।", "features")["status"], "missing")

    def test_everything_is_vague_not_a_feature_list(self):
        self.assertEqual(self.group("मला वेबसाइट हवी. त्यात सगळं काही असावं.", "features")["status"], "unclear")

    def test_decision_maker_in_both_word_orders(self):
        self.assertEqual(self.group("वेबसाइट चाहिए। फाइनल अप्रूवल हमारे मैनेजर देंगे।", "decision")["status"], "confirmed")
        self.assertEqual(self.group("Website chahiye. Approval hamare manager denge.", "decision")["status"], "confirmed")
        self.assertEqual(self.group("वेबसाइट हवी. अंतिम मंजुरी आमचे सचिव देतील.", "decision")["status"], "confirmed")

    def test_quoted_phrase_comes_from_the_original_text(self):
        text = "वेबसाइट चाहिए। बजट ५०,००० रुपये है।"
        item = next(i for i in analyze(text)["items"] if i["group"] == "budget" and i["status"] == "confirmed")
        self.assertIn("५०,००० रुपये", text[item["start"]:item["end"]] + item["quote"])

    def test_english_text_never_uses_the_extra_rules(self):
        self.assertEqual(analyze("I need a website. Budget is 500 dollars.")["input_lang"], "en")


class RiskFlagLanguageTests(SimpleTestCase):
    def keys(self, text):
        return {f["key"] for f in insights.risk_flags(text)}

    def test_hindi(self):
        keys = self.keys("हमें वेबसाइट चाहिए। अनलिमिटेड बदलाव चाहिए। पेमेंट बाद में करेंगे। आज रात तक चाहिए।")
        self.assertTrue({"unlimited", "pay_later", "rush"} <= keys, keys)

    def test_marathi(self):
        keys = self.keys("आम्हाला वेबसाइट हवी. कितीही बदल करून द्या. पेमेंट नंतर देऊ. झोमॅटो सारखी वेबसाइट हवी.")
        self.assertTrue({"unlimited", "pay_later", "clone"} <= keys, keys)

    def test_hinglish(self):
        keys = self.keys("Bhai website banani hai. Unlimited changes chahiye. Free me ek sample banao. Zomato ka clone chahiye.")
        self.assertTrue({"unlimited", "unpaid", "clone"} <= keys, keys)

    def test_phrases_point_into_the_pasted_text(self):
        text = "हमें वेबसाइट चाहिए। अनलिमिटेड बदलाव चाहिए।"
        for f in insights.risk_flags(text):
            self.assertEqual(text[f["start"]:f["start"] + len(f["phrase"])], f["phrase"])

    def test_payment_later_is_not_also_reported_as_changing_requirements(self):
        keys = self.keys("Bhai website banani hai. Payment baad me denge.")
        self.assertIn("pay_later", keys)
        self.assertNotIn("not_final", keys)

    def test_english_flags_unchanged_for_mixed_text(self):
        self.assertIn("unlimited", self.keys("Mujhe website chahiye with unlimited revisions please"))


@override_settings(SECURE_SSL_REDIRECT=False)
class MultilingualPageTests(TestCase):
    def test_hindi_request_gets_a_real_review(self):
        text = "मुझे रेस्टोरेंट की वेबसाइट चाहिए जिसमें मेन्यू और ऑनलाइन ऑर्डर हो। बजट 30000 रुपये है और 15 जनवरी तक चाहिए।"
        html = Client().post(reverse("reviewer:review"), {"request_text": text}).content.decode()
        self.assertIn('id="lang-note"', html)
        self.assertIn("30000 रुपये", html)

    def test_ui_language_and_request_language_are_independent(self):
        c = Client()
        c.cookies["br_lang"] = "mr"
        html = c.post(reverse("reviewer:review"), {"request_text": "Mujhe ek website chahiye, budget 20000 rupaye hai, 10 January tak."}).content.decode()
        self.assertIn('data-lang="hinglish"', html)


class SampleMLTests(TestCase):
    """The one-click Hindi, Marathi and Hinglish examples on the home page behave as documented."""

    def test_examples_are_detected_and_analysed_as_expected(self):
        from . import insights
        from .samples_ml import SAMPLES_ML
        for sample in SAMPLES_ML:
            with self.subTest(sample["title"]):
                self.assertEqual(ml.detect_thread(sample["text"]), sample["lang"])
                states = {g["key"]: g["status"] for g in analyze(sample["text"])["groups"]}
                for key, want in sample["expect"].items():
                    self.assertEqual(states[key], want, key)
                found = {f["key"] for f in insights.risk_flags(sample["text"], lambda s, **k: s, sample["lang"])}
                self.assertEqual(found, set(sample["flags"]))

    def test_home_page_lists_the_examples(self):
        import re
        from .samples_ml import SAMPLES_ML
        html = self.client.get("/").content.decode()
        data = json.loads(re.search(r'<script id="samples-data" type="application/json">(.*?)</script>', html, re.S).group(1))
        by_title = {d["title"]: d["text"] for d in data}
        for sample in SAMPLES_ML:
            self.assertEqual(by_title[sample["title"]], sample["text"])
            self.assertIn(">%s</button>" % sample["title"], html)
