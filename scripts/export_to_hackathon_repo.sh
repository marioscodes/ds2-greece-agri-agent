#!/usr/bin/env bash
set -euo pipefail

TARGET_DIR="${1:?Usage: ./scripts/export_to_hackathon_repo.sh /path/to/official-hackathon-repo-clone [git-ref]}"
REF="${2:-HEAD}"

if [[ ! -d "$TARGET_DIR/.git" ]]; then
  echo "ERROR: $TARGET_DIR is not a git repository clone."
  exit 1
fi

TMP_EXPORT=$(mktemp -d)
trap 'rm -rf "$TMP_EXPORT"' EXIT

# Export ONLY tracked files from the specified Git ref (no private history, no .env, no raw caches)
git archive "$REF" | tar -x -C "$TMP_EXPORT"
rm -rf "$TMP_EXPORT/.herdr"

# Scan the exact exported ref contents (not just the local working tree)
./scripts/check_secrets.sh "$TMP_EXPORT"

# Sync cleanly WITHOUT wiping organizer-provided metadata files in the destination repo
rsync -av --delete \
  --exclude='.git' \
  --exclude='.github' \
  --exclude='LICENSE*' \
  --exclude='CODE_OF_CONDUCT*' \
  "$TMP_EXPORT/" "$TARGET_DIR/"

echo ""
echo "Clean snapshot of $REF exported to: $TARGET_DIR"
echo "Inspect before committing (script intentionally does not auto-commit or push):"
echo "  cd \"$TARGET_DIR\""
echo "  git status"
echo "  git diff --stat"
echo "  git add -A && git commit -m \"DS2 Hackathon Greece Precision Agriculture AI Agent\""
echo "  git push"
