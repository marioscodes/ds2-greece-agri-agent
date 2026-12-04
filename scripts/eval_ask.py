"""Evaluate a running /api/ask against the real snapshot.

Run once per server configuration. Use --expect-mode to verify the planner
used for answered cases. Regenerate snapshot-derived expectations with
--regen-expectations, which runs locally without an API server.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import httpx
import yaml
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from contracts.models import AskRequest, AskResponse, BundleState, SimulationResult, ToolError
from services.preprocess import tools

QUESTIONS = ROOT / "evals" / "ask_questions.yaml"
SNAPSHOT = ROOT / "data" / "snapshots" / "latest"
BUDGET_MS = 3000
SIM_FACT = r"\.sim\.\d+(?:_\d+)?\.(?:planned_mm|delta_m3|delta_eur|hours|baseline_mm|area_ha|horizon_days)"
VERDICT_WORDS = {
    "CHECK_SENSOR": {
        "en": ["check sensor", "check the sensor", "check probe", "check the probe", "sensor fault"],
        "el": ["έλεγχος αισθητήρα", "ελέγξτε τον αισθητήρα", "πρόβλημα αισθητήρα"],
    },
    "WATER": {"en": ["irrigate", "needs water", "water the"],
              "el": ["ποτίστε", "χρειάζεται πότισμα"]},
    "NO_WATER": {"en": ["no water", "no irrigation", "do not irrigate"],
                 "el": ["δεν χρειάζεται πότισμα", "χωρίς πότισμα", "μην ποτίσετε"]},
}


def read_questions() -> list[dict]:
    return yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))


def regenerate(cases: list[dict]) -> None:
    with patch.dict(os.environ, DATA_SOURCE="snapshot", SNAPSHOT_DIR=str(SNAPSHOT)):
        tools.load_bundle.cache_clear()
        try:
            farm = tools.get_farm_status()
            for case in cases:
                expected = case["expect"]
                locale = case["locale"]
                tool = expected["tool"]
                if tool == "simulate_irrigation_plan" and expected["status"] == "error":
                    expected["must_mention_any"] = ["0", "100"]  # bounds, per ask_out_of_range.json
                elif tool == "simulate_irrigation_plan":
                    result = tools.simulate_irrigation_plan(expected["parcel_id"], case["dose"])
                    if not isinstance(result, SimulationResult):
                        raise ValueError(f"{case['id']}: snapshot simulation failed: {result}")
                    expected["must_mention_any"] = [f"{result.delta_m3:g}"]
                elif tool == "get_parcel_diagnostics":
                    result = tools.get_parcel_diagnostics(expected["parcel_id"])
                    if isinstance(result, ToolError):
                        raise ValueError(f"{case['id']}: snapshot parcel missing: {result}")
                    verdict = result.card.verdict
                    headline = getattr(result.card, f"headline_{locale}")
                    expected["must_mention_any"] = [verdict, headline, *VERDICT_WORDS[verdict][locale]]
                    if case["id"] in {"en-olive-crop", "el-olive-alias"} and any(
                        fact.fact_id.endswith(".outage_hours") and fact.value for fact in result.facts
                    ):
                        expected["must_mention_any"] = {
                            "en": ["outage", "missing uplinks", "missing readings", "no uplinks"],
                            "el": ["διακοπή", "λείπουν μετρήσεις", "απουσία μετρήσεων"],
                        }[locale]
                elif tool == "get_farm_status":
                    first = farm.parcels[0]
                    expected["must_mention_any"] = [
                        first.parcel_id, getattr(first, f"name_{locale}"), getattr(first, f"crop_{locale}")
                    ]
        finally:
            tools.load_bundle.cache_clear()
    QUESTIONS.write_text(yaml.safe_dump(cases, allow_unicode=True, sort_keys=False), encoding="utf-8")


def mentions(answer: str, phrase: str) -> bool:
    term = tools.normalize(phrase)
    answer = tools.normalize(answer)
    if re.fullmatch(r"-?\d+(?:\.\d+)?", term):
        numbers = re.findall(r"(?<!\w)[-−]?\d+(?:[.,]\d+)?(?!\w)", answer)
        return any(float(n.replace(",", ".").replace("−", "-")) == float(term) for n in numbers)
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", answer) is not None


def check_response(case: dict, response: AskResponse, bundle: BundleState,
                   wall_ms: float, expect_mode: str | None = None) -> list[str]:
    expected = case["expect"]
    errors = []
    call = response.tool_call
    if response.status != expected["status"]:
        errors.append(f"status {response.status}, expected {expected['status']}")
    if response.locale != case["locale"]:
        errors.append(f"locale {response.locale}, expected {case['locale']}")
    expected_tool = expected["tool"]
    if expected_tool and (call is None or call.name != expected_tool):
        errors.append(f"tool {call.name if call else 'none'}, expected {expected_tool}")
    if response.status == "answered":
        if not call or not call.ok or not response.fact_ids:
            errors.append("answer needs a successful tool call and citations")
        if expect_mode and response.planner_mode != expect_mode:
            errors.append(f"planner mode {response.planner_mode}, expected {expect_mode}")
    elif expected_tool is None and call and call.ok:
        errors.append("unexpected successful tool call")

    parcel_id = expected.get("parcel_id")
    parcels = {p.parcel_id: p for p in bundle.parcels}
    if parcel_id and call:
        raw_parcel = call.args.get("parcel")
        with patch.dict(os.environ, DATA_SOURCE="snapshot", SNAPSHOT_DIR=str(SNAPSHOT)):
            tools.load_bundle.cache_clear()
            try:
                resolved = tools.resolve_parcel("" if raw_parcel is None else str(raw_parcel))
            finally:
                tools.load_bundle.cache_clear()
        if isinstance(resolved, ToolError) or resolved.parcel_id != parcel_id:
            errors.append(f"tool parcel must resolve to {parcel_id}")

    sim_key = None
    if expected_tool == "simulate_irrigation_plan" and call:
        dose = tools.parse_mm(case["dose"])
        actual = call.args.get("planned_mm")
        if actual is None or tools.parse_mm(actual) != dose:
            errors.append(f"tool dose must be {case['dose']}")
        sim_key = f"{dose:g}".replace(".", "_")

    facts = {fact.fact_id: fact for fact in response.facts}
    for fact_id in response.fact_ids:
        fact = facts.get(fact_id)
        if fact is None:
            errors.append(f"missing response fact {fact_id}")
            continue
        pid = fact.parcel_id
        if pid is None:
            if parcel_id or any(fact_id.startswith(p + ".") for p in parcels):
                errors.append(f"missing parcel attribution for {fact_id}")
            continue
        if parcel_id and pid != parcel_id:
            errors.append(f"fact {fact_id} belongs to {pid}, expected {parcel_id}")
        if pid not in parcels:
            errors.append(f"unknown fact parcel {pid}")
            continue
        if any(f.fact_id == fact_id for f in parcels[pid].facts):
            continue
        simulation = re.fullmatch(re.escape(pid) + SIM_FACT, fact_id)
        if not simulation or (sim_key is not None and not fact_id.startswith(f"{pid}.sim.{sim_key}.")):
            errors.append(f"unknown parcel fact {fact_id}")

    answer = response.answer_text
    required = expected.get("must_mention_any", [])
    if required and not any(mentions(answer, term) for term in required):
        errors.append(f"expected one of {', '.join(required)}")
    for term in expected.get("must_not_mention", []):
        if mentions(answer, term):
            errors.append(f"forbidden text {term}")
    if response.status in ("refusal", "clarification"):
        # A parcel identifier can appear in a clarification without making a numeric claim.
        ids = "|".join(re.escape(pid) for pid in parcels)
        text = " ".join([answer, *response.clarification_options])
        text = re.sub(rf"(?<!\w)(?:{ids})(?!\w)", "", text, flags=re.IGNORECASE)
        if response.fact_ids or response.facts or re.search(r"\d", text):
            errors.append("refusal or clarification contains numbers or citations")
    if not 0 <= response.elapsed_ms <= BUDGET_MS:
        errors.append(f"reported latency {response.elapsed_ms:g} ms exceeds budget or is invalid")
    if wall_ms > BUDGET_MS:
        errors.append(f"HTTP latency {wall_ms:.0f} ms exceeds budget")
    return errors


def evaluate(client: httpx.Client, base: str, case: dict, bundle: BundleState,
             expect_mode: str | None = None) -> dict:
    request = AskRequest(question=case["question"], locale=case["locale"])
    start = time.perf_counter()
    response = None
    try:
        reply = client.post(base.rstrip("/") + "/api/ask", json=request.model_dump(exclude_none=True))
        wall_ms = (time.perf_counter() - start) * 1000
        reply.raise_for_status()
        response = AskResponse.model_validate_json(reply.content)
        errors = check_response(case, response, bundle, wall_ms, expect_mode)
    except httpx.HTTPStatusError as exc:
        errors = [f"HTTP {exc.response.status_code}"]
    except ValidationError as exc:
        errors = ["invalid AskResponse: " + ", ".join(
            ".".join(map(str, error["loc"])) or error["type"] for error in exc.errors()
        )]
    except (httpx.ConnectError, httpx.ConnectTimeout):
        raise
    except httpx.RequestError as exc:
        wall_ms = (time.perf_counter() - start) * 1000
        errors = [type(exc).__name__]
    return {
        "id": case["id"], "locale": case["locale"], "passed": not errors,
        "reason": "; ".join(errors), "ms": round(wall_ms, 1),
        "planner_mode": response.planner_mode if response else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://localhost:8000")
    parser.add_argument("--only", choices=["en", "el"])
    parser.add_argument("--json", type=Path, dest="report")
    parser.add_argument("--regen-expectations", action="store_true")
    parser.add_argument("--expect-mode", choices=["llm", "deterministic_fallback"])
    args = parser.parse_args()
    cases = read_questions()
    if args.regen_expectations:
        regenerate(cases)
        print(f"Regenerated snapshot expectations for {len(cases)} questions.")
        return 0
    bundle = BundleState.model_validate_json((SNAPSHOT / "bundle_state.json").read_bytes())
    selected = [case for case in cases if args.only is None or case["locale"] == args.only]
    try:
        with httpx.Client(timeout=5) as client:
            results = [evaluate(client, args.base, case, bundle, args.expect_mode) for case in selected]
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        print(f"Cannot reach /api/ask at {args.base}: {exc}", file=sys.stderr)
        return 2

    print(f"{'id':<21} {'locale':<6} {'result':<6} {'ms':>7} {'planner_mode':<22} reason")
    for row in results:
        status = "PASS" if row["passed"] else "FAIL"
        print(f"{row['id']:<21} {row['locale']:<6} {status:<6} "
              f"{row['ms']:>7.1f} {row['planner_mode'] or '-':<22} {row['reason'] or '-'}")
    passed = Counter(row["locale"] for row in results if row["passed"])
    totals = Counter(row["locale"] for row in results)
    locales = ", ".join(f"{loc.upper()} {passed[loc]}/{totals[loc]}" for loc in sorted(totals, reverse=True))
    modes = Counter(row["planner_mode"] for row in results if row["planner_mode"])
    mode_counts = ", ".join(f"{mode}={count}" for mode, count in sorted(modes.items()))
    latencies = sorted(row["ms"] for row in results)
    p95 = latencies[math.ceil(0.95 * len(latencies)) - 1]
    summary = f"{sum(passed.values())}/{len(results)} pass ({locales}), p95 {p95:.1f} ms, planner modes {mode_counts or '-'}"
    print(summary)
    if args.report:
        args.report.write_text(
            json.dumps({"summary": summary, "p95_ms": p95, "results": results}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    return int(sum(passed.values()) != len(results))


if __name__ == "__main__":
    sys.exit(main())
