import json
import unittest
from pathlib import Path

from evaluate import baseline, evaluate, validate_url


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads((Path(__file__).parent / "fixtures/evaluation.json").read_text())

    def test_baseline(self):
        report = evaluate(self.cases, baseline)
        self.assertEqual(report["correct"], 6)
        self.assertEqual(report["accuracy"], 1)

    def test_invalid_output_is_counted(self):
        report = evaluate(self.cases, lambda _: "not-a-category")
        self.assertEqual(report["correct"], 0)
        self.assertEqual(report["invalid"], 6)
        self.assertNotIn("not-a-category", json.dumps(report))

    def test_reject_arbitrary_input_and_remote_endpoint(self):
        self.assertRaises(ValueError, evaluate, [{"reason": "raw-message", "expected": "health"}], baseline)
        self.assertRaises(ValueError, validate_url, "https://example.com:11434")
        self.assertEqual(validate_url("http://127.0.0.1:11434"), "http://127.0.0.1:11434")
