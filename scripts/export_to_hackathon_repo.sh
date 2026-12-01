#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:?Usage: ./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone [git-ref]}"
REF="${2:-HEAD}"

if [[ ! -d "$TARGET_DIR/.git" ]]; then
  echo "ERROR: $TARGET_DIR is not a git repository clone."
  exit 1
fi

./scripts/check_secrets.sh

TMP_EXPORT=$(mktemp -d)
trap 'rm -rf "$TMP_EXPORT"' EXIT

# Export only tracked files from git archive (no private history, no .env, no raw data)
git archive "$REF" | tar -x -C "$TMP_EXPORT"

# Optionally strip internal agent orchestration files if you want an ultra-clean submission
rm -rf "$TMP_EXPORT/.herdr"

rsync -av --delete --exclude='.git' "$TMP_EXPORT/" "$TARGET_DIR/"

echo ""
echo "Clean snapshot exported to: $TARGET_DIR"
echo "Next steps:"
echo "  cd \"$TARGET_DIR\""
echo "  git status"
echo "  git add -A && git commit -m \"DS2 Hackathon Greece Precision Agriculture AI Agent\""
echo "  git push"
