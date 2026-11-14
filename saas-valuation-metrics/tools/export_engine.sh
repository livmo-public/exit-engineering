#!/usr/bin/env bash
# Export the SaaS valuation engine rules and test cases to JSON.
#
# Usage: tools/export_engine.sh [--check] [--commit <ref>]
#
# Without --check, the script writes into skill/data/ and tests/fixtures/.
# With --check, it exports to a temporary folder, diffs the result against the committed files,
# prints the differences, and exits 1 if there are any.
# --commit picks the calculator commit to export. The default is the pinned commit afb696d.
# `--check --commit origin/main` reports any drift between the committed files and the calculator's main branch.
# The written source_commit is the short hash of the commit that the ref names.
#
# The script only reads the calculator checkout (SVC_REPO). It uses `git archive` at one commit
# and links the checkout's node_modules into a temporary copy with a Windows junction.
# The archive holds components/ and app/page.tsx. The export reads them as text for the form order.
# It removes the junction with (Get-Item).Delete(), never with a recursive delete, because a
# recursive delete through the junction would destroy the real node_modules.
set -euo pipefail

COMMIT="afb696d"
MODE="write"
USAGE="usage: export_engine.sh [--check] [--commit <ref>]"
while [ "$#" -gt 0 ]; do
  case "$1" in
    --check) MODE="check"; shift ;;
    --commit)
      [ "$#" -ge 2 ] && [ -n "$2" ] || { echo "$USAGE" >&2; exit 2; }
      COMMIT="$2"; shift 2 ;;
    *) echo "$USAGE" >&2; exit 2 ;;
  esac
done

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
SVC_WIN="${SVC_REPO:-C:\\Users\\khale\\OneDrive\\Documents\\Cursor\\saas-valuation-calculator\\SaaS_Valuation_Calculator}"
SVC="$(cygpath -u "$SVC_WIN")"
FILES=(skill/data/inputs.json skill/data/ladders.json skill/data/flags.json skill/data/comps.json skill/data/engine.json tests/fixtures/engine_cases.json)

[ -d "$SVC/.git" ] || { echo "SVC_REPO is not a git checkout: $SVC_WIN" >&2; exit 1; }
[ -d "$SVC/node_modules/vitest" ] || { echo "no node_modules/vitest in $SVC_WIN" >&2; exit 1; }

SHORT="$(git -C "$SVC" rev-parse --verify --quiet --short=7 "$COMMIT^{commit}")" || {
  echo "the calculator checkout has no commit named $COMMIT" >&2; exit 1; }

STATUS_BEFORE="$(git -C "$SVC" status --porcelain)"
TMP="$(mktemp -d)"
OUT="$(mktemp -d)"

cleanup() {
  # Remove the junction first. Only then is a recursive delete of the temp folder safe.
  if [ -e "$TMP/node_modules" ]; then
    powershell.exe -NoProfile -Command "(Get-Item -LiteralPath '$(cygpath -w "$TMP")\\node_modules').Delete()" || true
  fi
  if [ -e "$TMP/node_modules" ]; then
    echo "WARNING: the junction in $TMP is still present. The temp folder was not removed." >&2
  else
    rm -rf "$TMP"
  fi
  rm -rf "$OUT"
}
trap cleanup EXIT

echo "Archiving $COMMIT ($SHORT) from $SVC_WIN"
git -C "$SVC" archive "$SHORT" lib data tests components app/page.tsx package.json tsconfig.json vitest.config.ts   | tar -x -C "$TMP"

# Keep the vite cache inside the temp copy, so the run writes nothing into the calculator's node_modules.
sed -i "s#plugins: \[react()\],#plugins: [react()], cacheDir: '.vite-cache',#" "$TMP/vitest.config.ts"
grep -q "cacheDir" "$TMP/vitest.config.ts" || echo "WARNING: could not set cacheDir; vite may write to the linked node_modules." >&2

powershell.exe -NoProfile -Command "New-Item -ItemType Junction -Path '$(cygpath -w "$TMP")\\node_modules' -Target '$SVC_WIN\\node_modules' | Out-Null"
cp "$HERE/export_engine/export.test.ts" "$TMP/tests/__export__.test.ts"

echo "Running the export (this takes 1 to 3 minutes)"
(cd "$TMP" && SVM_OUT="$(cygpath -m "$OUT")" SVM_COMMIT="$SHORT" npx vitest run tests/__export__.test.ts)

for f in "${FILES[@]}"; do
  [ -s "$OUT/$f" ] || { echo "export did not write $f" >&2; exit 1; }
done

if [ "$MODE" = "write" ]; then
  for f in "${FILES[@]}"; do
    mkdir -p "$(dirname "$ROOT/$f")"
    cp "$OUT/$f" "$ROOT/$f"
    echo "wrote $f"
  done
  RC=0
else
  RC=0
  for f in "${FILES[@]}"; do
    if [ ! -f "$ROOT/$f" ]; then echo "missing committed file: $f"; RC=1; continue; fi
    if ! diff -u "$ROOT/$f" "$OUT/$f"; then RC=1; fi
  done
  [ "$RC" -eq 0 ] && echo "export matches the committed files"
fi

# The calculator checkout must look the same as before.
STATUS_AFTER="$(git -C "$SVC" status --porcelain)"
if [ "$STATUS_BEFORE" != "$STATUS_AFTER" ]; then
  echo "WARNING: git status of the calculator checkout changed during the run." >&2
  RC=1
fi
exit "$RC"
