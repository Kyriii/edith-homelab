# FPL weekly plan

Joins two open-source tools. Advice only: no FPL login, and nothing changes the team.

1. [ADnocap/FPL-Optimizer](https://github.com/ADnocap/FPL-Optimizer) predicts each player's points for the next 3 gameweeks and suggests a plan.
2. `export_projections.py` writes those predictions in the solver's CSV format.
3. [solioanalytics/open-fpl-solver](https://github.com/solioanalytics/open-fpl-solver) plans from the same numbers, as a second opinion.

Both plans share one set of predictions, so agreement between them checks the planning, not the predictions.

## Setup (checked at commits 267ea71 and 3144bf1)

    # predictor
    python3 -m venv .venv && .venv/bin/pip install -e ".[dev]" pyarrow tqdm aiohttp
    .venv/bin/python scripts/model_release.py fetch
    .venv/bin/python -c "from fpl_optimizer.data.downloader import download_season as d; from fpl_optimizer.utils.constants import AVAILABLE_SEASONS as s; [d(x) for x in s[:-1]]"
    .venv/bin/python -c "from fpl_optimizer.data.collectors.fotmob import FotMobCollector as F; from fpl_optimizer.utils.constants import AVAILABLE_SEASONS as s; F().collect_all(seasons=s[:-1])"
    # solver
    uv sync --frozen

Needs network access to `fantasy.premierleague.com` and `data.fotmob.com`.

The model was also trained on last season's Understat totals, which these steps do not
fetch (the site was down for maintenance when this was set up), so the predictor's
DATA HEALTH block lists `prev_*` features. Bookmaker odds (`props_*`) are missing too.
On GW6-16 of 2026-27, filling in expected goals, expected assists and minutes from FPL's
own archive left accuracy unchanged (0.739 per-gameweek rank correlation either way).
The model rated Haaland low over those weeks (predicted 5.5, scored 6.8 on average),
so do not sell or bench him on its word alone.

## Run

    ./weekly.sh <team-id>

Set `PREDICTOR_DIR` and `SOLVER_DIR` if the tools live elsewhere. Chips go in `solver_settings.json`, e.g. `"use_bb": [20]`.
