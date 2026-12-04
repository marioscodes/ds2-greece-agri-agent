#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

IMAGE_TAG="${IMAGE_TAG:-agrisense-ds2:smoke}"
CONTAINER_NAME="${CONTAINER_NAME:-agrisense-ds2-smoke-$$}"
HOST_PORT="${HOST_PORT:-8000}"
WAIT_SECONDS="${WAIT_SECONDS:-30}"

pick_engine() {
  if [[ -n "${CONTAINER_ENGINE:-}" ]]; then
    echo "${CONTAINER_ENGINE}"
    return
  fi
  if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    echo "docker"
    return
  fi
  if command -v podman >/dev/null 2>&1 && podman info >/dev/null 2>&1; then
    echo "podman"
    return
  fi
  echo "docker"
}

ENGINE="$(pick_engine)"

cleanup() {
  "${ENGINE}" rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() {
  local msg="$1"
  echo "FAIL: ${msg}" >&2
  if "${ENGINE}" ps -a --format '{{.Names}}' 2>/dev/null | grep -Fxq "${CONTAINER_NAME}"; then
    echo "--- container logs (${CONTAINER_NAME}) ---" >&2
    "${ENGINE}" logs "${CONTAINER_NAME}" >&2 || true
  fi
  exit 1
}

echo "[1/4] Building ${IMAGE_TAG} with ${ENGINE} (linux/amd64)..."
"${ENGINE}" build --platform linux/amd64 -t "${IMAGE_TAG}" "${REPO_ROOT}" \
  || fail "container build failed"

echo "[2/4] Starting ${CONTAINER_NAME} (--read-only --tmpfs /tmp -p ${HOST_PORT}:8000, zero keys)..."
RUN_ARGS=(
  run -d
  --name "${CONTAINER_NAME}"
  --read-only
  --tmpfs /tmp
  -p "${HOST_PORT}:8000"
)
if [[ -n "${SMOKE_DATA_SOURCE:-}" ]]; then
  RUN_ARGS+=(-e "DATA_SOURCE=${SMOKE_DATA_SOURCE}")
fi
"${ENGINE}" "${RUN_ARGS[@]}" "${IMAGE_TAG}" >/dev/null \
  || fail "container failed to start"

echo "[3/4] Waiting up to ${WAIT_SECONDS}s for GET /healthz..."
HEALTH_OK=0
for ((i = 1; i <= WAIT_SECONDS; i++)); do
  RUNNING="$("${ENGINE}" inspect -f '{{.State.Running}}' "${CONTAINER_NAME}" 2>/dev/null || echo "false")"
  if [[ "${RUNNING}" != "true" ]]; then
    fail "container exited before becoming healthy"
  fi
  if curl -fsS --max-time 3 "http://127.0.0.1:${HOST_PORT}/healthz" >/dev/null 2>&1; then
    HEALTH_OK=1
    echo "  /healthz OK (${i}s)"
    break
  fi
  sleep 1
done

if [[ "${HEALTH_OK}" -ne 1 ]]; then
  fail "/healthz did not return 200 within ${WAIT_SECONDS}s"
fi

echo "[4/4] Checking GET /api/status and GET /mobile..."
STATUS_BODY="$(curl -fsS --max-time 5 "http://127.0.0.1:${HOST_PORT}/api/status")" \
  || fail "GET /api/status failed"
if [[ -z "${STATUS_BODY}" ]]; then
  fail "GET /api/status returned empty body"
fi
echo "  /api/status OK (${#STATUS_BODY} bytes)"

MOBILE_CODE="$(curl -sS -o /dev/null -w '%{http_code}' --max-time 5 "http://127.0.0.1:${HOST_PORT}/mobile")" \
  || fail "GET /mobile request failed"
if [[ "${MOBILE_CODE}" != "200" ]]; then
  fail "GET /mobile returned HTTP ${MOBILE_CODE} (expected 200)"
fi
echo "  /mobile OK (HTTP ${MOBILE_CODE})"

echo "PASS: ${IMAGE_TAG} passed zero-key read-only smoke test on port ${HOST_PORT}"
