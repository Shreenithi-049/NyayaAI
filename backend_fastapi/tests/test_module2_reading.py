import unittest
from app.services.module2 import analyze
from app.services.module2_reading import respond, short_answer, explanation, simplify

TEXT = ("The plaintiff produced Exhibit P1, an invoice to prove payment. "
        "The defendant challenged Exhibit P1. We admitted Exhibit P1. "
        "We did not rely on Exhibit P1. We relied on Exhibit P10. "
        "We find payment was not proved because the receipts were incomplete. "
        "The appeal is dismissed.")


class ReadingTests(unittest.TestCase):
    def test_translated_role_preserves_original_offsets(self):
        original = "अपील खारिज की जाती है।"
        def predict(rows, **kwargs):
            self.assertEqual(rows, [(0, "The appeal is dismissed.")])
            return {0: {"role": "RPC", "entities": [
                {"entity_group": "COURT", "start": 0, "end": 10}]}}
        result = analyze(original, "judgment", "hi", {"S0": "The appeal is dismissed."}, predict)
        source = result["sources"]["S0"]
        self.assertEqual(source["text"], original)
        self.assertTrue(source["role_from_translation"])
        self.assertEqual(source["predicted_role"], "RPC")
        self.assertFalse(any(e["method"] == "model" for e in result["entities"]))

    def test_ner_references_are_searchable_without_role_match(self):
        def predict(rows, **kwargs):
            self.assertEqual(rows, [(0, "A v. B applied IPC.")])
            return {0: {"role": "NONE", "entities": [
                {"entity_group": "PRECEDENT", "start": 0, "end": 6},
                {"entity_group": "STATUTE", "start": 15, "end": 18}]}}
        result = analyze("A v. B applied IPC.", "judgment", predictor=predict)
        for section in ("provisions", "precedents"):
            self.assertEqual(result["sections"][section], ["S0"])

    def test_topic_questions_require_matching_passages(self):
        result = analyze("Facts: the contract expired.\nThe trial court dismissed the suit.", "judgment")
        ids, basis = respond(result, "What was the procedural history?")
        self.assertEqual(basis, "excerpt")
        self.assertEqual([result["sources"][i]["text"] for i in ids], ["The trial court dismissed the suit."])
        self.assertEqual(respond(result, "Explain the legal reasoning."), ([], "unknown"))

    def setUp(self):
        self.result = analyze(TEXT,"judgment")

    def test_context_is_document_scoped(self):
        ids,basis = respond(self.result,"Who produced Exhibit P1?")
        self.assertEqual(basis,"event")
        self.assertEqual(len(ids),1)
        self.assertIn("plaintiff",self.result["sources"][ids[0]]["text"])
        follow,method = respond(self.result,"Did the court rely on it?",ids)
        self.assertEqual(method,"event")
        self.assertEqual(len(follow),1)
        self.assertEqual(short_answer(self.result,follow,method)[0]["text"],"The court did not rely on Exhibit P1.")
        self.assertEqual(respond(self.result,"Was Exhibit Z4 admitted?",ids)[0],[])
        self.assertEqual(respond(self.result,"Was the electronic evidence admitted?")[0],[])
        self.assertEqual(respond(self.result,"Was it admitted?",["not-in-document"])[0],[])

    def test_plain_language_preserves_qualifiers(self):
        self.assertEqual(simplify("The appeal is partly allowed."),"The appeal is partly allowed.")
        self.assertEqual(simplify("The petition is dismissed."),"The court rejected the petition.")
        self.assertIn("not proved",simplify("The payment is not proved."))
        for item in explanation(self.result):
            self.assertIn(item["source"],self.result["sources"])

    def test_demo_questions(self):
        for question,section in [
            ("What is the final decision?", "decision"),
            ("Why did the court make this decision?", "reasoning"),
            ("Which legal provisions are relevant?", "provisions"),
            ("What arguments were presented?", "arguments"),
        ]:
            keys,_ = respond(self.result,question)
            self.assertEqual(bool(keys),bool(self.result["sections"].get(section)))
            self.assertTrue(set(keys).issubset(self.result["sections"].get(section,[])))
        keys,_ = respond(self.result,"What evidence supports the decision?")
        self.assertTrue(keys)
        self.assertTrue(all("P10" in self.result["sources"][key]["text"] for key in keys))

    def test_numbered_order(self):
        result = analyze("(i) The instant petition is devoid of merits and is hereby dismissed.","judgment")
        self.assertTrue(respond(result,"What is the final decision?")[0])
        result = analyze("The applicant requested a decision.","judgment")
        self.assertEqual(respond(result,"What is the final decision?"), ([], "unknown"))

    def test_inline_order(self):
        text = "The court now passes the following: ORDER The petition is rejected."
        result = analyze(text,"judgment")
        keys,basis = respond(result,"What is the verdict?")
        self.assertEqual(result["sources"][keys[0]]["text"],"ORDER The petition is rejected.")
        self.assertEqual(basis,"excerpt")

    def test_model_and_rules_are_distinct(self):
        result = analyze("Section 4 applies.","judgment",predictor=lambda *a,**kw:{
            0:{"entities":[{"entity_group":"PROVISION","start":0,"end":9}],"role":"STA"}})
        self.assertEqual(result["entities"][0]["method"],"both")
        self.assertEqual(result["sources"]["S0"]["predicted_role"],"STA")
        self.assertEqual(self.result["mode"],"rules")
        self.assertFalse(any("predicted_role" in r for r in self.result["sources"].values()))
