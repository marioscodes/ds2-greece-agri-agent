"""Probe the configured DS2 service and summarize candidate datasets."""

import json
import re
from pathlib import Path

import httpx

from services.ds2_ingest.client import DS2Client

PROBES = ("/openapi.json", "/docs", "/proxy/api-docs/", "/catalog")
MATCH = re.compile(r"greece|thessaly|agronit|digiagro|agri|soil", re.IGNORECASE)
CATALOG = Path("data/raw/catalog.json")


def _first_text(entry, keys):
    for key in keys:
        value = entry.get(key)
        if isinstance(value, (str, int)) and value != "":
            return str(value)
    return ""


def _records(payload):
    if isinstance(payload, dict):
        yield payload
        for child in payload.values():
            yield from _records(child)
    elif isinstance(payload, list):
        for child in payload:
            yield from _records(child)


def _catalog_lines(payload):
    for entry in _records(payload):
        dataset_id = _first_text(entry, ("id", "dataset_id", "datasetId", "identifier", "@id"))
        title = _first_text(entry, ("title", "name", "label"))
        endpoint = _first_text(entry, ("endpoint", "endpoint_path", "path", "accessURL", "downloadURL", "url"))
        description = _first_text(entry, ("description", "summary"))
        if (dataset_id or title) and MATCH.search(" ".join((dataset_id, title, endpoint, description))):
            yield f"{dataset_id} | {title} | {endpoint}"


def _compact(lines):
    summary = ""
    for line in dict.fromkeys(lines):
        line = " ".join(line.split())[:300] + "\n"
        if len((summary + line).encode("utf-8")) >= 2000:
            break
        summary += line
    return summary


def main() -> int:
    try:
        client = DS2Client()
    except ValueError:
        print("DS2 discovery configuration is missing or invalid.")
        return 1

    statuses = []
    matches = []
    catalog_saved = False
    for path in PROBES:
        try:
            if path == "/catalog":
                client.save_raw(path, None, CATALOG)
                payload = json.loads(CATALOG.read_bytes())
                matches.extend(_catalog_lines(payload))
                catalog_saved = True
            else:
                response = client.get(path)
                if path != "/docs" or "json" in response.headers.get("content-type", ""):
                    try:
                        payload = response.json()
                    except ValueError:
                        payload = {}
                    paths = payload.get("paths") if isinstance(payload, dict) else None
                    if isinstance(paths, dict):
                        spec = CATALOG.with_name("openapi" + path.replace("/", "_").rstrip("_") + ".json")
                        spec.parent.mkdir(parents=True, exist_ok=True)
                        spec.write_text(json.dumps(payload))
                        hits = [e for e in paths if MATCH.search(e)]
                        # agri-looking paths first, then every GET path (telemetry APIs are often generic)
                        gets = [e for e, ops in paths.items() if isinstance(ops, dict) and "get" in ops]
                        matches.extend(hits + [e for e in gets if e not in hits])
                        statuses.append(f"{path}: {len(paths)} paths saved to {spec}")
            statuses.append(f"{path} OK")
        except (httpx.HTTPError, OSError, ValueError, KeyError) as error:
            statuses.append(f"{path} unavailable ({type(error).__name__})")
    print(_compact(statuses + (matches or ["No matching datasets or endpoints found."])), end="")
    return 0 if catalog_saved else 1


if __name__ == "__main__":
    raise SystemExit(main())
