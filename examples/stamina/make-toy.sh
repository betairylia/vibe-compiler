#!/usr/bin/env bash
# Make a small project to try /spec-align and /spec-impl on: no engine, no build.
#   bash examples/stamina/make-toy.sh [target folder]     (default: ./toy-stamina)
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
REPO="$(cd "$HERE/../.." && pwd -P)"
DST="${1:-toy-stamina}"
[ -e "$DST" ] && { echo "$DST exists: remove it first"; exit 1; }
mkdir -p "$DST/Specs" "$DST/traces"

# The owner's Specs: its own git repository.
cp "$HERE/stamina.vibe" "$DST/Specs/stamina.vibe"
git -C "$DST/Specs" init -q
git -C "$DST/Specs" add stamina.vibe
git -C "$DST/Specs" -c user.name=owner -c user.email=owner@example.invalid commit -q -m "stamina"

# The code: one file. It has no load of the save yet.
cp "$HERE/sim.py" "$DST/game.py"
printf 'Specs/\ntraces/\n' > "$DST/.gitignore"
{
  cat <<'MD'
# Toy project for the spec workflow

- The code is `game.py` (Python). It is the whole program.
- Scenario `main`: `python game.py > traces/main.jsonl`. Traces go to `traces/` (not tracked).
- Baseline: the rows with `src` = `world`.
- Validation of the project: `python game.py` exits with 0.

MD
  cat "$REPO/CLAUDE-snippet.md"
} > "$DST/CLAUDE.md"
git -C "$DST" init -q
git -C "$DST" add .gitignore CLAUDE.md game.py
git -C "$DST" -c user.name=owner -c user.email=owner@example.invalid commit -q -m "toy project"
echo "made $DST. Open it in Claude Code and type /spec-align"
