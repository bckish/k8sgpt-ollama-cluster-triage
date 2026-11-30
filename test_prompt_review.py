import json
import unittest

from prompt_review import CASES, baseline, evaluate, prompt, validate


class PromptReviewTests(unittest.TestCase):
    def test_labelled_control(self):
        report = evaluate(baseline, "structured")
        self.assertEqual(report["matches"], 12)
        self.assertEqual(report["automatic_actions"], 0)
        self.assertTrue(all(r["disposition"] == "human-review-only" for r in report["rows"]))

    def test_mismatch_and_invalid(self):
        report = evaluate(lambda *_: '{"category":"cost","review_required":true}', "zero-shot")
        self.assertEqual(report["matches"], 2)
        self.assertEqual(report["mismatches"], 10)
        invalid = evaluate(lambda *_: '{"category":"cost","review_required":false}', "structured")
        self.assertEqual(invalid["invalid"], 12)
        self.assertTrue(all(r["predicted"] is None for r in invalid["rows"]))

    def test_strict_schema_and_fixed_input(self):
        for bad in ('{"category":"other","review_required":true}', '{"category":"cost","review_required":true,"extra":"text"}', 'unstructured text'):
            self.assertIsNone(validate(bad))
        self.assertEqual(validate(json.dumps({"category": "cost", "review_required": True})), "cost")
        self.assertRaises(ValueError, prompt, "structured", "arbitrary input")
        self.assertRaises(ValueError, prompt, "unknown", CASES[0][1])

    def test_styles(self):
        self.assertNotEqual(prompt("zero-shot", CASES[0][1]), prompt("structured", CASES[0][1]))
        for style in ("zero-shot", "structured"):
            self.assertIn("review_required=true", prompt(style, CASES[0][1]))
