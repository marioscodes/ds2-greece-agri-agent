"""Optional Gemini routing. Tool arguments, facts, and wording stay deterministic."""
import asyncio
import json
import os
import re
from time import perf_counter
from typing import get_args

import httpx

from contracts.models import AskRequest, AskResponse, FallbackReason, ToolName
from services.agent_api.ask import answer_question, question_tool
from services.preprocess.tools import normalize

PLANNER_TIMEOUT = 2.0
TOOL_NAMES = get_args(ToolName)
MODEL_URL = "https://generativelanguage.googleapis.com/v1beta/models"


async def gemini_chat(question: str, locale: str, api_key: str, model: str, timeout: float,
                      history: list[str] | None = None) -> str:
    """Natural small talk (greetings, thanks, who are you). No numbers: facts only come from the checked tools."""
    language = "Greek" if locale == "el" else "English"
    system = (
        f"You are AgriSense, a warm, friendly AI agronomist for a farm in Greece, chatting with the farmer in "
        f"{language}. Reply naturally and briefly (1-2 sentences) to greetings, thanks, small talk or questions "
        "about what you can do. You help with which fields to water, sensor problems and water savings for the "
        "farmer's fields. For requests unrelated to farming, politely say you can only help with the farm. Never "
        "describe how the farm, fields, crops or sensors are doing and never state numbers: you have no data in "
        "this reply. Invite the farmer to ask about their fields instead. "
        'Return JSON {"answer": text}.'
    )
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
    convo = ("CONVERSATION:\n" + "\n".join(history[-6:]) + "\n") if history else ""
    out = await _generate(api_key, model, system, convo + f"FARMER: {question}", schema, timeout)
    text = str(out["answer"]).strip()
    if not text or len(text) > 400 or re.search(r"\d", text):
        raise ValueError("Chat reply failed the no-numbers guard")
    return text


class OffTopic(Exception):
    """The model judged the question unrelated to the farm."""


ROUTE_TIMEOUT = 2.0
TOTAL_BUDGET = 4.5
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def _model_ok(model: str) -> None:
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Invalid Gemini model ID")


async def _generate(api_key: str, model: str, system: str, text: str, schema: dict, timeout: float) -> dict:
    _model_ok(model)
    config = {"responseMimeType": "application/json", "responseSchema": schema, "maxOutputTokens": 256}
    if model.startswith("gemini-2.5-flash"):
        config["thinkingConfig"] = {"thinkingBudget": 0}
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            f"{MODEL_URL}/{model}:generateContent",
            headers={"x-goog-api-key": api_key},
            json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": text}]}],
                "generationConfig": config,
            },
        )
        response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    return json.loads("".join(part["text"] for part in parts if not part.get("thought")))


def _parcel_menu() -> list[tuple[str, str]]:
    from services.preprocess import tools
    return [(p.parcel_id, f"{p.parcel_id}: {p.crop_en} / {p.crop_el}") for p in tools.load_bundle().parcels]


async def gemini_tool(question: str, api_key: str, model: str, open_parcel: str | None = None,
                      history: list[str] | None = None):
    """Pick one allowlisted tool and, if named, the field. Returns (tool, parcel_id | None)."""
    menu = _parcel_menu()
    schema = {"type": "object", "properties": {
        "tool": {"type": "string", "enum": list(TOOL_NAMES)},
        "parcel": {"type": "string", "enum": [pid for pid, _ in menu] + ["none"]},
        "on_topic": {"type": "boolean"},
    }, "required": ["tool", "on_topic"]}
    prompt = (
        "Classify the English or Greek question from a farmer. "
        "Use get_farm_status for farm-wide status, which field needs attention first, or comparisons; "
        "get_parcel_diagnostics for one field's advice, watering need, soil or sensor; "
        "simulate_irrigation_plan for a proposed watering dose in mm. "
        "Set on_topic=false for pure greetings, thanks, small talk, questions about you, or anything not about "
        "this farm's fields, watering, soil, weather or sensors. Any question about how the farm, fields, crops or "
        "sensors are doing (even mixed with a greeting) is on_topic=true and uses get_farm_status. "
        "Also return the field the question is about (by crop or code), or none. Fields: "
        + "; ".join(label for _, label in menu)
        + (f". The farmer is currently looking at field {open_parcel}: if the question does not name another "
           "field or ask about the whole farm, it is about this field (use get_parcel_diagnostics)."
           if open_parcel else "")
        + ("\nConversation so far (the question may be a follow-up such as 'why?' or 'why not today?'; resolve "
           "it from this conversation, including which field it is about and whether it is farm-wide):\n"
           + "\n".join(history[-6:]) if history else "")
    )
    choice = await _generate(api_key, model, prompt, question, schema, ROUTE_TIMEOUT)
    selected = choice["tool"]
    if selected not in TOOL_NAMES:
        raise ValueError("Planner returned an unapproved tool")
    if choice.get("on_topic") is False:
        raise OffTopic("off topic")
    parcel = choice.get("parcel")
    return selected, (parcel if parcel and parcel != "none" and parcel in {pid for pid, _ in menu} else None)


def _numbers(text: str) -> set[str]:
    out = set()
    for n in NUMBER.findall(text):
        n = n.replace(",", ".")
        if "." in n:
            n = n.rstrip("0").rstrip(".")
        out.add(n.lstrip("0") or "0")
    return out


async def gemini_phrase(question: str, answer_text: str, locale: str, api_key: str, model: str, timeout: float) -> str:
    """Reword a checked answer for a farmer. Every number must already be in the checked answer."""
    language = "Greek" if locale == "el" else "English"
    system = (
        f"You are a friendly field agronomist talking to a farmer in {language}. Rewrite the CHECKED ANSWER so it "
        "directly answers the QUESTION in plain, warm words, at most 3 short sentences. If the CHECKED ANSWER covers "
        "one field, start with its first sentence copied word for word. If it lists several fields, keep EVERY field "
        "code with its action, most urgent first, as a short list in one or two sentences. Use only information in the "
        "CHECKED ANSWER. Copy every number exactly; never add, round or compute numbers. Avoid jargon: say 'soil "
        "dryness' not 'tension', 'probe' or 'sensor' not gateway ids, 'field' not 'parcel'. Keep field codes like "
        "O11.1. Return JSON {\"answer\": text}."
    )
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
    out = await _generate(api_key, model, system, f"QUESTION: {question}\nCHECKED ANSWER: {answer_text}", schema, timeout)
    text = str(out["answer"]).strip()
    if not text or len(text) > 600 or not _numbers(text) <= _numbers(answer_text):
        raise ValueError("Phrasing failed the number guard")
    return text


ISSUE_WORDS = {"STUCK": "stuck on one value", "SPIKE": "sudden spikes", "OUT_OF_RANGE": "impossible values",
               "AIR_GAP": "did not react to watering", "OUTAGE": "stopped sending data", "RANGE": "impossible values"}


def answer_context(result: AskResponse) -> str:
    """Everything the checked tools know for this answer, as plain lines. Gemini may use only this."""
    from services.preprocess import tools
    lines = [f"CHECKED ANSWER: {result.answer_text}"]
    label = "label_el" if result.locale == "el" else "label_en"
    for fact in result.facts:
        if fact.value is not None:
            lines.append(f"- {getattr(fact, label)}: {fact.value}{(' ' + fact.unit) if fact.unit else ''}")
    call = result.tool_call
    pid = (call.args or {}).get("parcel") if call else None
    if pid:
        p = next((x for x in tools.load_bundle().parcels if x.parcel_id == pid), None)
        if p is not None:
            lines.append(f"FIELD {p.parcel_id}: {p.crop_en} ({p.crop_el}), area {p.assumptions.area_ha} ha, "
                         f"{p.assumptions.irrigation_type} irrigation")
            lines.append(f"VERDICT: {p.card.verdict}; raw sensor alone would say {p.verdict_pair.raw}")
            lines.append(f"HEADLINE: {getattr(p.card, 'headline_' + result.locale)}")
            if p.series:
                lines.append(f"WARNING: {getattr(p.series, 'callout_' + result.locale) or p.series.callout_en}")
            for sc in p.scorecards:
                lines.append(f"SENSOR {sc.variable} (#{sc.sensor_id.split('/')[0].split('_')[-1]}): trust {sc.grade}, "
                             f"{sc.score}/100, problem: {ISSUE_WORDS.get(sc.top_issue or '', 'none')}, "
                             f"used for advice: {'no' if sc.excluded_from_advice else 'yes'}")
            lines.append(f"WATER WHEN SOIL DRYNESS REACHES {p.assumptions.kpa_refill} kPa; "
                         f"SOIL IS FULL AT {p.assumptions.kpa_fc} kPa")
    return "\n".join(lines)


async def gemini_answer(question: str, result: AskResponse, api_key: str, model: str, timeout: float,
                        history: list[str] | None = None) -> str:
    """Answer the farmer's actual question from the checked context. Numbers must come from that context."""
    context = answer_context(result)
    language = "Greek" if result.locale == "el" else "English"
    system = (
        f"You are a friendly, practical field agronomist answering a farmer in {language}. Answer the QUESTION "
        "directly in 1-3 short sentences, using ONLY the CONTEXT (checked sensor data). Lead with what to do. "
        "Never invent, round or compute numbers: copy numbers exactly from the CONTEXT. If the CONTEXT does not "
        "contain the answer, say so briefly and give the recommended action. Plain words, no jargon: say "
        "'how dry the soil is' not 'tension', 'sensor' not gateway ids, 'field' not 'parcel'. Keep field codes "
        "like O11.1. If several fields are listed, mention every field, most urgent first. The QUESTION may be a "
        "follow-up: use CONVERSATION to understand what it refers to and answer that, without repeating the "
        "previous answer. Today and tomorrow refer to the latest reading in the data. "
        'Return JSON {"answer": text}.'
    )
    schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
    out = await _generate(api_key, model, system, (("CONVERSATION:\n" + "\n".join(history[-6:]) + "\n") if history else "")
                         + f"QUESTION: {question}\nCONTEXT:\n{context}", schema, timeout)
    text = str(out["answer"]).strip()
    allowed = _numbers(context) | _numbers(question) | _numbers(" ".join(history or []))
    if not text or len(text) > 900 or not _numbers(text) <= allowed:
        raise ValueError("Answer failed the number guard")
    return text


def locale_of(request: AskRequest) -> str:
    return request.locale or ("el" if re.search("[α-ωΑ-Ω]", request.question) else "en")


async def answer(request: AskRequest) -> AskResponse:
    started = perf_counter()
    expected = question_tool(normalize(request.question))
    key = os.getenv("LLM_API_KEY", "").strip()
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    model = os.getenv("LLM_MODEL_MAIN") or "gemini-2.5-flash"
    reason: FallbackReason | None = "no_key" if not key else None
    accepted = False
    tool_choice = parcel_choice = None
    if key:
        if provider != "gemini":
            reason = "provider_error"
        else:
            try:
                async with asyncio.timeout(PLANNER_TIMEOUT):
                    picked = await gemini_tool(request.question, key, model, request.parcel_id, request.history)
                tool_choice, parcel_choice = picked if isinstance(picked, tuple) else (picked, None)
                if (request.history and tool_choice == "simulate_irrigation_plan"
                        and not re.search(r"\d", request.question)):
                    tool_choice = "get_parcel_diagnostics"  # "how much?" follow-up: the advised dose, not a simulation
                # The local intent guard prevents a model choice from changing a recognised operation.
                accepted = expected is None or tool_choice == expected or bool(request.history)
                if not accepted:
                    reason = "invalid_args"
            except (TimeoutError, httpx.TimeoutException):
                reason = "timeout"
            except httpx.HTTPStatusError as exc:
                reason = "rate_limit" if exc.response.status_code == 429 else "provider_error"
            except httpx.HTTPError:
                reason = "provider_error"
            except OffTopic:  # small talk or off-topic: Gemini chats, without data
                try:
                    remaining = TOTAL_BUDGET - (perf_counter() - started)
                    async with asyncio.timeout(max(remaining, 0.5)):
                        reply = await gemini_chat(request.question, locale_of(request), key, model,
                                                  max(remaining, 0.5), request.history)
                    base = answer_question(request)
                    return base.model_copy(update={
                        "status": "refusal", "answer_text": reply, "tool_call": None, "facts": [], "fact_ids": [],
                        "clarification_options": [], "planner_mode": "llm", "fallback_reason": None,
                        "elapsed_ms": (perf_counter() - started) * 1000,
                    })
                except Exception:
                    reason = None
            except (ValueError, KeyError, TypeError, IndexError):
                reason = "invalid_args"
    result = answer_question(
        request,
        tool_override=tool_choice if accepted else None,
        parcel_override=parcel_choice if accepted else None,
    )
    used_model = accepted and result.tool_call is not None
    if used_model and result.status == "answered":
        remaining = TOTAL_BUDGET - (perf_counter() - started)
        if remaining > 0.5:
            try:
                async with asyncio.timeout(remaining):
                    phrased = await gemini_answer(request.question, result, key, model, remaining, request.history)
                result = result.model_copy(update={"answer_text": phrased})
            except Exception:  # keep the checked deterministic wording
                pass
    return result.model_copy(update={
        "planner_mode": "llm" if used_model else "deterministic_fallback",
        "fallback_reason": None if used_model else reason,
        "elapsed_ms": (perf_counter() - started) * 1000,
    })


MEASURE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:mm|%|kPa|°C|h\b|m³|ha\b|€|EUR|days|ημέρες|/\d+)")
_PLAIN_CACHE: dict[tuple[str, str], str] = {}
PLAIN_TIMEOUT = 4.0


async def plain_texts(texts: list[str], locale: str) -> tuple[list[str], str]:
    """Rewrite technical UI strings into farmer language with Gemini.

    Falls back to the original wording per item (number guard) or for the whole batch (no key, error, timeout).
    """
    key = os.getenv("LLM_API_KEY", "").strip()
    todo = [t for t in dict.fromkeys(texts) if (locale, t) not in _PLAIN_CACHE]
    mode = "llm"
    if todo and key and os.getenv("LLM_PROVIDER", "gemini").strip().lower() == "gemini":
        language = "Greek" if locale == "el" else "English"
        system = (
            f"Rewrite each item for a farmer in plain {language}, short, no jargon (no 'kPa reserve', 'uplink', "
            "'gateway', 'node', 'QC', 'Hampel', 'synthetic seed', 'held-out', 'parcel', snake_case words). Keep "
            "field codes like O11.1, sensor numbers like #24, units next to numbers, and badge words DS2-LIVE, "
            "DS2-PATTERN, METHOD-REF unchanged. Copy every number exactly; never add or change numbers. Return JSON "
            '{"items": [...]} with exactly one rewritten string per input, same order. Always simplify, even if '
            "the item is already in the target language. Examples: 'Probe #24 ignored 94 mm irrigation → excluded' -> "
            "'Sensor #24 did not react to 94 mm of watering, so we ignore it'; 'Latest valid air_temp "
            "(gateway_24/node_1)' -> 'Air temperature, latest good reading'; '3/3 seeded faults caught, 0 false events "
            "(synthetic seed 42, not held-out)' -> 'In a practice test we found 3 of 3 planted faults with 0 false "
            "alarms'; 'Watermark refill thresholds' -> 'When the soil is dry enough to water'."
        )
        schema = {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "string"}}},
                  "required": ["items"]}
        model = os.getenv("LLM_MODEL_MAIN") or "gemini-2.5-flash"
        try:
            async with asyncio.timeout(PLAIN_TIMEOUT):
                out = await _generate(key, model, system, json.dumps(todo, ensure_ascii=False), schema, PLAIN_TIMEOUT)
            items = out["items"]
            if len(items) == len(todo):
                for original, rewritten in zip(todo, items):
                    rewritten = str(rewritten).strip()
                    ok = (rewritten and len(rewritten) <= 2 * len(original) + 80
                          and _numbers(rewritten) <= _numbers(original)
                          and _numbers(" ".join(MEASURE.findall(original))) <= _numbers(rewritten))
                    _PLAIN_CACHE[(locale, original)] = rewritten if ok else original
            else:
                mode = "fallback"
        except Exception:  # keep the deterministic wording
            mode = "fallback"
    elif todo:
        mode = "fallback"
    return [_PLAIN_CACHE.get((locale, t), t) for t in texts], mode
