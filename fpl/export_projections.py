"""Predictor -> solver bridge: write the predictor's expected points in the CSV
layout open-fpl-solver reads (ID, Name, Pos, Team, Value, <gw>_xMins, <gw>_Pts).

Run with the predictor's Python, after its scripts/gameweek.py has refreshed the data.
"""
import argparse
import csv
from pathlib import Path

POS = {1: "G", 2: "D", 3: "M", 4: "F"}


def write_csv(bootstrap, rows, gws, out):
    """rows: element id -> (points per GW, chance of playing per GW)."""
    teams = {t["id"]: t["name"] for t in bootstrap["teams"]}
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["ID", "Name", "Pos", "Team", "Value"]
                   + [f"{g}_{c}" for g in gws for c in ("xMins", "Pts")])
        for el in bootstrap["elements"]:
            pts, play = rows.get(el["id"], ([0.0] * len(gws), [0.0] * len(gws)))
            cells = []
            for p, q in zip(pts, play):
                # Minutes are approximate (chance of playing x 90). The solver only
                # uses them to filter the player pool, not to score players.
                cells += [round(90 * q), round(p, 3)]
            w.writerow([el["id"], el["web_name"], POS[el["element_type"]],
                        teams[el["team"]], el["now_cost"] / 10] + cells)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--predictor", type=Path, required=True)
    ap.add_argument("--horizon", type=int, default=3)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    from fpl_optimizer.data.collectors.fpl_live import LiveFPLCollector
    from fpl_optimizer.live.pool import build_live_horizon_candidates
    from fpl_optimizer.live.predict import predict_horizon_live
    from fpl_optimizer.utils.constants import CURRENT_SEASON

    data = a.predictor / "data"
    bootstrap = LiveFPLCollector(data_dir=data, season=CURRENT_SEASON).fetch_bootstrap()
    gw = next(e["id"] for e in bootstrap["events"] if e["is_next"])
    gws = list(range(gw, min(gw + a.horizon, 39)))
    health = []
    preds = predict_horizon_live(data, a.predictor / "models" / "prod_2026-27",
                                 CURRENT_SEASON, gw, len(gws), health=health)
    if preds.empty:
        raise SystemExit("No predictions: run the predictor's gameweek.py first.")
    # Same injury/suspension scaling as the predictor's own planner.
    cands = build_live_horizon_candidates(
        bootstrap, preds, gws, always_include={e["id"] for e in bootstrap["elements"]})
    write_csv(bootstrap, {c.element_id: (c.xpts, c.p_play) for c in cands}, gws, a.out)
    print(f"Wrote {len(cands)} players, GW{gws[0]}-{gws[-1]} -> {a.out}")
    for h in health:
        print("DATA HEALTH:", h)


if __name__ == "__main__":
    main()
