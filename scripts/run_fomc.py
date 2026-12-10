"""Fourth inner bucket: FOMC rate decisions (KXFEDDECISION, Economics macro bucket), the long-horizon bucket.
Produces data/clean/fomc/snapshots_priced.parquet with the same schema as the other buckets.

    python scripts/run_fomc.py [--from build|model|pricing]

Decision window: the last 90 days before the market close, ending 1 h before it (close = about 5 minutes
before the 2 pm ET statement, fixed in advance). Each meeting is one partition event with five markets:
cut > 25 bp, cut 25 bp, hold, hike 25 bp, hike > 25 bp.

Look-ahead note: these markets live for months, so walk-forward fits are indexed by the month of the
decision time t (snap["month"] = month of t), not by the meeting month. Training rows are events settled
before that month starts (minus a 2-day embargo).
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

from pm import build, features, fomc_data, pricing  # noqa: E402
from pm.config import RAW, REPORTS, load_config  # noqa: E402

STAGES = ["build", "model", "pricing"]
OUT = REPORTS / "multi"
BATCH = 4                   # events per build batch (1-minute bars over 90 days are large)
DECISION_STOP_H = 1.0       # last decision 1 h before the market close


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def months(a, b):
    return [str(p) for p in pd.period_range(a, b, freq="M")]


def _et_date(ts):
    return pd.to_datetime(ts, unit="s", utc=True).dt.tz_convert("America/New_York").dt.date


def stage_build(cfg):
    paths = sorted(p for p in glob.glob(str(RAW / "kalshi" / "KXFEDDECISION" / "*.json.gz")))
    mk, snaps = [], []
    for i in range(0, len(paths), BATCH):
        k = build.build_kalshi_series([("FOMC", "KXFEDDECISION")], files={"KXFEDDECISION": paths[i:i + BATCH]})
        m = k["markets"]
        m["cat_code"] = m["ticker"].str.rsplit("-", n=1).str[-1]
        m = m[m["cat_code"].isin(fomc_data.CATS)].copy()
        m["cat"] = m["cat_code"].map({c: j for j, c in enumerate(fomc_data.CATS)})
        m["target_date"] = _et_date(m.groupby("event")["close_ts"].transform("max"))  # meeting (statement) date
        m["sched_close_ts"] = m["close_ts"]   # about 5 min before the 2 pm ET statement, fixed in advance
        m["open_ts_listed"] = m["open_ts"]
        wstart = m.groupby("event")["close_ts"].transform("max") - (fomc_data.WINDOW_DAYS + 1) * 86400
        m["open_ts"] = np.maximum(m["open_ts"], wstart)   # data (and the snapshot grid) start at the window
        bars = k["bars"][k["bars"]["ticker"].isin(m["ticker"])]
        trades = k["trades"][k["trades"]["ticker"].isin(m["ticker"])]
        wend = (m.groupby("event")["sched_close_ts"].first() - DECISION_STOP_H * 3600).to_dict()
        sn = features.build_snapshots(m, bars, trades, cfg, window_end=wend)
        sn = _add_quoteless_rows(sn, m, wend)
        sn["in_window"] &= sn["t"] >= sn["sched_close_ts"] - fomc_data.WINDOW_DAYS * 86400
        snaps.append(sn)
        mk.append(m)
        log(f"fomc build batch {i // BATCH + 1}/{(len(paths) + BATCH - 1) // BATCH}: {m['event'].nunique()} events, "
            f"{len(bars):,} bars, {len(trades):,} trades, {len(sn):,} snapshot rows")
    m = pd.concat(mk, ignore_index=True)
    m["event_is_ladder"] = False
    m["event_is_partition"] = m.groupby("event")["cat"].transform("nunique").eq(len(fomc_data.CATS))
    snap = pd.concat(snaps, ignore_index=True)
    snap = snap.merge(m[["ticker", "event_is_partition", "event_is_ladder", "cat"]], on="ticker")
    snap["month"] = pd.to_datetime(snap["t"], unit="s", utc=True).dt.strftime("%Y-%m")   # decision month (see header)
    fomc_data.save(m, "markets")
    fomc_data.save(snap, "snapshots")
    _integrity(m, snap)


def _add_quoteless_rows(sn, m, wend):
    """Every market of a meeting must be present at every decision time (partition events). Markets with no
    bars in the window get rows with no quote; their posterior is the model probability and they are never
    trade candidates."""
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
    return pd.concat([sn, add.reindex(columns=sn.columns)], ignore_index=True)


def _integrity(m, snap):
    meet = fomc_data.scheduled_meetings()
    dec = fomc_data.decisions(meet, fomc_data.load_fred())
    ev = m.groupby("event").agg(td=("target_date", "first"), close_ts=("close_ts", "max"), n=("ticker", "size"),
                                yes=("result", "sum"), listed=("open_ts_listed", "min"))
    ev["close_et"] = pd.to_datetime(ev["close_ts"], unit="s", utc=True).dt.tz_convert("America/New_York")
    ev["listed_days_before"] = (ev["close_ts"] - ev["listed"]) / 86400
    ev["in_fed_calendar"] = pd.to_datetime(ev["td"]).isin(set(meet["meeting"]))
    win = m[m["result"] == 1].set_index("event")["cat"]
    ev = ev.join(win.rename("kalshi_cat")).merge(dec.assign(td=dec["meeting"].dt.date)[["td", "y", "chg"]], on="td",
                                                  how="left")
    rep = {"n_events": int(len(ev)), "n_markets": int(len(m)), "markets_per_event": ev["n"].value_counts().to_dict(),
           "events_partition_complete": float(m.groupby("event")["event_is_partition"].first().mean()),
           "exactly_one_yes": float((ev["yes"] == 1).mean()),
           "close_before_2pm_ET_on_meeting_day": float(((ev["close_et"].dt.hour * 60 + ev["close_et"].dt.minute) <= 14 * 60).mean()),
           "meeting_in_fed_calendar": float(ev["in_fed_calendar"].mean()),
           "kalshi_result_vs_fred_decision_agreement": float((ev["kalshi_cat"] == ev["y"]).mean()),
           "disagreements": ev.loc[ev["kalshi_cat"] != ev["y"], ["td", "kalshi_cat", "y", "chg"]].astype(str).to_dict("records"),
           "listed_days_before_close": ev["listed_days_before"].describe().round(1).to_dict(),
           "meetings": [str(x) for x in sorted(ev["td"])],
           "result_counts": m[m["result"] == 1]["cat_code"].value_counts().to_dict(),
           "api_source_counts": m["api_source"].value_counts().to_dict(),
           "snapshot_rows": int(len(snap)), "in_window_rows": int(snap["in_window"].sum()),
           "in_window_quote_coverage": float(snap.loc[snap["in_window"], "bid"].notna().mean())}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(rep, open(OUT / "fomc_integrity.json", "w"), indent=2, default=str)
    log(f"fomc integrity: {rep}")


def stage_model(cfg):
    meet = fomc_data.scheduled_meetings()
    fred = fomc_data.load_fred()
    dec, av = fomc_data.decisions(meet, fred), fomc_data.availability(fred)
    tr = fomc_data.training_frame(av, meet, dec)
    snap = fomc_data.read("snapshots")
    ms = sorted(snap["month"].unique())
    params = fomc_data.walk_forward(tr, ms)
    # out-of-sample skill on all scheduled meetings 2008 .. end (refit for each meeting month)
    oos = []
    for mth in months("2008-01", cfg["dates"]["kalshi_end"]):
        te = tr[tr["meeting"].dt.strftime("%Y-%m") == mth]
        if te.empty:
            continue
        th = params.get(mth)
        if th is None:
            th = fomc_data.walk_forward(tr, [mth])[mth]
        trn = tr[tr["meeting"] < pd.Period(mth).start_time - pd.Timedelta(days=2)]
        base = np.bincount(trn["y"], weights=trn["w"], minlength=5) / trn["w"].sum()
        p = fomc_data.probs(th, te[fomc_data.FEATS].to_numpy(float))
        y = te["y"].to_numpy()
        oos.append(pd.DataFrame({"ll": -np.log(p[np.arange(len(y)), y]), "ll_base": -np.log(np.clip(base[y], 1e-9, 1)),
                                 "hit": p.argmax(1) == y, "w": te["w"].to_numpy(), "year": int(mth[:4])}))
    o = pd.concat(oos)
    wm = lambda x, c: float(np.average(x[c], weights=x["w"]))  # noqa: E731
    skill = {"n_meetings_oos": int(o["w"].sum().round()), "logloss_model": wm(o, "ll"), "logloss_base_rate": wm(o, "ll_base"),
             "top_category_hit": wm(o, "hit"),
             "logloss_model_ex2022": wm(o[o["year"] != 2022], "ll"), "logloss_base_ex2022": wm(o[o["year"] != 2022], "ll_base"),
             "training_meetings": int(tr["meeting"].nunique()),
             "last_params": dict(zip(fomc_data.FEATS, np.round(params[ms[-1]][:len(fomc_data.FEATS)], 4).tolist()))}
    json.dump(skill, open(OUT / "fomc_model_skill.json", "w"), indent=2)
    log(f"fomc model: {skill}")
    w = snap[snap["in_window"]][["ticker", "t", "sched_close_ts", "cat", "month"]].reset_index(drop=True)
    f = fomc_data.features_at(av, meet, dec, w["t"].to_numpy(np.int64), w["sched_close_ts"].to_numpy(np.int64))
    p = np.full(len(w), np.nan)
    X = f[fomc_data.FEATS].to_numpy(float)
    ok = np.isfinite(X).all(axis=1)
    for mth, pos in w.groupby("month").indices.items():
        pos = pos[ok[pos]]
        if mth in params and len(pos):
            pr = fomc_data.probs(params[mth], X[pos])
            p[pos] = pr[np.arange(len(pos)), w["cat"].to_numpy(int)[pos]]
    w["p_mod"] = np.clip(p, 1e-4, 1 - 1e-4)
    snap = snap.merge(w[["ticker", "t", "p_mod"]], on=["ticker", "t"], how="left")
    fomc_data.save(snap, "snapshots_model")
    log(f"fomc p_mod coverage in window: {w['p_mod'].notna().mean():.4f}")


def stage_pricing(cfg):
    d = cfg["dates"]
    snap = fomc_data.read("snapshots_model")
    first = snap["month"].min()
    cal_m = [m for m in months("2024-01", d["kalshi_end"]) if m >= first]
    snap, models = pricing.price_all(snap, cal_m, "2023-01-01", months("2024-07", d["kalshi_end"]), "2024-01-01")
    fomc_data.save(snap, "snapshots_priced")
    vm = [m for m in months(d["valid_start"], d["valid_end"]) if m in models]
    last_valid = vm[-1] if vm else None
    coefs = dict(zip(["intercept"] + pricing.FUSION_FEATURES, np.round(models[last_valid]["g"], 4).tolist())) \
        if last_valid else {}
    json.dump({"fusion_model_month": last_valid, "coef": coefs}, open(OUT / "fomc_fusion_coefficients.json", "w"), indent=2)
    log(f"fomc pricing: {coefs}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="build", choices=STAGES)
    a = ap.parse_args()
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    for st in STAGES[STAGES.index(a.start):]:
        log(f"=== fomc {st}")
        globals()[f"stage_{st}"](cfg)
