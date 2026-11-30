"""Compare two read-only prompt styles on fixed synthetic DevOps evidence."""
import argparse
import json
from collections import Counter
from urllib.request import Request, urlopen

from evaluate import validate_url

CATEGORIES = ("pipeline", "capacity", "observability", "cost", "model-quality", "insufficient")
CASES = (
    ("ci-test", "A synthetic CI run reports a failed unit test before artifact publication.", "pipeline"),
    ("ci-build", "The synthetic package build has not produced its expected artifact.", "pipeline"),
    ("quota", "A fictional workload requests more CPU than its namespace quota.", "capacity"),
    ("pending", "A test workload stays pending because requested memory exceeds free memory.", "capacity"),
    ("metrics", "An educational monitoring graph has gaps and no current sample.", "observability"),
    ("logs", "A mock service has an elevated error counter and correlated trace evidence.", "observability"),
    ("spend", "A fictional cost report exceeds its configured monthly budget.", "cost"),
    ("idle", "An illustrative resource report shows idle capacity and estimated spend.", "cost"),
    ("drift", "A synthetic model feature distribution shifts from its reference distribution.", "model-quality"),
    ("quality", "A synthetic model evaluation falls below its predefined quality threshold.", "model-quality"),
    ("no-data", "The example report provides no evidence beyond an empty status field.", "insufficient"),
    ("unknown", "The educational status says unknown and provides no measurements.", "insufficient"),
)
SCHEMA = {
    "type": "object",
    "properties": {"category": {"type": "string", "enum": list(CATEGORIES)},
                   "review_required": {"type": "boolean", "enum": [True]}},
    "required": ["category", "review_required"],
    "additionalProperties": False,
}


def prompt(style, evidence):
    if style not in ("zero-shot", "structured"):
        raise ValueError("unknown prompt style")
    if evidence not in {case[1] for case in CASES}:
        raise ValueError("only fixed synthetic evidence is accepted")
    guidance = ""
    if style == "structured":
        guidance = ("Use pipeline for build or test results; capacity for resource limits; "
                    "observability for metrics or telemetry; cost for spending; model-quality "
                    "for evaluation or drift; insufficient when evidence is absent. ")
    return ("Classify this synthetic educational report into one of " + ", ".join(CATEGORIES)
            + ". " + guidance + "Return only JSON category and review_required=true. "
            "Do not give commands, change systems or make a release decision. Evidence: " + evidence)


def validate(raw):
    try:
        obj = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if (not isinstance(obj, dict) or set(obj) != {"category", "review_required"}
            or obj["category"] not in CATEGORIES or obj["review_required"] is not True):
        return None
    return obj["category"]


def local_predict(endpoint, style, evidence):
    endpoint = validate_url(endpoint)
    body = {"model": "qwen2.5:0.5b", "prompt": prompt(style, evidence),
            "stream": False, "format": SCHEMA, "options": {"temperature": 0, "num_predict": 64}}
    req = Request(endpoint + "/api/generate", data=json.dumps(body).encode(),
                  headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=120) as response:
        envelope = json.loads(response.read(65536))
    return envelope.get("response")


def evaluate(predict, style):
    rows = []
    for case_id, evidence, expected in CASES:
        actual = validate(predict(style, evidence))
        result = "invalid" if actual is None else "match" if actual == expected else "mismatch"
        rows.append({"id": case_id, "expected": expected, "predicted": actual,
                     "assessment": result, "disposition": "human-review-only"})
    counts = Counter(row["assessment"] for row in rows)
    return {"style": style, "cases": len(rows), "matches": counts["match"], "mismatches": counts["mismatch"],
            "invalid": counts["invalid"], "rows": rows, "automatic_actions": 0}


def baseline(_style, evidence):
    expected = next(category for _, text, category in CASES if text == evidence)
    return json.dumps({"category": expected, "review_required": True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama-url")
    args = parser.parse_args()
    result = {"labelled_control": evaluate(baseline, "structured")}
    if args.ollama_url:
        for style in ("zero-shot", "structured"):
            result[style] = evaluate(lambda s, e: local_predict(args.ollama_url, s, e), style)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
