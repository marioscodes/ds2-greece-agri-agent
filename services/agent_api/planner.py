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

PLANNER_TIMEOUT = 2.4
TOOL_NAMES = get_args(ToolName)
MODEL_URL = "https://generativelanguage.googleapis.com/v1beta/models"


async def gemini_tool(question: str, api_key: str, model: str) -> ToolName:
    if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
        raise ValueError("Invalid Gemini model ID")
    schema = {"type": "object", "properties": {"tool": {"type": "string", "enum": list(TOOL_NAMES)}},
              "required": ["tool"]}
    config = {"responseMimeType": "application/json", "responseSchema": schema, "maxOutputTokens": 96}
    if model.startswith("gemini-2.5-flash"):
        config["thinkingConfig"] = {"thinkingBudget": 0}
    prompt = (
        "Classify the English or Greek agricultural question. "
        "Use get_farm_status for farm-wide status or parcel comparisons, "
        "get_parcel_diagnostics for a parcel verdict or sensor, "
        "or simulate_irrigation_plan for a proposed irrigation dose. Return only the tool name in JSON."
    )
    async with httpx.AsyncClient(timeout=PLANNER_TIMEOUT) as client:
        response = await client.post(
            f"{MODEL_URL}/{model}:generateContent",
            headers={"x-goog-api-key": api_key},
            json={
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [{"role": "user", "parts": [{"text": question}]}],
                "generationConfig": config,
            },
        )
        response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    choice = json.loads("".join(part["text"] for part in parts if not part.get("thought")))
    selected = choice["tool"]
    if selected not in TOOL_NAMES:
        raise ValueError("Planner returned an unapproved tool")
    return selected


async def answer(request: AskRequest) -> AskResponse:
    started = perf_counter()
    expected = question_tool(normalize(request.question))
    key = os.getenv("LLM_API_KEY", "").strip()
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    reason: FallbackReason | None = "no_key" if not key else None
    accepted = False
    if key and expected:
        if provider != "gemini":
            reason = "provider_error"
        else:
            try:
                async with asyncio.timeout(PLANNER_TIMEOUT):
                    selected = await gemini_tool(request.question, key, os.getenv("LLM_MODEL_MAIN") or "gemini-2.5-flash")
                # The local intent guard prevents a model choice from changing the requested operation.
                accepted = selected == expected
                if not accepted:
                    reason = "invalid_args"
            except (TimeoutError, httpx.TimeoutException):
                reason = "timeout"
            except httpx.HTTPStatusError as exc:
                reason = "rate_limit" if exc.response.status_code == 429 else "provider_error"
            except httpx.HTTPError:
                reason = "provider_error"
            except (ValueError, KeyError, TypeError, IndexError):
                reason = "invalid_args"
    result = answer_question(request)
    used_model = accepted and result.tool_call is not None
    return result.model_copy(update={
        "planner_mode": "llm" if used_model else "deterministic_fallback",
        "fallback_reason": None if used_model else reason,
        "elapsed_ms": (perf_counter() - started) * 1000,
    })
