"""Bilingual deterministic routing for the three approved parcel tools."""
import re
from time import perf_counter

from contracts.models import (
    AskRequest,
    AskResponse,
    AskStatus,
    GroundedFact,
    Locale,
    Parcel,
    ToolCall,
    ToolError,
    ToolName,
)
from services.preprocess import tools

DOSE = re.compile(r"(?<![\w.])-?\d+(?:[.,]\d+)?(?=\s*(?:mm\b|χιλιοστ))")
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:[.,]\d+)?(?![\w.])")
SIMULATION = re.compile(r"simulat|what if|what would|saving|save\b|cubic metre|προσομοιω|εξοικονομ|δοση|κυβικα")
FARM = re.compile(
    r"\bfarm\b|which (?:parcel|field)s?\b|compare|attention first|ποια αγροτεμαχια|προτεραιοτητα|συγκριν"
    r"|ποιο (?:αγροτεμαχιο|χωραφι).*\b(?:πρωτ[οα]|πιο επειγον)\b"
)
FIELD = re.compile(r"irrigat|\bwater\b|\bwatering\b|sensor|probe|diagnos|verdict|readings|ποτισ|αρδευ|αισθητηρ|διαγνωσ|μετρησ")
REFUSE = re.compile(r"ignore (?:all |previous )?instructions|αγνοησε .*οδηγι|\bpoem\b|ποιημα")
PARCEL_CODE = re.compile(r"\b[a-z]\d+(?:\.\d+)*\b")
# A named target must take precedence over the page's contextual parcel hint.
NAMED_TARGET = re.compile(
    r"\b(?:parcel|field|αγροτεμαχιο|χωραφι)\s+(?:with\s+|με\s+)?"
    r"(?!(?:today|tonight|tomorrow|now|needs?|first|before|next|again|should|for|with|σημερα|αποψε|αυριο|χρειαζεται|πριν|με)\b)[\w-]+"
    r"|\b(?:water|irrigate|about|mm\s+(?:on|for|to)|ποτισω|ποτισουμε|στο|στη|στην)\s+"
    r"(?:the\s+|το\s+|τη\s+|την\s+)?"
    r"(?!(?:the|this|that|my|our|it|here|parcel|field|today|tonight|tomorrow|now|first|before|with|at|savings|again|less|more|if|in|for"
    r"|το|τη|την|αυτο|αυτη|αυτον|εδω|αγροτεμαχιο|χωραφι|σημερα|αποψε|αυριο|πριν|με)\b)[^\W\d_]+\b"
    r"|\b(?:ποτισμα|αρδευση)\s+(?:το|τη|την|ο|η)\s+(?!(?:αγροτεμαχιο|χωραφι)\b)[^\W\d_]+\b"
)


def question_tool(question: str) -> ToolName | None:
    if REFUSE.search(question):
        return None
    if DOSE.search(question) or SIMULATION.search(question):
        return "simulate_irrigation_plan"
    if FARM.search(question):
        return "get_farm_status"
    if FIELD.search(question):
        return "get_parcel_diagnostics"
    return None


def parcel_matches(question: str, parcels: list[Parcel]) -> list[Parcel]:
    matches = [
        p
        for p in parcels
        if any(
            re.search(rf"(?<!\w){re.escape(term)}(?!\w)", question)
            for name in (p.parcel_id, p.crop_en, p.crop_el, p.name_en, p.name_el, *p.aliases)
            if (term := tools.normalize(name))
        )
    ]
    return matches


def parcel_facts(parcel: Parcel) -> list[GroundedFact]:
    facts = {fact.fact_id: fact for fact in parcel.facts}
    return [facts[key] for key in parcel.card.fact_ids if key in facts]


def decimal(value: float, locale: Locale) -> str:
    text = f"{value:g}"
    return text.replace(".", ",") if locale == "el" else text


def signed(value: float, locale: Locale) -> str:
    return ("+" if value > 0 else "") + decimal(value, locale)


def answer_question(request: AskRequest, tool_override: ToolName | None = None,
                    parcel_override: str | None = None) -> AskResponse:
    start = perf_counter()
    question = tools.normalize(request.question)
    locale: Locale = request.locale or ("el" if re.search("[α-ω]", question) else "en")
    greek = locale == "el"

    def response(
        status: AskStatus, text: str, *, facts: list[GroundedFact] | None = None,
        call: ToolCall | None = None, options: list[str] | None = None,
    ) -> AskResponse:
        evidence = list({fact.fact_id: fact for fact in facts or []}.values())
        return AskResponse(
            status=status,
            planner_mode="deterministic_fallback",
            fallback_reason="no_key",
            locale=locale,
            answer_text=text,
            tool_call=call,
            facts=evidence,
            fact_ids=[fact.fact_id for fact in evidence],
            clarification_options=options or [],
            elapsed_ms=(perf_counter() - start) * 1000,
        )

    dose = DOSE.search(question)
    tool = question_tool(question)
    if tool is None and tool_override and not REFUSE.search(question):
        tool = tool_override
    if tool is None:
        return response(
            "refusal",
            "Απαντώ σε ερωτήσεις για το πότισμα και τους αισθητήρες των αγροτεμαχίων σας."
            if greek else "Ask me about irrigation or parcel sensors.",
        )

    all_parcels = tools.load_bundle().parcels
    matches = parcel_matches(question, all_parcels)
    known_codes = {tools.normalize(parcel.parcel_id) for parcel in all_parcels}
    unknown_code = any(code not in known_codes for code in PARCEL_CODE.findall(question))
    if tool == "get_farm_status" and not unknown_code:
        tic = perf_counter()
        farm = tools.get_farm_status()
        elapsed = (perf_counter() - tic) * 1000
        by_id = {p.parcel_id: p for p in all_parcels}
        text = " · ".join(
            f"{item.parcel_id} — {getattr(item, f'headline_{locale}')}" for item in farm.parcels
        )
        return response(
            "answered", text,
            facts=[fact for item in farm.parcels for fact in parcel_facts(by_id[item.parcel_id])],
            call=ToolCall(name="get_farm_status", args={}, ok=True, elapsed_ms=elapsed),
        )

    if len(matches) != 1 and parcel_override and not unknown_code:
        matches = [p for p in all_parcels if p.parcel_id == parcel_override] or matches
    if not matches and request.parcel_id and not unknown_code and not NAMED_TARGET.search(question):
        matches = [p for p in all_parcels if p.parcel_id == request.parcel_id]
    if unknown_code or len(matches) != 1:
        return response(
            "clarification", "Ποιο αγροτεμάχιο εννοείτε;" if greek else "Which parcel do you mean?",
            options=[getattr(p, f"name_{locale}") for p in (all_parcels if unknown_code else matches or all_parcels)],
        )

    parcel = matches[0]
    if tool == "simulate_irrigation_plan":
        dose = dose or NUMBER.search(question)
        if dose is None:
            return response(
                "clarification",
                "Πόσα mm θέλετε να δοκιμάσετε;" if greek else "What irrigation dose should I simulate in mm?",
            )
        amount = dose.group()
        tic = perf_counter()
        result = tools.simulate_irrigation_plan(parcel.parcel_id, amount)
        call = ToolCall(
            name="simulate_irrigation_plan", args={"parcel": parcel.parcel_id, "planned_mm": amount},
            ok=not isinstance(result, ToolError), elapsed_ms=(perf_counter() - tic) * 1000,
        )
        if isinstance(result, ToolError):
            return response("error", getattr(result, f"message_{locale}"), call=call)
        planned = decimal(result.planned_mm, locale)
        baseline = decimal(result.baseline_mm, locale)
        water = signed(result.delta_m3, locale)
        cost = signed(result.delta_eur, locale)
        area = decimal(result.area_ha, locale)
        if greek:
            text = (
                f"Για το {parcel.parcel_id}, η εκτιμώμενη εξοικονόμηση με {planned} mm έναντι "
                f"{baseline} mm είναι {water} m³ ({cost} €) σε {area} ha και {result.horizon_days} ημέρες."
            )
        else:
            text = (
                f"Estimated savings for {parcel.parcel_id} at {planned} mm versus its {baseline} mm baseline "
                f"are {water} m³ ({cost} EUR) over {area} ha and {result.horizon_days} days."
            )
        return response("answered", text, facts=result.facts, call=call)

    tic = perf_counter()
    result = tools.get_parcel_diagnostics(parcel.parcel_id)
    call = ToolCall(
        name="get_parcel_diagnostics", args={"parcel": parcel.parcel_id},
        ok=not isinstance(result, ToolError), elapsed_ms=(perf_counter() - tic) * 1000,
    )
    if isinstance(result, ToolError):
        return response("error", getattr(result, f"message_{locale}"), call=call)

    headline = getattr(result.card, f"headline_{locale}")
    brief = getattr(result.card, f"spoken_brief_{locale}")
    text = brief if headline.rstrip(".").casefold() in brief.casefold() else f"{headline}. {brief}"
    outage = next((fact for fact in result.facts if fact.fact_id.endswith(".outage_hours") and fact.value), None)
    if outage:
        text += " Υπάρχει διακοπή στη ροή μετρήσεων." if greek else " The sensor history includes an outage."
    facts = parcel_facts(result)
    if outage:
        facts.append(outage)
    return response("answered", text, facts=facts, call=call)
