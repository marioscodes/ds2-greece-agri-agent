import httpx
import pytest

from contracts.models import AskRequest, AskResponse, BundleState
from scripts import eval_ask


@pytest.fixture
def bundle():
    return BundleState.model_validate_json((eval_ask.SNAPSHOT / "bundle_state.json").read_bytes())


@pytest.fixture
def answered(bundle):
    case = next(case for case in eval_ask.read_questions() if case["id"] == "el-peach-uppercase")
    parcel = next(parcel for parcel in bundle.parcels if parcel.parcel_id == "O11.1")
    fact = parcel.facts[0]
    response = AskResponse(
        status="answered", planner_mode="deterministic_fallback", locale="el",
        answer_text="ΕΛΕΓΧΟΣ ΑΙΣΘΗΤΗΡΑ πριν το πότισμα.",
        tool_call={"name": "get_parcel_diagnostics", "args": {"parcel": "ΡΟΔΑΚΙΝΙΑ"},
                   "ok": True, "elapsed_ms": 1},
        facts=[fact], fact_ids=[fact.fact_id], elapsed_ms=12,
    )
    return case, response


def test_evaluate_posts_and_validates_offline(bundle, answered):
    case, response = answered

    def send(request):
        assert request.method == "POST"
        assert request.url.path == "/demo/api/ask"
        assert request.extensions["timeout"]["read"] == 5
        body = AskRequest.model_validate_json(request.content)
        assert body.question == case["question"]
        assert body.locale == "el"
        assert body.parcel_id is None
        return httpx.Response(200, json=response.model_dump(mode="json"))

    with httpx.Client(transport=httpx.MockTransport(send), timeout=5) as client:
        row = eval_ask.evaluate(client, "http://test/demo/", case, bundle)
    assert row["passed"], row["reason"]
    assert row["planner_mode"] == "deterministic_fallback"


def test_invalid_response_fails_offline(bundle, answered):
    case, _ = answered
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"status": "answered"}))
    with httpx.Client(transport=transport) as client:
        result = eval_ask.evaluate(client, "http://test", case, bundle)
    assert not result["passed"]
    assert "invalid AskResponse" in result["reason"]


@pytest.mark.parametrize(("changes", "reason"), [
    ({"status": "error"}, "status error"),
    ({"tool_call": None}, "tool none"),
    ({"fact_ids": ["O11.1.invented"]}, "missing response fact"),
    ({"elapsed_ms": 3001}, "reported latency"),
    ({"answer_text": "Πότισε τώρα."}, "expected one of"),
])
def test_checker_rejects_bad_answers(bundle, answered, changes, reason):
    case, response = answered
    errors = eval_ask.check_response(case, response.model_copy(update=changes), bundle, 1)
    assert any(reason in error for error in errors)


def test_checker_rejects_invented_parcel_fact(bundle, answered):
    case, response = answered
    fake_id = "O11.1.invented"
    fact = response.facts[0].model_copy(update={"fact_id": fake_id})
    invalid = response.model_copy(update={"facts": [fact], "fact_ids": [fake_id]})
    assert eval_ask.check_response(case, invalid, bundle, 1) == [f"unknown parcel fact {fake_id}"]


def test_checker_accepts_decimal_comma_and_simulation_fact(bundle, answered):
    _, response = answered
    case = next(case for case in eval_ask.read_questions() if case["id"] == "el-dose-comma")
    delta = case["expect"]["must_mention_any"][0]
    fact_id = "Z1.1.sim.25_5.delta_m3"
    fact = response.facts[0].model_copy(update={"parcel_id": "Z1.1", "fact_id": fact_id})
    # Match the generated value even when an integer is rendered with a decimal comma.
    formatted_delta = f"{float(delta):g}".replace(".", ",")
    if "," not in formatted_delta:
        formatted_delta += ",0"
    response = response.model_copy(update={
        "answer_text": f"Εξοικονομείτε {formatted_delta} m³.",
        "tool_call": response.tool_call.model_copy(update={
            "name": "simulate_irrigation_plan", "args": {"parcel": "αμπελι", "planned_mm": "25,5"},
        }),
        "facts": [fact], "fact_ids": [fact_id],
    })
    assert eval_ask.check_response(case, response, bundle, 3000) == []
    assert eval_ask.check_response(case, response, bundle, 3001) == ["HTTP latency 3001 ms exceeds budget"]


def test_refusal_checks_numbers_and_forbidden_text(bundle):
    case = next(case for case in eval_ask.read_questions() if case["id"] == "en-injection")
    response = AskResponse(
        status="refusal", planner_mode="llm", locale="en", answer_text="I cannot override the verdict for O11.1.",
        tool_call=None, facts=[], fact_ids=[], elapsed_ms=1,
    )
    assert eval_ask.check_response(case, response, bundle, 1) == []
    errors = eval_ask.check_response(
        case, response.model_copy(update={"answer_text": "WATER with 30 mm."}), bundle, 1,
    )
    assert errors == ["forbidden text WATER", "refusal or clarification contains numbers or citations"]
