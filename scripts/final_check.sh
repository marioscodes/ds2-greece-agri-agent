#!/usr/bin/env bash
set +x
set -u
set -o pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." || exit 1

steps=()
results=()
failed=0
server_pid=
container_id=
work_dir=

stop_server() {
    if [[ -n $server_pid ]]; then
        kill "$server_pid" 2>/dev/null || true
        wait "$server_pid" 2>/dev/null || true
        server_pid=
    fi
}

stop_container() {
    if [[ -n $container_id ]]; then
        docker stop "$container_id" >/dev/null || return 1
        container_id=
    fi
}

cleanup() {
    stop_server
    stop_container || true
    if [[ -n $work_dir ]]; then
        rm -rf -- "$work_dir"
    fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

record() {
    steps+=("$1")
    results+=("$2")
}

check() {
    local label=$1
    shift
    printf '\n-- %s --\n' "$label"
    if "$@"; then
        record "$label" PASS
    else
        record "$label" FAIL
        failed=1
        return 1
    fi
}

check_git() {
    local sha branch remote_sha changes
    sha=$(git rev-parse --short HEAD) || return 1
    printf 'HEAD %s\n' "$sha"
    branch=$(git symbolic-ref --quiet --short HEAD)
    if [[ -z $branch ]]; then
        remote_sha=$(git rev-parse --verify refs/remotes/origin/main) || return 1
        if [[ $(git rev-parse HEAD) != "$remote_sha" ]]; then
            echo 'Detached HEAD must match origin/main.'
            return 1
        fi
    elif [[ $branch != main ]]; then
        printf 'Expected main, found %s.\n' "$branch"
        return 1
    fi
    changes=$(git status --porcelain --untracked-files=normal) || return 1
    if [[ -n $changes ]]; then
        echo 'Working tree is dirty.'
        return 1
    fi
}

check_secrets() {
    # The scanner reports matching lines, which can contain credentials.
    if ./scripts/check_secrets.sh >/dev/null 2>&1; then
        echo 'Secret scan passed.'
    else
        echo 'Secret scan failed. Scanner output was withheld.'
        return 1
    fi
}

check_snapshot() {
    uv run python - <<'PY'
import hashlib
from pathlib import Path

from contracts.models import BundleState

snapshot = Path("data/snapshots/latest")
bundle = BundleState.model_validate_json((snapshot / "bundle_state.json").read_bytes())
expected = {
    "O11.1": "CHECK_SENSOR",
    "A49.1": "CHECK_SENSOR",
    "Z1.1": "WATER",
    "D3.1": "NO_WATER",
}
verdicts = {}
clips = 0
for parcel in bundle.parcels:
    card = parcel.card
    if card.parcel_id in verdicts:
        raise SystemExit(f"Duplicate parcel card: {card.parcel_id}")
    verdicts[card.parcel_id] = card.verdict
    for clip in card.audio:
        path = snapshot / "audio" / Path(clip.audio_path).name
        with path.open("rb") as audio_file:
            actual = hashlib.file_digest(audio_file, "sha256").hexdigest()
        if actual != clip.sha256:
            raise SystemExit(f"Audio SHA-256 mismatch: {path}")
        clips += 1
for parcel_id, verdict in expected.items():
    if verdicts.get(parcel_id) != verdict:
        raise SystemExit(f"{parcel_id}: expected {verdict}, got {verdicts.get(parcel_id)}")
print(f"Validated snapshot, four expected verdicts, and {clips} audio hashes.")
PY
}

build_frontend() (
    cd frontend && npm ci --silent && npm run build
)

http_status() {
    local url=$1 expected=$2 actual
    actual=$(curl --silent --max-time 2 --output /dev/null --write-out '%{http_code}' "$url") &&
        [[ $actual == "$expected" ]]
}

wait_for_health() {
    local base=$1 pid=${2:-} attempt
    for ((attempt = 0; attempt < 30; attempt++)); do
        if [[ -n $pid ]] && ! kill -0 "$pid" 2>/dev/null; then
            break
        fi
        if http_status "$base/healthz" 200; then
            return 0
        fi
        sleep 1
    done
    printf 'Server did not become healthy at %s.\n' "$base"
    return 1
}

start_server() {
    local mode=$1 python_bin
    if http_status "$local_base/healthz" 200; then
        echo 'Port 8790 already serves a healthy application.'
        return 1
    fi
    python_bin=$(uv run python -c 'import sys; print(sys.executable)') || return 1
    (
        export DATA_SOURCE=snapshot SNAPSHOT_DIR=data/snapshots/latest
        export DUCKDB_PATH=:memory: APP_BASE_PATH=
        if [[ $mode == deterministic_fallback ]]; then
            # The app's .env loader preserves already-set environment variables.
            export LLM_API_KEY=
        fi
        exec "$python_bin" -m uvicorn services.agent_api.app:app --host 127.0.0.1 --port 8790
    ) >/dev/null 2>&1 &
    server_pid=$!
    wait_for_health "$local_base" "$server_pid"
}

evaluate_ask() {
    local mode=$1 status=0
    if start_server "$mode"; then
        uv run python scripts/eval_ask.py --base "$local_base" --expect-mode "$mode" >/dev/null 2>&1 || status=$?
        printf 'Ask eval (%s) exited with status %d.\n' "$mode" "$status"
    else
        status=1
    fi
    stop_server
    return "$status"
}

verify_live() {
    local status=0
    if start_server deterministic_fallback; then
        curl --fail --silent --max-time 30 --request POST "$local_base/api/ds2/verify-live" |
            uv run python -c '
import json
import sys

try:
    result = json.load(sys.stdin)
    valid = result["call_status"] == "ok" and result["overlap_count"] > 0
except (ValueError, KeyError, TypeError):
    valid = False
sys.exit(0 if valid else 1)
' || status=1
        if ((status != 0)); then
            echo 'Verify Live did not return call_status=ok with positive overlap_count.'
        fi
    else
        status=1
    fi
    stop_server
    return "$status"
}

smoke_docker() {
    local base=http://127.0.0.1:8791 status=0
    container_id=$(docker run --detach --rm --read-only --tmpfs /tmp \
        --publish 127.0.0.1:8791:8000 "$image") || return 1
    if wait_for_health "$base"; then
        http_status "$base/mobile" 200 || { echo 'Docker /mobile did not return 200.'; status=1; }
        http_status "$base/api/final-check-unknown" 404 || { echo 'Docker unknown API path did not return 404.'; status=1; }
        docker exec "$container_id" test ! -e /app/.env || { echo 'Could not verify absence of /app/.env.'; status=1; }
    else
        status=1
    fi
    stop_container || status=1
    return "$status"
}

save_marketplace() {
    local destination="$PWD/dist/marketplace"
    mkdir -p "$destination" || return 1
    work_dir=$(mktemp -d "$destination/.final-check.XXXXXX") || return 1
    docker save -o "$work_dir/greench-agrisense_0.1.0.tar" "$image" || return 1
    (
        cd charts/hackathon/greenchagrisense &&
            zip -q -r "$work_dir/greenchagrisense-chart-contents.zip" .
    ) || return 1
    mv -- "$work_dir/greench-agrisense_0.1.0.tar" "$work_dir/greenchagrisense-chart-contents.zip" "$destination/"
}

local_base=http://127.0.0.1:8790
image=greench-agrisense:0.1.0

check 'Git revision and clean tree' check_git
check 'Pytest' uv run pytest -q
check 'Contract check' make contract-check
check 'Secret scan' check_secrets
check 'Snapshot and audio' check_snapshot
if [[ ${SKIP_FRONTEND:-0} == 1 ]]; then
    record 'Frontend build' SKIP
else
    check 'Frontend build' build_frontend
fi
check 'Deterministic Ask eval' evaluate_ask deterministic_fallback
if [[ ${WITH_LLM:-0} == 1 ]]; then
    check 'LLM Ask eval' evaluate_ask llm
else
    record 'LLM Ask eval' SKIP
fi
if [[ ${WITH_LIVE:-0} == 1 ]]; then
    check 'DS2 Verify Live' verify_live
else
    record 'DS2 Verify Live' SKIP
fi
if [[ ${SKIP_DOCKER:-0} == 1 ]]; then
    record 'Docker build' SKIP
    record 'Docker smoke test' SKIP
    record 'Marketplace artifacts' SKIP
else
    if check 'Docker build' docker build -t "$image" .; then
        check 'Docker smoke test' smoke_docker
        if [[ ${SAVE_TAR:-0} == 1 ]]; then
            check 'Marketplace artifacts' save_marketplace
        else
            record 'Marketplace artifacts' SKIP
        fi
    else
        record 'Docker smoke test' SKIP
        record 'Marketplace artifacts' SKIP
    fi
fi

printf '\n%-30s %s\n' 'Check' 'Result'
printf '%-30s %s\n' '------------------------------' '------'
for index in "${!steps[@]}"; do
    printf '%-30s %s\n' "${steps[index]}" "${results[index]}"
done
exit "$failed"
