#!/usr/bin/env bash
set -euo pipefail

# Scan either a specified directory (e.g., archived git ref export) or tracked git files for secrets.
TARGET_PATH="${1:-}"
PATTERN='(KEYCLOAK_CLIENT_SECRET=[A-Za-z0-9._-]{8,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|Bearer [A-Za-z0-9._-]{20,}|sk-[A-Za-z0-9_-]{20,}|AIza[0-9A-Za-z_-]{30,})'

if [[ -n "$TARGET_PATH" ]]; then
  MATCHES=$(grep -rnI -E "$PATTERN" "$TARGET_PATH" \
    --exclude='.env.example' \
    --exclude='check_secrets.sh' \
    --exclude-dir='.git' || true)
else
  MATCHES=$(git grep -n -I -E "$PATTERN" -- . ':!.env.example' ':!scripts/check_secrets.sh' || true)
fi

if [[ -n "$MATCHES" ]]; then
  echo "ERROR: Potential secret detected:"
  echo "$MATCHES"
  exit 1
fi

echo "Secret scan passed."
