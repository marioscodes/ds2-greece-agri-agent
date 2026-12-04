"""Generate frontend/src/types/contracts.ts from contracts/models.py.

Usage:  uv run python scripts/gen_contracts_ts.py [--check]
--check exits 1 if the committed file differs from what would be generated.
"""

from __future__ import annotations

import sys
import typing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from contracts import models  # noqa: E402

OUT = ROOT / "frontend" / "src" / "types" / "contracts.ts"


def literal_aliases() -> dict[str, tuple]:
    out = {}
    for name, obj in vars(models).items():
        if typing.get_origin(obj) is typing.Literal:
            out[name] = typing.get_args(obj)
    return out


ALIASES = literal_aliases()
ALIAS_BY_VALUES = {tuple(sorted(map(str, v))): k for k, v in ALIASES.items()}


def ts_literal(v) -> str:
    return f'"{v}"' if isinstance(v, str) else str(v).lower() if isinstance(v, bool) else str(v)


def ts_type(s: dict) -> str:
    if "$ref" in s:
        return s["$ref"].split("/")[-1]
    if "enum" in s:
        key = tuple(sorted(map(str, s["enum"])))
        return ALIAS_BY_VALUES.get(key) or " | ".join(ts_literal(v) for v in s["enum"])
    if "const" in s:
        return ts_literal(s["const"])
    if "anyOf" in s:
        parts = [ts_type(x) for x in s["anyOf"]]
        return " | ".join(dict.fromkeys(parts))
    t = s.get("type")
    if t == "string":
        return "string"
    if t in ("number", "integer"):
        return "number"
    if t == "boolean":
        return "boolean"
    if t == "null":
        return "null"
    if t == "array":
        inner = ts_type(s.get("items", {}))
        return f"({inner})[]" if "|" in inner else f"{inner}[]"
    if t == "object":
        ap = s.get("additionalProperties")
        val = ts_type(ap) if isinstance(ap, dict) and ap else "unknown"
        return f"Record<string, {val}>"
    return "unknown"


def render() -> str:
    lines = [
        "// AUTO-GENERATED from contracts/models.py — DO NOT EDIT.",
        "// Regenerate: make contracts   |   Verify: make contract-check",
        f'export const CONTRACT_VERSION = "{models.CONTRACT_VERSION}";',
        "",
        "// All datetime fields are ISO-8601 UTC strings; render in Europe/Athens.",
        "",
    ]
    for name, values in ALIASES.items():
        lines.append(f"export type {name} = {' | '.join(ts_literal(v) for v in values)};")
    lines.append("")
    for model in models.EXPORTED_MODELS:
        schema = model.model_json_schema(mode="serialization", ref_template="#/$defs/{model}")
        required = set(schema.get("required", []))
        doc = (model.__doc__ or "").strip().splitlines()
        if doc and not doc[0].startswith("Usage"):
            lines.append(f"/** {doc[0]} */")
        lines.append(f"export interface {model.__name__} {{")
        for field, fs in schema.get("properties", {}).items():
            opt = "" if field in required else "?"
            lines.append(f"  {field}{opt}: {ts_type(fs)};")
        lines.append("}")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    text = render()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print(f"STALE: {OUT.relative_to(ROOT)} — run `make contracts` and commit.")
            return 1
        print("contracts.ts up to date.")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
