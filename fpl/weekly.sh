#!/usr/bin/env bash
# Weekly FPL plan: ./weekly.sh <team-id>
# Advice only. Needs no FPL login and never changes the team.
set -euo pipefail
TEAM=${1:?usage: weekly.sh <team-id>}
[[ $TEAM =~ ^[0-9]+$ ]] || { echo "team id must be a number" >&2; exit 1; }
HERE=$(cd "$(dirname "$0")" && pwd)
PRED=${PREDICTOR_DIR:-/home/user/adnocap/fpl-optimizer}
SOLV=${SOLVER_DIR:-/home/user/solioanalytics/open-fpl-solver}

echo "##### 1. Predictor and its own 3-week plan"
(cd "$PRED" && .venv/bin/python scripts/gameweek.py --team-id "$TEAM" --horizon 3)

echo "##### 2. Hand the predictions to the solver"
"$PRED/.venv/bin/python" "$HERE/export_projections.py" --predictor "$PRED" --out "$SOLV/data/projections.csv"

echo "##### 3. Second opinion from the solver"
(cd "$SOLV/run" && uv run --frozen python solve.py --config "$HERE/solver_settings.json" --team_id "$TEAM")
