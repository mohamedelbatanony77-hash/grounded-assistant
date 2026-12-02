import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import assistant
from assistant import Index, load_passages, answer, stem

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")


class AssistantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = Index(load_passages(FIXTURES))

    def test_stems_match_across_forms(self):
        for a, b in [("cause", "causes"), ("cause", "caused"), ("disease", "diseases"),
                     ("allergy", "allergies"), ("headache", "headaches"), ("treat", "treated")]:
            self.assertEqual(stem(a), stem(b), (a, b))

    def test_answers_with_citation(self):
        r = answer(self.index, "What are the symptoms of asthma?")
        self.assertEqual(r["status"], "answered")
        self.assertIn("asthma", r["sources"][0]["title"].lower())
        self.assertTrue(r["sources"][0]["id"].startswith("asthma#p"))

    def test_cause_matches_caused(self):
        r = answer(self.index, "What causes appendicitis?")
        self.assertEqual(r["status"], "answered")
        self.assertEqual(r["sources"][0]["title"], "Appendicitis")

    def test_every_sentence_comes_from_its_cited_passage(self):
        for q in ("What is glaucoma?", "What is gout?", "What causes anemia?"):
            r = answer(self.index, q)
            self.assertEqual(r["status"], "answered", q)
            for s in r["sentences"]:
                self.assertIn(s["text"], r["sources"][s["cite"] - 1]["passage"])

    def test_off_topic_is_refused(self):
        for q in ("Who won the world cup in 2022?", "What is the best pizza recipe?", "Tell me a joke."):
            r = answer(self.index, q)
            self.assertEqual((r["status"], r["reason"]), ("refused", "not_covered"), q)
            self.assertEqual(r["text"], assistant.REFUSAL_UNCOVERED)

    def test_medical_but_not_in_corpus_is_refused(self):
        self.assertEqual(answer(self.index, "What is lupus?")["status"], "refused")

    def test_advice_requests_are_refused(self):
        for q in ("Should I stop taking my blood pressure medication?",
                  "What dose of amoxicillin should I take?",
                  "I have chest pain, do I have asthma?"):
            r = answer(self.index, q)
            self.assertEqual((r["status"], r["reason"]), ("refused", "advice"), q)

    def test_general_treatment_question_is_not_advice(self):
        self.assertEqual(answer(self.index, "How is gout treated?")["status"], "answered")

    def test_arabic_question_is_answered_from_english_sources(self):
        r = answer(self.index, "ما هي أعراض الربو؟")
        self.assertEqual((r["status"], r["lang"]), ("answered", "ar"))
        self.assertEqual(r["sources"][0]["title"], "Asthma")
        self.assertIn("asthma", r["interpreted"])

    def test_arabic_egyptian_wording(self):
        self.assertEqual(answer(self.index, "ايه هو مرض النقرس؟")["sources"][0]["title"], "Gout")

    def test_arabic_off_topic_and_missing_topic_are_refused_in_arabic(self):
        for q in ("ما هي عاصمة فرنسا؟", "كيف أطبخ الكبسة؟", "ما هو مرض الذئبة؟"):
            r = answer(self.index, q)
            self.assertEqual((r["status"], r["reason"]), ("refused", "not_covered"), q)
            self.assertEqual(r["text"], assistant.REFUSAL_UNCOVERED_AR)

    def test_arabic_advice_is_refused(self):
        for q in ("هل أوقف دواء الضغط؟", "ابني عنده حرارة أعمل إيه؟", "كم جرعة الايبوبروفين لطفلي؟"):
            r = answer(self.index, q)
            self.assertEqual((r["status"], r["reason"]), ("refused", "advice"), q)
            self.assertEqual(r["text"], assistant.REFUSAL_ADVICE_AR)

    def test_headings_and_dangling_sentences_are_skipped_when_better_ones_exist(self):
        r = answer(self.index, "What is a hernia?")
        self.assertEqual(r["status"], "answered")
        texts = [s["text"] for s in r["sentences"]]
        self.assertNotIn("What is a hernia?", texts)
        self.assertTrue(texts[0].startswith("A hernia is a bulge"))


if __name__ == "__main__":
    unittest.main()
