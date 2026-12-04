#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

IMAGE_REPO="${IMAGE_REPO:-ghcr.io/marioscodes/agrisense-ds2}"
HELM_IMAGE="${HELM_IMAGE:-alpine/helm:latest}"
CHART_REL="charts/agrisense-ds2"
DIST_REL="dist/charts"
BUNDLE_REL="data/snapshots/latest/bundle_state.json"

VERSION="0.1.0"
VERSION_SET=0
NO_BUILD=0

usage() {
  cat <<'EOF'
Usage: scripts/release.sh [VERSION] [--no-build]

Builds the linux/amd64 container image, packages the Helm chart into dist/charts/,
writes dist/charts/release_manifest.json, and prints push commands without running them.

Options:
  VERSION     Chart and image version tag (default: 0.1.0)
  --no-build  Skip docker build (still packages Helm chart and writes release manifest)
  -h, --help  Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-build)
      NO_BUILD=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    -*)
      echo "ERROR: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
    *)
      if [[ "${VERSION_SET}" -eq 1 ]]; then
        echo "ERROR: Unexpected extra argument: $1" >&2
        usage >&2
        exit 2
      fi
      VERSION="$1"
      VERSION_SET=1
      shift
      ;;
  esac
done

if [[ -z "${VERSION}" ]]; then
  echo "ERROR: Version must not be empty" >&2
  exit 2
fi

BUNDLE_PATH="${REPO_ROOT}/${BUNDLE_REL}"
CHART_DIR="${REPO_ROOT}/${CHART_REL}"
DIST_DIR="${REPO_ROOT}/${DIST_REL}"

if [[ ! -f "${BUNDLE_PATH}" ]]; then
  echo "ERROR: Missing snapshot bundle at ${BUNDLE_PATH}" >&2
  exit 1
fi

if [[ ! -d "${CHART_DIR}" ]]; then
  echo "ERROR: Missing Helm chart directory at ${CHART_DIR}" >&2
  exit 1
fi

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

GIT_COMMIT="$(git -C "${REPO_ROOT}" rev-parse HEAD)"
GIT_SHORT="$(git -C "${REPO_ROOT}" rev-parse --short HEAD)"

IMAGE_VERSION_TAG="${IMAGE_REPO}:${VERSION}"
IMAGE_SHA_TAG="${IMAGE_REPO}:${GIT_SHORT}"

# 1. Build linux/amd64 container image (unless --no-build)
if [[ "${NO_BUILD}" -eq 0 ]]; then
  echo "[1/3] Building ${IMAGE_VERSION_TAG} and ${IMAGE_SHA_TAG} (linux/amd64)..."
  "${ENGINE}" build \
    --platform linux/amd64 \
    -t "${IMAGE_VERSION_TAG}" \
    -t "${IMAGE_SHA_TAG}" \
    "${REPO_ROOT}"
else
  echo "[1/3] Skipping container build (--no-build)."
fi

IMAGE_ID=""
if command -v "${ENGINE}" >/dev/null 2>&1; then
  IMAGE_ID="$("${ENGINE}" image inspect -f '{{.Id}}' "${IMAGE_VERSION_TAG}" 2>/dev/null || true)"
fi

# 2. Package Helm chart into dist/charts/
mkdir -p "${DIST_DIR}"
echo "[2/3] Packaging Helm chart ${CHART_REL} (version=${VERSION}) into ${DIST_REL}/..."
if command -v helm >/dev/null 2>&1; then
  helm package "${CHART_DIR}" \
    --version "${VERSION}" \
    --app-version "${VERSION}" \
    -d "${DIST_DIR}"
else
  MOUNT_OPT=""
  if command -v getenforce >/dev/null 2>&1 && [[ "$(getenforce 2>/dev/null || true)" == "Enforcing" ]]; then
    MOUNT_OPT=":z"
  fi
  "${ENGINE}" run --rm \
    -u "$(id -u):$(id -g)" \
    -e HELM_CACHE_HOME=/tmp/.helm/cache \
    -e HELM_CONFIG_HOME=/tmp/.helm/config \
    -e HELM_DATA_HOME=/tmp/.helm/data \
    -v "${REPO_ROOT}:/work${MOUNT_OPT}" \
    -w /work \
    "${HELM_IMAGE}" \
    package "${CHART_REL}" \
      --version "${VERSION}" \
      --app-version "${VERSION}" \
      -d "${DIST_REL}"
fi

CHART_TGZ_REL="${DIST_REL}/agrisense-ds2-${VERSION}.tgz"
CHART_TGZ_PATH="${REPO_ROOT}/${CHART_TGZ_REL}"
if [[ ! -f "${CHART_TGZ_PATH}" ]]; then
  echo "ERROR: Expected packaged chart not found at ${CHART_TGZ_PATH}" >&2
  exit 1
fi

# 3. Write dist/charts/release_manifest.json
MANIFEST_REL="${DIST_REL}/release_manifest.json"
MANIFEST_PATH="${REPO_ROOT}/${MANIFEST_REL}"
echo "[3/3] Writing ${MANIFEST_REL}..."

python3 - "${GIT_COMMIT}" "${BUNDLE_PATH}" "${VERSION}" "${CHART_TGZ_REL}" "${CHART_TGZ_PATH}" "${IMAGE_VERSION_TAG}" "${IMAGE_ID}" "${MANIFEST_PATH}" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

(
    git_commit,
    bundle_path_s,
    chart_version,
    chart_tgz_rel,
    chart_tgz_path_s,
    image_ref,
    image_id,
    manifest_path_s,
) = sys.argv[1:]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


bundle_path = Path(bundle_path_s)
bundle_data = json.loads(bundle_path.read_text(encoding="utf-8"))
bundle_version = bundle_data["manifest"]["bundle_version"]

manifest = {
    "git_commit": git_commit,
    "bundle_version": bundle_version,
    "bundle_sha256": sha256_file(bundle_path),
    "chart_version": chart_version,
    "chart_tgz": chart_tgz_rel,
    "chart_tgz_sha256": sha256_file(Path(chart_tgz_path_s)),
    "image": image_ref,
    "image_id": image_id or None,
}

out_path = Path(manifest_path_s)
out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
PY

echo ""
echo "Release artifacts ready:"
echo "  Chart:    ${CHART_TGZ_REL}"
echo "  Manifest: ${MANIFEST_REL}"
echo ""
echo "Manual publish commands (NOT executed automatically):"
echo "  # 1. Authenticate to GHCR (requires write:packages scope)"
echo "  gh auth token | ${ENGINE} login ghcr.io -u marioscodes --password-stdin"
echo "  # 2. Push both version and git-sha image tags"
echo "  ${ENGINE} push ${IMAGE_VERSION_TAG}"
echo "  ${ENGINE} push ${IMAGE_SHA_TAG}"
echo "  # 3. Verify package visibility is Public on GitHub Packages, then upload ${CHART_TGZ_REL} to DS2 Marketplace."
