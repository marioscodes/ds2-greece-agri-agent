"""HTTP client for configured DS2 endpoints."""

import os
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic

import httpx


def _required(name):
    value = os.getenv(name)
    if not value:
        raise ValueError(f"{name} is required")
    return value


class DS2Client:
    def __init__(self, timeout: float = 5.0):
        self.base_url = _required("DS2_BASE_URL")
        self.mode = os.getenv("DS2_AUTH_MODE", "none").lower()
        self.timeout = timeout
        self._token = None
        self._refresh_at = 0.0
        self._auth = None
        self._headers = {}
        if self.mode == "basic":
            self._auth = httpx.BasicAuth(_required("DS2_USERNAME"), _required("DS2_PASSWORD"))
        elif self.mode == "api_key":
            self._headers["X-API-Key"] = _required("DS2_API_KEY")
        elif self.mode not in {"keycloak", "none"}:
            raise ValueError("Unsupported DS2_AUTH_MODE")

    def _bearer(self):
        started = monotonic()
        if self._token and started < self._refresh_at:
            return self._token
        data = {"client_id": _required("DS2_KEYCLOAK_CLIENT_ID"), "grant_type": "client_credentials"}
        if username := os.getenv("DS2_USERNAME"):
            data.update(grant_type="password", username=username, password=_required("DS2_PASSWORD"))
        if secret := os.getenv("DS2_KEYCLOAK_CLIENT_SECRET"):
            data["client_secret"] = secret
        response = httpx.post(_required("DS2_KEYCLOAK_TOKEN_URL"), data=data, timeout=self.timeout)
        response.raise_for_status()
        token = response.json()
        lifetime = float(token.get("expires_in", 0))
        self._refresh_at = started + lifetime - min(30, lifetime / 10)
        self._token = token["access_token"]
        return self._token

    def _request_args(self, path, params):
        relative = httpx.URL(path)
        if relative.scheme or relative.host or path.startswith("//"):
            raise ValueError("DS2 endpoints must be relative to DS2_BASE_URL")
        headers = self._headers.copy()
        if self.mode == "keycloak":
            headers["Authorization"] = f"Bearer {self._bearer()}"
        url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        return {"url": url, "params": params, "headers": headers, "auth": self._auth, "timeout": self.timeout}

    def get(self, path, params=None) -> httpx.Response:
        response = httpx.get(**self._request_args(path, params))
        response.raise_for_status()
        return response

    def get_json(self, path, params=None):
        return self.get(path, params).json()

    def save_raw(self, path, params, out_file) -> dict:
        out_file = Path(out_file)
        if not out_file.is_absolute() and out_file.parent == Path("."):
            out_file = Path("data/raw") / out_file
        out_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with httpx.stream("GET", **self._request_args(path, params)) as response:
                response.raise_for_status()
                with NamedTemporaryFile(dir=out_file.parent, delete=False) as handle:
                    temporary = Path(handle.name)
                    for chunk in response.iter_bytes():
                        handle.write(chunk)
                temporary.replace(out_file)
                return {
                    "dataset_id": (params or {}).get("dataset_id") or out_file.stem,
                    "endpoint_path": httpx.URL(path).path,
                    "fetched_at_utc": datetime.now(UTC).isoformat(),
                    "status": response.status_code,
                }
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
