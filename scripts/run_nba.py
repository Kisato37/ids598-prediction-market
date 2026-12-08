"""Second inner bucket: NBA game winners (KXNBAGAME). Produces data/clean/nba/snapshots_priced.parquet
with the same schema as the weather slice, for the combined multi-bucket run (scripts/run_multi.py).

    python scripts/run_nba.py [--from build|snapshots|model|pricing]
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import build, features, nba_data, pricing  # noqa: E402
from pm.config import REPORTS, load_config  # noqa: E402
from pm.kalshi import event_target_date  # noqa: E402

STAGES = ["build", "snapshots", "model", "pricing"]
OUT = REPORTS / "multi"
NBA_SCHED_CLOSE_AFTER_TIP_H = 3.0


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def months(a, b):
    return [str(p) for p in pd.period_range(a, b, freq="M")]


def stage_build(cfg):
    k = build.build_kalshi_series([("NBA", "KXNBAGAME")])
    m = k["markets"]
    m["team"] = m["ticker"].str.rsplit("-", n=1).str[-1]
    g = nba_data.build_games()
    # join Kalshi events to ESPN games by ET date + team pair
    ev = m.groupby("event").agg(target_date=("target_date", "first"), teams=("team", lambda x: frozenset(x)))
    g["teams"] = [frozenset((h, a)) for h, a in zip(g["home"], g["away"])]
    gk = {(d, t): gid for d, t, gid in zip(g["date_et"], g["teams"], g["game_id"])}
    ev["game_id"] = [gk.get((d, t)) for d, t in zip(ev["target_date"], ev["teams"])]
    gi = g.set_index("game_id")
    ev["home"] = ev["game_id"].map(gi["home"])
    ev["tip_ts"] = ev["game_id"].map(gi["start_ts"])
    m = m.merge(ev[["game_id", "home", "tip_ts"]], left_on="event", right_index=True, how="left")
    m["is_home"] = (m["team"] == m["home"]).astype(float)
    # scheduled close = ESPN scheduled tip + 3 h (Kalshi's expected_expiration_time convention); the archived
    # close_ts is the actual close after the final buzzer and would leak game length / overtime
    m["sched_close_ts"] = m["tip_ts"] + NBA_SCHED_CLOSE_AFTER_TIP_H * 3600
    m["event_is_partition"] = m.groupby("event")["ticker"].transform("size") == 2
    k["markets"] = m
    for name, df in k.items():
        nba_data.save(df, name)
    nba_data.save(g.drop(columns="teams"), "games")
    hw = m[m["is_home"] == 1].merge(g[["game_id", "home_win"]], on="game_id")
    rep = {"n_events": int(m["event"].nunique()), "n_markets": int(len(m)),
           "events_joined_to_espn": float(ev["game_id"].notna().mean()),
           "unjoined_examples": ev[ev["game_id"].isna()].index[:5].tolist(),
           "result_agrees_with_espn": float((hw["result"] == hw["home_win"]).mean()),
           "markets_per_event": m.groupby("event").size().value_counts().to_dict(),
           "espn_games": int(len(g)), "espn_seasons": sorted(g["season"].unique().tolist()),
           "api_source_counts": m["api_source"].value_counts().to_dict(),
           "actual_close_minus_tip_h": ((m["close_ts"] - m["tip_ts"]) / 3600).describe().round(2).to_dict(),
           "expected_exp_minus_tip_h": ((m["expected_exp_ts"] - m["tip_ts"]) / 3600).describe().round(2).to_dict()}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(rep, open(OUT / "nba_integrity.json", "w"), indent=2, default=str)
    log(f"nba build: {rep}")


def stage_snapshots(cfg):
    m, b, t = nba_data.read("markets"), nba_data.read("bars"), nba_data.read("trades")
    m = m[m["tip_ts"].notna()]
    wend = m.groupby("event")["tip_ts"].first().to_dict()  # decide only before tip-off
    snap = features.build_snapshots(m, b, t, cfg, window_end=wend)
    snap = snap.merge(m[["ticker", "event_is_partition", "game_id", "is_home"]], on="ticker")
    nba_data.save(snap, "snapshots")
    log(f"nba snapshots: {len(snap):,} rows, in-window {snap['in_window'].sum():,}")


def stage_model(cfg):
    g = nba_data.read("games")
    tl = nba_data.elo_timeline(g)
    g = g.merge(nba_data.rest_days(g), on="game_id")
    nba_data.save(g, "games_feat")
    tr = nba_data.training_frame(g, tl)
    ms = months("2025-01", cfg["dates"]["kalshi_end"])
    params = nba_data.walk_forward(tr, ms)
    # out-of-sample skill on games (walk-forward by month), seasons with Kalshi coverage and before
    tr["month"] = pd.to_datetime(tr["date_et"]).dt.to_period("M").astype(str)
    oos = []
    for mth in months("2022-10", cfg["dates"]["kalshi_end"]):
        te = tr[tr["month"] == mth].dropna(subset=nba_data.FEATS)
        if te.empty:
            continue
        p = params.get(mth)
        if p is None:
            p = nba_data.walk_forward(tr, [mth])[mth]
        oos.append(te.assign(p=nba_data.predict(p, te[nba_data.FEATS].to_numpy())))
    oos = pd.concat(oos)
    ll = -np.mean(oos.home_win * np.log(oos.p) + (1 - oos.home_win) * np.log(1 - oos.p))
    base = oos.home_win.mean()
    skill = {"n_games_oos": int(len(oos)), "logloss_model": float(ll),
             "logloss_home_rate": float(-np.mean(oos.home_win * np.log(base) + (1 - oos.home_win) * np.log(1 - base))),
             "accuracy": float(((oos.p > 0.5) == (oos.home_win == 1)).mean()),
             "last_params": dict(zip(["const"] + nba_data.FEATS, np.round(params[ms[-1]], 4).tolist()))}
    json.dump(skill, open(OUT / "nba_model_skill.json", "w"), indent=2)
    log(f"nba model: {skill}")
    snap = nba_data.read("snapshots")
    w = snap[snap["in_window"]][["ticker", "t", "game_id", "is_home", "month"]].copy()
    f = nba_data.features_at(g, tl, w["game_id"].to_numpy(), w["t"].to_numpy())
    w["p_home"] = np.nan
    for mth, idx in w.groupby("month").groups.items():
        if mth in params:
            pos = w.index.get_indexer(idx)
            w.loc[idx, "p_home"] = nba_data.predict(params[mth], f.iloc[pos][nba_data.FEATS].to_numpy())
    w["p_mod"] = np.where(w["is_home"] == 1, w["p_home"], 1 - w["p_home"])
    snap = snap.merge(w[["ticker", "t", "p_mod"]], on=["ticker", "t"], how="left")
    nba_data.save(snap, "snapshots_model")


def stage_pricing(cfg):
    d = cfg["dates"]
    snap = nba_data.read("snapshots_model")
    snap, models = pricing.price_all(snap, months("2025-06", d["kalshi_end"]), "2025-04-01",
                                     months(d["valid_start"], d["kalshi_end"]), "2025-04-01")
    nba_data.save(snap, "snapshots_priced")
    vm = [m for m in months(d["valid_start"], d["valid_end"]) if m in models]
    last_valid = vm[-1] if vm else (sorted(models)[-1] if models else None)
    coefs = dict(zip(["intercept"] + pricing.FUSION_FEATURES, np.round(models[last_valid]["g"], 4).tolist())) \
        if last_valid else {}
    json.dump({"fusion_model_month": last_valid, "coef": coefs}, open(OUT / "nba_fusion_coefficients.json", "w"), indent=2)
    log(f"nba pricing: {coefs}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="build", choices=STAGES)
    a = ap.parse_args()
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    for st in STAGES[STAGES.index(a.start):]:
        log(f"=== nba {st}")
        globals()[f"stage_{st}"](cfg)
