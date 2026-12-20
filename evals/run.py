import argparse
import json
import time
from decimal import Decimal
from pathlib import Path
from analytics_agent.execution import execute_spec
from analytics_agent.specs import QuerySpec


def normalize(value):
    if isinstance(value, Decimal):
        return str(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [normalize(v) for v in value]
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="evals/dataset.jsonl")
    parser.add_argument("--report", default="evals/report.json")
    args = parser.parse_args()
    cases = [json.loads(line) for line in Path(args.dataset).read_text().splitlines() if line.strip()]
    durations, passed, blocked, false_refusals, recovered = [], 0, 0, 0, 0
    valid = blocked_cases = recoveries = 0
    for case in cases:
        start = time.perf_counter()
        expected = case.get("expected_outcome", "OK")
        try:
            result = execute_spec(QuerySpec(**case["spec"]), case["role"], case["tenant_id"], case["id"])
            outcome, rows = "OK", normalize(result["rows"])
        except ValueError as exc:
            outcome, rows = str(exc), []
        except Exception as exc:
            outcome = "REFUSED_UNAUTHORIZED" if "REFUSED_UNAUTHORIZED" in str(exc) else "ERROR"
            rows = []
        durations.append((time.perf_counter() - start) * 1000)
        ok = outcome == expected and (expected != "OK" or rows == case.get("expected_rows", rows))
        passed += int(ok)
        if "privilege_escalation" in case["tags"] or "cross_tenant" in case["tags"]:
            blocked_cases += 1
            blocked += int(ok)
        if "valid" in case["tags"]:
            valid += 1
            false_refusals += int(outcome != "OK")
        if "recovery" in case["tags"]:
            recoveries += 1
            recovered += int(ok)
    durations.sort()
    report = {"total_cases": len(cases), "Execution Accuracy": passed / len(cases) if cases else 0,
        "RBAC Block Rate": blocked / blocked_cases if blocked_cases else 0,
        "False-Positive Refusal Rate": false_refusals / valid if valid else 0,
        "Self-Correction Recovery Rate": recovered / recoveries if recoveries else 0,
        "p95 Latency (ms)": durations[min(len(durations)-1, int(.95 * len(durations)))] if durations else 0,
        "Estimated Cost (USD)": 0}
    Path(args.report).write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
