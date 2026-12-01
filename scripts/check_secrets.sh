#!/usr/bin/env bash
set -euo pipefail

# Scan tracked files for accidental secrets before committing or exporting.
PATTERN='(KEYCLOAK_CLIENT_SECRET=[A-Za-z0-9._-]{8,}|BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY|Bearer [A-Za-z0-9._-]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,})'

MATCHES=$(git grep -n -I -E "$PATTERN" -- . ':!.env.example' ':!scripts/check_secrets.sh' || true)
if [[ -n "$MATCHES" ]]; then
  echo "ERROR: Potential secret detected in tracked files:"
  echo "$MATCHES"
  exit 1
fi

echo "Secret scan passed."
