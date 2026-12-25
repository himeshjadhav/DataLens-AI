"""Run a reproducible evaluation against a running DataLens API.

The case file should contain questions and independently verified expected
results. This script uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import statistics
import time
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def call_query(base_url: str, case: dict[str, Any], timeout: float) -> dict[str, Any]:
    payload = json.dumps({
        "question": case["question"],
        "dataset_id": case["dataset_id"],
        "context": case.get("context"),
    }).encode("utf-8")
    request = Request(
        f"{base_url.rstrip('/')}/api/query/run",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    started = time.perf_counter()
    try:
        with urlopen(request, timeout=timeout) as response:
            body = json.loads(response.read().decode("utf-8"))
            status = response.status
    except HTTPError as exc:
        status = exc.code
        try:
            body = json.loads(exc.read().decode("utf-8"))
        except (ValueError, OSError):
            body = {"error": str(exc)}
    except (URLError, TimeoutError, OSError) as exc:
        status = 0
        body = {"error": str(exc)}
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {"status": status, "elapsed_ms": round(elapsed_ms, 2), "body": body}


def find_column(row: dict[str, Any], expected_key: str) -> Any:
    expected_normalized = re.sub(r"[^a-z0-9]+", "", str(expected_key).casefold())
    for key, value in row.items():
        key_normalized = re.sub(r"[^a-z0-9]+", "", str(key).casefold())
        if key_normalized == expected_normalized:
            return value
    return _MISSING


_MISSING = object()


def values_match(actual: Any, expected: Any, tolerance: float) -> bool:
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        if isinstance(actual, bool):
            return False
        try:
            return math.isclose(float(actual), float(expected), rel_tol=tolerance, abs_tol=tolerance)
        except (TypeError, ValueError):
            return False
    if expected is None:
        return actual is None
    if isinstance(expected, str):
        return str(actual).strip().casefold() == expected.strip().casefold()
    return actual == expected


def compare_expected_rows(actual_rows: list[dict[str, Any]], expected_rows: list[dict[str, Any]], tolerance: float) -> bool:
    """Compare expected row fragments as an unordered multiset."""
    unmatched = list(actual_rows)
    for expected in expected_rows:
        match_index = None
        for index, actual in enumerate(unmatched):
            if all(
                (value := find_column(actual, key)) is not _MISSING
                and values_match(value, expected_value, tolerance)
                for key, expected_value in expected.items()
            ):
                match_index = index
                break
        if match_index is None:
            return False
        unmatched.pop(match_index)
    return True


def evaluate_case(case: dict[str, Any], result: dict[str, Any], tolerance: float) -> dict[str, Any]:
    body = result["body"] if isinstance(result["body"], dict) else {}
    error = body.get("error")
    table = body.get("table") or {}
    rows = table.get("rows") or [] if isinstance(table, dict) else []
    has_output = bool(body.get("sql") or table or body.get("answer"))
    execution_ok = 200 <= result["status"] < 300 and not error and has_output
    checks: dict[str, bool] = {}

    if "expected_row_count" in case:
        checks["row_count"] = len(rows) == case["expected_row_count"]
    if "expected_rows" in case:
        checks["expected_rows"] = compare_expected_rows(
            rows, case["expected_rows"], tolerance
        )
    if case.get("expected_sql_contains"):
        sql = str(body.get("sql") or "").casefold()
        checks["sql"] = all(str(part).casefold() in sql for part in case["expected_sql_contains"])

    result_scored = bool(checks)
    result_correct = all(checks.values()) if result_scored else None
    chart_requested = bool(case.get("expect_chart", False))
    chart_available = bool(body.get("charts") or body.get("chart_data"))
    chart_ok = chart_available if chart_requested else None
    passed = execution_ok and (result_correct is not False) and (chart_ok is not False)
    agent_trace = body.get("agent_trace") or {}
    pipeline_ms = agent_trace.get("total_ms") if isinstance(agent_trace, dict) else None
    # QueryCache returns the original response, including its original trace.
    # If that trace is much longer than this HTTP round trip, the trace belongs
    # to a cached execution and should not enter live stage timing averages.
    likely_cache_hit = bool(
        isinstance(pipeline_ms, (int, float))
        and pipeline_ms > result["elapsed_ms"] + max(1000, result["elapsed_ms"] * 0.5)
    )

    return {
        "id": case.get("id", case["question"]),
        "dataset_id": case["dataset_id"],
        "group": case.get("group", "ungrouped"),
        "question": case["question"],
        "http_status": result["status"],
        "execution_ok": execution_ok,
        "result_scored": result_scored,
        "result_correct": result_correct,
        "checks": checks,
        "chart_requested": chart_requested,
        "chart_ok": chart_ok,
        "latency_ms": result["elapsed_ms"],
        "pipeline_ms": pipeline_ms,
        "likely_cache_hit": likely_cache_hit,
        "parser_ms": agent_trace.get("parser_ms") if isinstance(agent_trace, dict) else None,
        "sql_gen_ms": agent_trace.get("sql_gen_ms") if isinstance(agent_trace, dict) else None,
        "executor_ms": agent_trace.get("executor_ms") if isinstance(agent_trace, dict) else None,
        "passed": passed,
        "error": error or (body.get("detail") if result["status"] >= 400 else None),
        "sql": body.get("sql"),
        "actual_rows": rows,
    }


def percentage(numerator: int, denominator: int) -> float | None:
    return round(numerator * 100 / denominator, 2) if denominator else None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path, help="JSON file containing evaluation cases")
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--output", type=Path, default=Path("evaluation-results.json"))
    parser.add_argument(
        "--retry-failures",
        action="store_true",
        help="Retry failed cases once and report the recovery rate",
    )
    args = parser.parse_args()

    data = json.loads(args.cases.read_text(encoding="utf-8"))
    cases = data.get("cases") if isinstance(data, dict) else data
    if not isinstance(cases, list) or not cases:
        parser.error("The case file must contain a non-empty list, or an object with a non-empty 'cases' list.")
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict) or not case.get("question") or not case.get("dataset_id"):
            parser.error(f"Case {index} must include 'question' and 'dataset_id'.")

    evaluated: list[dict[str, Any]] = []
    recoverable_failures = 0
    recovered = 0
    latencies: list[float] = []
    for case in cases:
        first_result = call_query(args.base_url, case, args.timeout)
        first = evaluate_case(case, first_result, float(case.get("numeric_tolerance", 1e-6)))
        latencies.append(first["latency_ms"])
        record = dict(first)
        record["retried"] = False
        if args.retry_failures and not first["passed"]:
            recoverable_failures += 1
            retry_result = call_query(args.base_url, case, args.timeout)
            retry = evaluate_case(case, retry_result, float(case.get("numeric_tolerance", 1e-6)))
            latencies.append(retry["latency_ms"])
            record["retry"] = retry
            record["retried"] = True
            record["recovered"] = retry["passed"]
            recovered += int(retry["passed"])
        evaluated.append(record)
        state = "PASS" if first["passed"] else "FAIL"
        print(f"{state:4} {first['id']} ({first['latency_ms']:.0f} ms)")

    execution_count = sum(case["execution_ok"] for case in evaluated)
    scored = [case for case in evaluated if case["result_scored"]]
    correct = sum(case["result_correct"] is True for case in scored)
    chart_cases = [case for case in evaluated if case["chart_requested"]]
    charts_ok = sum(case["chart_ok"] is True for case in chart_cases)
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_group: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for case in evaluated:
        by_dataset[case["dataset_id"]].append(case)
        by_group[case["group"]].append(case)
    sorted_latencies = sorted(latencies)
    p95_index = max(0, math.ceil(0.95 * len(sorted_latencies)) - 1) if sorted_latencies else 0
    uncached = [case for case in evaluated if not case["likely_cache_hit"]]
    pipeline_times = [case["pipeline_ms"] for case in uncached if isinstance(case["pipeline_ms"], (int, float))]
    parser_times = [case["parser_ms"] for case in uncached if isinstance(case["parser_ms"], (int, float))]
    sql_gen_times = [case["sql_gen_ms"] for case in uncached if isinstance(case["sql_gen_ms"], (int, float))]
    executor_times = [case["executor_ms"] for case in uncached if isinstance(case["executor_ms"], (int, float))]
    report = {
        "base_url": args.base_url,
        "total_cases": len(evaluated),
        "metrics": {
            "sql_execution_success_rate_pct": percentage(execution_count, len(evaluated)),
            "verified_result_accuracy_pct": percentage(correct, len(scored)),
            "verified_cases": len(scored),
            "chart_success_rate_pct": percentage(charts_ok, len(chart_cases)),
            "chart_cases": len(chart_cases),
            "average_response_time_ms": round(statistics.mean(latencies), 2) if latencies else None,
            "p95_response_time_ms": round(sorted_latencies[p95_index], 2) if sorted_latencies else None,
            "average_pipeline_time_ms": round(statistics.mean(pipeline_times), 2) if pipeline_times else None,
            "average_parser_time_ms": round(statistics.mean(parser_times), 2) if parser_times else None,
            "average_sql_generation_time_ms": round(statistics.mean(sql_gen_times), 2) if sql_gen_times else None,
            "average_executor_time_ms": round(statistics.mean(executor_times), 2) if executor_times else None,
            "likely_cached_responses": sum(case["likely_cache_hit"] for case in evaluated),
            "uncached_stage_timing_samples": len(pipeline_times),
            "dataset_coverage_pct": percentage(
                sum(all(item["passed"] for item in items) for items in by_dataset.values()),
                len(by_dataset),
            ),
            "datasets_tested": len(by_dataset),
            "recovery_rate_pct": percentage(recovered, recoverable_failures) if args.retry_failures else None,
            "recovery_attempts": recoverable_failures if args.retry_failures else 0,
        },
        "by_group": {
            group: {
                "cases": len(items),
                "pass_rate_pct": percentage(sum(item["passed"] for item in items), len(items)),
            }
            for group, items in sorted(by_group.items())
        },
        "cases": evaluated,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nDataLens evaluation")
    for name, value in report["metrics"].items():
        print(f"{name}: {value}")
    print(f"Detailed report: {args.output}")
    return 0 if all(case["passed"] for case in evaluated) else 1


if __name__ == "__main__":
    raise SystemExit(main())
