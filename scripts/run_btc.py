"""Third inner bucket: BTC daily 17:00 ET above/below ladder (KXBTCD, Financials macro bucket).
Produces data/clean/btc/snapshots_priced.parquet with the same schema as the other buckets.

    python scripts/run_btc.py [--from build|model|pricing]

Private model: Student-t predictive distribution of log(S_T / S_t) with a HAR-style scale
(log sigma linear in log realized variances over 1 h / 24 h / 7 d, log horizon and a weekend flag),
fitted on free Coinbase 5-minute candles and refit monthly (walk-forward, 2-day embargo).
"""
import argparse
import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import btc_data, build, features, pricing, risk  # noqa: E402
from pm.config import RAW, REPORTS, load_config  # noqa: E402

STAGES = ["build", "model", "pricing"]
OUT = REPORTS / "multi"
BATCH = 30                  # events per build batch (1-minute bars are dropped after each batch)
DECISION_STOP_H = 1.0       # last decision 1 h before the 17:00 ET settlement
DECISION_HORIZON_H = 24     # first decision 24 h before settlement (model trained on h = 1..24)


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def months(a, b):
    return [str(p) for p in pd.period_range(a, b, freq="M")]


def stage_build(cfg):
    paths = sorted(glob.glob(str(RAW / "kalshi" / "KXBTCD" / "KXBTCD-*.json.gz")))
    mk, snaps = [], []
    for i in range(0, len(paths), BATCH):
        k = build.build_kalshi_series([("BTC", "KXBTCD")], files={"KXBTCD": paths[i:i + BATCH]})
        m = k["markets"]
        m["sched_close_ts"] = m["close_ts"]  # time-based contract: close is the scheduled 17:00 ET instant
        # markets that never traded are not downloaded (no fill is possible under the fill model); drop any
        # bars of such markets fetched before that rule so every event is treated the same way
        zero = set(m.loc[m["volume"].fillna(0) == 0, "ticker"])
        bars = k["bars"][~k["bars"]["ticker"].isin(zero)]
        wend = (m.groupby("event")["sched_close_ts"].first() - DECISION_STOP_H * 3600).to_dict()
        sn = features.build_snapshots(m, bars, k["trades"], cfg, window_end=wend)
        sn = _add_quoteless_rows(sn, m, wend)
        # Friday events open a week early; every event is traded only in its last 24 h (the horizon range the
        # model is trained on). Earlier rows carry no positions, so they are dropped.
        sn = sn[sn["t"] >= sn["sched_close_ts"] - (DECISION_HORIZON_H + 1) * 3600].copy()
        sn["in_window"] &= sn["t"] >= sn["sched_close_ts"] - DECISION_HORIZON_H * 3600
        snaps.append(sn)
        mk.append(m)
        log(f"btc build batch {i // BATCH + 1}/{(len(paths) + BATCH - 1) // BATCH}: "
            f"{m['event'].nunique()} events, {len(k['bars']):,} bars, {len(k['trades']):,} trades")
    m = pd.concat(mk, ignore_index=True)
    m["event_is_ladder"] = m.groupby("event")["strike_type"].transform(lambda s: s.eq("greater").all())
    m["event_is_partition"] = False
    snap = pd.concat(snaps, ignore_index=True)
    snap = snap.merge(m[["ticker", "event_is_partition", "event_is_ladder"]], on="ticker")
    btc_data.save(m, "markets")
    btc_data.save(snap, "snapshots")
    _integrity(m, snap)


def _add_quoteless_rows(sn, m, wend):
    """Ladder events need every strike at every decision time. Strikes without any bars (never traded)
    get rows with no quote; their posterior is the model probability (EB fallback) and they are never
    trade candidates (no bid/ask)."""
    have = set(sn["ticker"])
    miss = m[~m["ticker"].isin(have)]
    if miss.empty:
        return sn
    grid = sn[["event", "t"]].drop_duplicates()
    add = miss[["ticker", "event"]].merge(grid, on="event")
    cols = ["ticker", "city", "target_date", "strike_type", "floor", "cap", "close_ts", "sched_close_ts",
            "settle_ts", "result", "settlement_value", "rules_source"]
    add = add.merge(m[cols], on="ticker")
    add["in_window"] = add["t"] <= add["event"].map(wend)
    add["tau_close_h"] = (add["sched_close_ts"] - add["t"]) / 3600.0
    add["z_logtau"] = np.log1p(add["tau_close_h"].clip(lower=0))
    add["month"] = pd.to_datetime(add["target_date"]).dt.to_period("M").astype(str)
    return pd.concat([sn, add.reindex(columns=sn.columns)], ignore_index=True)


def _integrity(m, snap):
    g = btc_data.load_grid()
    ev = m.groupby("event").agg(close_ts=("close_ts", "first"), td=("target_date", "first"),
                                expv=("expiration_value", "first"), n=("ticker", "size"))
    T17 = pd.Series(btc_data.settle_times(str(ev["td"].min()), str(ev["td"].max())))
    ev["close_is_17et"] = ev["close_ts"].isin(set(T17))
    ev["cb_T"] = btc_data.price_at(g, ev["close_ts"].to_numpy(np.int64))
    ev["basis_bp"] = 1e4 * (ev["expv"] / ev["cb_T"] - 1)
    mm = m.merge(ev[["cb_T"]], left_on="event", right_index=True)
    mm = mm[mm["result"].notna()]
    agree = ((mm["cb_T"] > mm["floor"]).astype(float) == mm["result"])
    near = (mm["floor"] / mm["cb_T"] - 1).abs() < 0.002
    real = [risk.realized_category(np.arange(1, len(x) + 1), np.full(len(x), len(x)), x.sort_values("floor")["result"])
            for _, x in m.groupby("event")]
    rep = {"n_events": int(m["event"].nunique()), "n_markets": int(len(m)),
           "markets_per_event": m.groupby("event").size().value_counts().sort_index().to_dict(),
           "strike_types": m["strike_type"].value_counts(dropna=False).to_dict(),
           "strikes_inferred": int(m["strike_inferred"].sum()),
           "events_ladder": float(m.groupby("event")["event_is_ladder"].first().mean()),
           "close_is_17_ET": float(ev["close_is_17et"].mean()),
           "results_monotone_in_strike": float(np.mean([r is not None for r in real])),
           "coinbase_vs_kalshi_result_agreement": float(agree.mean()),
           "agreement_within_0.2pct_of_strike": float(agree[near].mean()) if near.any() else None,
           "n_markets_within_0.2pct": int(near.sum()),
           "brti_minus_coinbase_bp": ev["basis_bp"].describe().round(2).to_dict(),
           "api_source_counts": m["api_source"].value_counts().to_dict(),
           "snapshot_rows": int(len(snap)), "in_window_rows": int(snap["in_window"].sum()),
           "target_dates": [str(ev["td"].min()), str(ev["td"].max())]}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(rep, open(OUT / "btc_integrity.json", "w"), indent=2, default=str)
    log(f"btc integrity: {rep}")


def stage_model(cfg):
    g = btc_data.load_grid()
    tr = btc_data.training_frame(g)
    ms = months("2025-01", cfg["dates"]["kalshi_end"])
    params = btc_data.walk_forward(tr, ms)
    # out-of-sample skill on settlement days 2023-01 .. end (walk-forward by month)
    tr["month"] = pd.to_datetime(tr["settle_date"]).dt.to_period("M").astype(str)
    from scipy.stats import norm
    from scipy.stats import t as student_t
    oos = []
    for mth in months("2023-01", cfg["dates"]["kalshi_end"]):
        te = tr[tr["month"] == mth]
        if te.empty:
            continue
        th = params.get(mth)
        if th is None:
            th = btc_data.walk_forward(tr, [mth])[mth]
        sig, nu = btc_data.predictive(th, te)
        z = te["y"].to_numpy() / sig
        naive = np.sqrt(12 * te["h"].to_numpy() * te["rv24h"].to_numpy())  # random walk at trailing-24h vol
        oos.append(pd.DataFrame({"nll": -(student_t.logpdf(z, nu) - np.log(sig)),
                                 "nll_naive": -(norm.logpdf(te["y"].to_numpy() / naive) - np.log(naive)),
                                 "pit": student_t.cdf(z, nu), "h": te["h"].to_numpy()}))
    o = pd.concat(oos)
    skill = {"n_oos": int(len(o)), "nll_model": float(o["nll"].mean()), "nll_naive_gauss_rv24h": float(o["nll_naive"].mean()),
             "pit_cover_80": float(o["pit"].between(0.1, 0.9).mean()),
             "pit_cover_95": float(o["pit"].between(0.025, 0.975).mean()),
             "pit_cover_80_h<=3": float(o.loc[o["h"] <= 3, "pit"].between(0.1, 0.9).mean()),
             "last_params": dict(zip(["const"] + btc_data.FEATS + ["theta_nu"], np.round(params[ms[-1]], 4).tolist())),
             "last_nu": float(2 + np.exp(params[ms[-1]][-1]))}
    json.dump(skill, open(OUT / "btc_model_skill.json", "w"), indent=2)
    log(f"btc model: {skill}")
    snap = btc_data.read("snapshots")
    w = snap[snap["in_window"]][["ticker", "t", "sched_close_ts", "floor", "month"]].copy()
    f = btc_data.features_at(g, w["t"].to_numpy(np.int64), w["sched_close_ts"].to_numpy(np.int64))
    p = np.full(len(w), np.nan)
    for mth, pos in w.reset_index(drop=True).groupby("month").indices.items():
        if mth in params:
            p[pos] = btc_data.prob_above(params[mth], f.iloc[pos], w["floor"].to_numpy()[pos])
    w["p_mod"] = np.clip(p, 1e-4, 1 - 1e-4)
    snap = snap.merge(w[["ticker", "t", "p_mod"]], on=["ticker", "t"], how="left")
    btc_data.save(snap, "snapshots_model")
    log(f"btc p_mod coverage in window: {w['p_mod'].notna().mean():.4f}")


def stage_pricing(cfg):
    d = cfg["dates"]
    snap = btc_data.read("snapshots_model")
    snap, models = pricing.price_all(snap, months("2025-03", d["kalshi_end"]), "2025-01-01",
                                     months(d["valid_start"], d["kalshi_end"]), "2025-01-01")
    btc_data.save(snap, "snapshots_priced")
    vm = [m for m in months(d["valid_start"], d["valid_end"]) if m in models]
    last_valid = vm[-1] if vm else None
    coefs = dict(zip(["intercept"] + pricing.FUSION_FEATURES, np.round(models[last_valid]["g"], 4).tolist())) \
        if last_valid else {}
    json.dump({"fusion_model_month": last_valid, "coef": coefs}, open(OUT / "btc_fusion_coefficients.json", "w"), indent=2)
    log(f"btc pricing: {coefs}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="build", choices=STAGES)
    a = ap.parse_args()
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    for st in STAGES[STAGES.index(a.start):]:
        log(f"=== btc {st}")
        globals()[f"stage_{st}"](cfg)
