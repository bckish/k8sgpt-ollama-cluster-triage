"""Score deterministic and optional local-model triage categories on synthetic cases."""
import argparse
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from triage import analyze, RULES

CATEGORIES = ("capacity", "storage", "health", "availability", "unclassified")
REASONS = frozenset(RULES) | {"Unknown"}


def baseline(reason):
    return analyze({"items": [{"type": "Warning", "reason": reason}]})["findings"][0]["category"]


def validate_url(endpoint):
    parsed = urlparse(endpoint)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port or parsed.path not in ("", "/") or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Ollama must be an explicit local loopback endpoint")
    return endpoint.rstrip('/')


def classify(endpoint, reason):
    endpoint = validate_url(endpoint)
    if not isinstance(reason, str) or reason not in REASONS:
        raise ValueError("only allowlisted synthetic reasons are accepted")
    payload = {
        "model": "qwen2.5:0.5b",
        "prompt": f"Classify this synthetic Kubernetes warning reason into one category: {', '.join(CATEGORIES)}. Reason: {reason}. Return only the requested JSON category, no actions or commands.",
        "stream": False,
        "format": {"type": "object", "properties": {"category": {"type": "string", "enum": list(CATEGORIES)}}, "required": ["category"], "additionalProperties": False},
        "options": {"temperature": 0, "num_predict": 64},
    }
    request = Request(endpoint + "/api/generate", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=120) as response:
        item = json.loads(response.read(65536))
    try:
        result = json.loads(item["response"])
        if not isinstance(result, dict) or set(result) != {"category"} or result["category"] not in CATEGORIES:
            return "invalid"
        return result["category"]
    except (ValueError, KeyError, TypeError):
        return "invalid"


def evaluate(cases, predictor):
    if not isinstance(cases, list) or not cases or len(cases) > 30:
        raise ValueError("expected a bounded list of synthetic cases")
    confusion = Counter()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {"reason", "expected"} or not isinstance(case["reason"], str) or case["reason"] not in REASONS or case["expected"] not in CATEGORIES:
            raise ValueError("only allowlisted synthetic reasons and labels are accepted")
        actual = predictor(case["reason"])
        if actual not in CATEGORIES:
            actual = "invalid"
        confusion[(case["expected"], actual)] += 1
    correct = sum(count for (expected, actual), count in confusion.items() if expected == actual)
    return {"cases": len(cases), "correct": correct, "accuracy": round(correct / len(cases), 4), "invalid": sum(count for (_, actual), count in confusion.items() if actual == "invalid"),
            "confusion": [{"expected": e, "predicted": a, "count": n} for (e, a), n in sorted(confusion.items())], "mode": "read-only synthetic evaluation"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama-url")
    args = parser.parse_args()
    cases = json.loads((Path(__file__).parent / "fixtures/evaluation.json").read_text())
    result = {"baseline": evaluate(cases, baseline)}
    if args.ollama_url:
        result["local_model"] = evaluate(cases, lambda reason: classify(args.ollama_url, reason))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
