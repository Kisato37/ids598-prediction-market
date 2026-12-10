"""Four inner buckets in four macro buckets: weather (city daily highs), NBA game winners (Sports),
BTC daily 17:00 ET above/below ladder (Financials) and FOMC rate decisions (Economics, the long-horizon bucket).
Requires data/clean/snapshots_priced.parquet (run_slice.py), data/clean/nba/snapshots_priced.parquet
(run_nba.py), data/clean/btc/snapshots_priced.parquet (run_btc.py) and data/clean/fomc/snapshots_priced.parquet
(run_fomc.py).

    python scripts/run_multi.py [--from combine|calibrate|test|report]
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(_v, "1")  # one BLAS thread per worker process (avoid oversubscription)

import argparse  # noqa: E402
import json  # noqa: E402
import sys  # noqa: E402
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import backtest, btc_data, build, emos, evaluate, fomc_data, nba_data, pricing, risk  # noqa: E402
from pm.config import CLEAN, REPORTS, load_config  # noqa: E402
from pm.csk import CSKOptions  # noqa: E402

STAGES = ["combine", "calibrate", "test", "report"]
BUCKETS = ("weather", "nba", "btc", "fomc")
OUT = REPORTS / "multi"
KEEP = ["t", "ticker", "event", "bucket", "macro", "city", "in_window", "target_date", "month", "close_ts", "sched_close_ts",
        "settle_ts",
        "result", "settlement_value", "event_is_partition", "event_is_ladder", "cluster_key", "bid", "ask", "mid", "z_spread", "v60", "v_avg_h",
        "exec_yes_px", "exec_no_px", "exec_vnext", "p_mod", "p_mkt_cal", "q_const", "q_fused_raw", "w_model",
        "q_fused", "p_mod_c", "p_mkt_cal_c", "q_const_c", "q_fallback"]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def stage_combine(cfg):
    w = pd.read_parquet(CLEAN / "snapshots_priced.parquet").assign(bucket="weather", macro="Weather")
    if "sched_close_ts" not in w:
        w["sched_close_ts"] = w["close_ts"]  # weather markets close on a fixed schedule
    n = nba_data.read("snapshots_priced").assign(bucket="nba", macro="Sports")
    c = btc_data.read("snapshots_priced").assign(bucket="btc", macro="Financials")
    for x in (w, n):
        x["event_is_ladder"] = False
        x["cluster_key"] = x["target_date"].astype(str)          # one common factor per date
    iso = pd.to_datetime(c["target_date"]).dt.isocalendar()
    c["cluster_key"] = iso["year"].astype(str) + "-W" + iso["week"].astype(str).str.zfill(2)  # one per ISO week
    f = fomc_data.read("snapshots_priced").assign(bucket="fomc", macro="Economics")
    f["event_is_ladder"] = False
    f["cluster_key"] = f["event"]          # one meeting per cluster: rho is not identifiable
    snap = pd.concat([w[KEEP], n[KEEP], c[KEEP], f[KEEP]], ignore_index=True)
    wm, nm, cm = build.read("markets"), nba_data.read("markets"), btc_data.read("markets")
    fm = fomc_data.read("markets")
    nba_c = nm[["ticker", "event"]].assign(cat=nm["is_home"].astype(int))  # away=0, home=1
    nba_c = nba_c.assign(cat_hi=nba_c["cat"], n_cat=2)
    fomc_c = fm[["ticker", "event", "cat"]].assign(cat_hi=fm["cat"], n_cat=len(fomc_data.CATS))  # cut>25 .. hike>25
    cats = pd.concat([risk.category_order(wm), nba_c, risk.ladder_order(cm), fomc_c], ignore_index=True)
    cats = cats[["ticker", "cat", "cat_hi", "n_cat"]]
    wm["sched_close_ts"] = wm["close_ts"]
    cols = ["ticker", "result", "settlement_value", "close_ts", "sched_close_ts", "settle_ts", "target_date"]
    mk = pd.concat([wm[cols].assign(bucket="weather"), nm[cols].assign(bucket="nba"), cm[cols].assign(bucket="btc"),
                    fm[cols].assign(bucket="fomc")])
    (CLEAN / "multi").mkdir(parents=True, exist_ok=True)
    snap.to_parquet(CLEAN / "multi" / "snapshots.parquet", index=False)
    cats.to_parquet(CLEAN / "multi" / "cats.parquet", index=False)
    mk.to_parquet(CLEAN / "multi" / "markets.parquet", index=False)
    log(f"combine: {snap.groupby('bucket').size().to_dict()} rows")


def load(start: str | None = None, end: str | None = None):
    """Optionally read only snapshot rows with start <= t <= end + 8 days (each backtest worker needs
    only its own period; keeps 8 parallel workers within memory)."""
    filt = None
    if start is not None:
        t0 = int(pd.Timestamp(start, tz="UTC").timestamp())
        t1 = int((pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=8)).timestamp())
        filt = [("t", ">=", t0), ("t", "<=", t1)]
    return (pd.read_parquet(CLEAN / "multi" / "snapshots.parquet", filters=filt),
            pd.read_parquet(CLEAN / "multi" / "cats.parquet"), pd.read_parquet(CLEAN / "multi" / "markets.parquet"))


def canonical_time(bucket, ev_rows, cfg):
    """Snapshot used for PIT/rho: weather 06:00 LST on the target day; NBA 2 h before tip-off;
    BTC 6 h before the 17:00 ET settlement; FOMC 24 h before the market close."""
    if bucket == "fomc":
        return ev_rows["sched_close_ts"].iloc[0] - 24 * 3600
    if bucket == "btc":
        return ev_rows["sched_close_ts"].iloc[0] - 6 * 3600
    if bucket == "weather":
        c, td = ev_rows["city"].iloc[0], ev_rows["target_date"].iloc[0]
        return emos.noon_lst_ts(td, cfg["cities"][c]["lst_offset_h"]) - 6 * 3600
    return ev_rows.loc[ev_rows["in_window"], "t"].max() - 2 * 3600


def stage_calibrate(cfg):
    d = cfg["dates"]
    snap, cats, mk = load()
    lags = {b: float(((x["settle_ts"] - x["sched_close_ts"]) / 3600).median())  # payout delay after scheduled close
            for b, x in mk[pd.to_datetime(mk["target_date"]) < d["valid_start"]].groupby("bucket")}
    v = snap[snap["in_window"] & (snap["month"] >= d["valid_start"][:7]) & (snap["month"] <= d["valid_end"][:7])]
    v = v.merge(cats, on="ticker")
    rng = np.random.default_rng(1)
    rhos = {}
    for b, vb in v.groupby("bucket"):
        rows = []
        for ev, g in vb[(vb["event_is_partition"] | vb["event_is_ladder"]) & vb["q_fused"].notna()].groupby("event"):
            t_c = canonical_time(b, g, cfg)
            gg = g[g["t"] <= t_c]
            if gg.empty:
                continue
            gg = gg[gg["t"] == gg["t"].max()]
            pr = risk.event_distribution(gg["cat"], gg["cat_hi"], gg["q_fused"], int(gg["n_cat"].iloc[0]))
            realized = risk.realized_category(gg["cat"], gg["cat_hi"], gg["result"])
            if pr is None or realized is None:
                continue
            rows.append({"cluster": str(gg["cluster_key"].iloc[0]), "u": risk.randomized_pit(pr, realized, rng)})
        rhos[b] = risk.estimate_rho(pd.DataFrame(rows))
    log(f"rho: {rhos}")
    rho = {b: r["rho"] for b, r in rhos.items()}
    spec = backtest.RunSpec("validation_lambda1", lam=1.0, rho=rho)
    res = backtest.run(snap, cats, cfg, spec, d["valid_start"], d["valid_end"], lags)
    errs, lam = {}, {}
    for b in sorted(snap["bucket"].unique()):
        tb = res["trades"][res["trades"].get("bucket", pd.Series(dtype=str)) == b] if len(res["trades"]) else res["trades"]
        e = evaluate.edge_realization(tb, mk, cfg["err"]["bootstrap_reps"])
        errs[b] = e
        lam[b] = float(np.clip(e.get("err", 0) - cfg["err"]["lcb_z"] * e.get("err_se", 0), 0, 1)) if e["n"] else 0.0
    pm = evaluate.portfolio_metrics(res["nav"], res["trades"], cfg["risk"]["bankroll"])
    tuned = {"rho": rhos, "rho_used": rho, "payout_lag_h": lags, "err_validation": errs, "lambda": lam,
             "validation_lambda1": pm}
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(tuned, open(OUT / "tuned.json", "w"), indent=2, default=float)
    res["trades"].to_csv(OUT / "trades_validation_lambda1.csv", index=False)
    log(f"calibrate: lambda={lam} err={ {b: (round(e.get('err', np.nan), 3), e.get('n')) for b, e in errs.items()} }")


def _run_spec(args):
    sp, start, end = args
    cfg = load_config()
    snap, cats, mk = load(start, end)
    tuned = json.load(open(OUT / "tuned.json"))
    t0 = time.time()
    res = backtest.run(snap, cats, cfg, sp, start, end, tuned["payout_lag_h"])
    pm = evaluate.portfolio_metrics(res["nav"], res["trades"], cfg["risk"]["bankroll"])
    tr = res["trades"]
    pm["pnl_by_bucket"] = tr.groupby("bucket")["cash_flow"].sum().to_dict() if len(tr) else {}
    pm["buys_by_bucket"] = tr[tr["type"] == "buy"].groupby("bucket").size().to_dict() if len(tr) else {}
    pm["err_by_bucket"] = {b: evaluate.edge_realization(tr[tr["bucket"] == b], mk, 300) for b in pm["buys_by_bucket"]}
    nav = res["nav"]
    ex = [c for c in nav.columns if c.startswith("expo_")]
    if ex:
        macro = {"expo_weather": "Weather", "expo_nba": "Sports", "expo_btc": "Financials", "expo_fomc": "Economics"}
        xm = nav[ex].rename(columns=macro).T.groupby(level=0).sum().T
        tot = xm.sum(axis=1)
        hhi = ((xm.div(tot.where(tot > 0), axis=0)) ** 2).sum(axis=1)
        pm["mean_true_hhi_when_invested"] = float(hhi[tot > 0].mean()) if (tot > 0).any() else np.nan
        pm["avg_expo_by_bucket"] = {c[5:]: float((nav[c] / nav["nav"]).mean()) for c in ex}
        pm["max_expo_by_bucket"] = {c[5:]: float((nav[c] / nav["nav"]).max()) for c in ex}
    pm["solve_fail_rate"] = float(1 - res["solves"]["ok"].mean()) if len(res["solves"]) else np.nan
    pm["runtime_s"] = round(time.time() - t0, 1)
    nav.to_csv(OUT / f"nav_test_{sp.name}.csv", index=False)
    tr.to_csv(OUT / f"trades_test_{sp.name}.csv", index=False)
    return sp.name, pm


def stage_test(cfg):
    from concurrent.futures import ProcessPoolExecutor
    d = cfg["dates"]
    tuned = json.load(open(OUT / "tuned.json"))
    lam, rho = tuned["lambda"], tuned["rho_used"]
    base = backtest.RunSpec("S*_full", lam=lam, rho=rho)
    specs = [base,
             backtest.RunSpec("S1_model_only_indep_halfKelly", prob_col="p_mod_c", mode="independent", lam=0.5),
             backtest.RunSpec("S2_mktcal_indep_halfKelly", prob_col="p_mkt_cal_c", mode="independent", lam=0.5),
             backtest.RunSpec("S3_constblend_indep_halfKelly", prob_col="q_const_c", mode="independent", lam=0.5)]
    bases = [base] if all(v > 0 for v in lam.values()) else []
    if not all(v > 0 for v in lam.values()):
        # some bucket switched off by the ERR gate -> ablations on a labelled diagnostic base (lambda=0.5)
        bases.append(replace(base, name="D1", lam=0.5))
    if any(v > 0 for v in lam.values()) and base not in bases:
        bases.append(base)
    for b in bases:
        pre = "" if b.name == "S*_full" else f"{b.name}+"
        if b.name != "S*_full":
            specs.append(b)
        specs += [replace(b, name=f"{pre}S5_no_risk_constraints", opts=CSKOptions(risk_constraints=False)),
                  replace(b, name=f"{pre}A4_rho0", rho=0.0),
                  replace(b, name=f"{pre}A5_no_HHI", opts=CSKOptions(hhi=False)),
                  replace(b, name=f"{pre}A6_no_bucket_caps", opts=CSKOptions(bucket_caps=False)),
                  replace(b, name=f"{pre}A7_no_annualization", opts=CSKOptions(annualize=False)),
                  *[replace(b, name=f"{pre}LOBO_{bk}_only", buckets=(bk,)) for bk in BUCKETS],
                  replace(b, name=f"{pre}R1_strict_fill", fill_rule="strict"),
                  replace(b, name=f"{pre}R2_participation_25pct", participation=0.25)]
    results = {}
    with ProcessPoolExecutor(max_workers=int(os.environ.get("PM_WORKERS", "8"))) as ex:
        for name, pm in ex.map(_run_spec, [(sp, d["test_start"], d["test_end"]) for sp in specs]):
            results[name] = pm
            log(f"test {name}: growth={pm.get('ann_log_growth'):.4f} mdd={pm.get('max_drawdown'):.4f} "
                f"buys={pm.get('buys_by_bucket')} pnl={ {k: round(v) for k, v in pm.get('pnl_by_bucket', {}).items()} }")
    json.dump(results, open(OUT / "test_results.json", "w"), indent=2, default=float)


def stage_report(cfg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = cfg["dates"]
    snap, _, _ = load()
    ok = snap["in_window"] & pricing.valid_quotes(snap)
    cols = {"P0_market_mid": "mid", "P1_market_calibrated": "p_mkt_cal", "P2_model": "p_mod",
            "P3_constant_blend": "q_const", "P4_EB_fusion": "q_fused_raw"}
    lines = ["# Four-bucket run — Weather (city highs) + Sports (NBA) + Financials (BTC 17:00 ET ladder) + "
             "Economics (FOMC decisions, long horizon)", "",
             f"Generated {time.strftime('%Y-%m-%d %H:%M')}. Validation {d['valid_start']}→{d['valid_end']}, "
             f"test {d['test_start']}→{d['test_end']}. $100k, mark-to-bid NAV.", ""]
    for b in BUCKETS:
        for name, (a, z) in {"validation": (d["valid_start"], d["valid_end"]), "test": (d["test_start"], d["test_end"])}.items():
            s = snap[ok & (snap["bucket"] == b) & (pd.to_datetime(snap["target_date"]) >= a) &
                     (pd.to_datetime(snap["target_date"]) <= z)]
            # predictive rows: exclude rows where the fused value is the model fallback
            tab = evaluate.predictive_table(s, cols)
            tab.to_csv(OUT / f"predictive_{b}_{name}.csv", index=False)
            lines += [f"## Predictive accuracy — {b}, {name}", _md(tab), ""]
    for f in ("nba_integrity.json", "nba_model_skill.json", "nba_fusion_coefficients.json", "btc_integrity.json",
              "btc_model_skill.json", "btc_fusion_coefficients.json", "fomc_integrity.json", "fomc_model_skill.json",
              "fomc_fusion_coefficients.json", "tuned.json"):
        if (OUT / f).exists():
            lines += [f"## {f}", "```", json.dumps(json.load(open(OUT / f)), indent=1, default=float)[:6000], "```", ""]
    res = json.load(open(OUT / "test_results.json"))
    rows = []
    for k, v in res.items():
        row = {"run": k, "ann_log_growth": v.get("ann_log_growth"), "max_drawdown": v.get("max_drawdown"),
               "sharpe": v.get("sharpe_daily_ann"), "fees": v.get("fees")}
        for bk in BUCKETS:
            row[f"pnl_{bk}"] = v.get("pnl_by_bucket", {}).get(bk, 0.0)
        for bk in BUCKETS:
            row[f"avg_expo_{bk}"] = v.get("avg_expo_by_bucket", {}).get(bk, 0.0)
            row[f"max_expo_{bk}"] = v.get("max_expo_by_bucket", {}).get(bk, 0.0)
        row["true_HHI"] = v.get("mean_true_hhi_when_invested")
        rows.append(row)
    lines += ["## Test backtests", _md(pd.DataFrame(rows)), "", "![summary](multi_summary.png)"]
    (OUT / "SUMMARY.md").write_text("\n".join(lines))
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6))
    for k in res:
        p = OUT / f"nav_test_{k}.csv"
        if p.exists() and ("+" not in k or "LOBO_" in k):
            n = pd.read_csv(p)
            ax[0].plot(pd.to_datetime(n["t"], unit="s"), n["nav"] / cfg["risk"]["bankroll"], label=k, lw=1)
    ax[0].set(title="Test NAV (start = 1)", ylabel="NAV / bankroll")
    ax[0].legend(fontsize=6)
    for k in [k for k in res if k.endswith("S5_no_risk_constraints") or k in ("S*_full", "D1")]:
        n = pd.read_csv(OUT / f"nav_test_{k}.csv")
        for c in [c for c in n.columns if c.startswith("expo_")]:
            ax[1].plot(pd.to_datetime(n["t"], unit="s"), n[c] / n["nav"], lw=0.8, label=f"{k}:{c[5:]}")
    ax[1].set(title="Exposure / NAV by bucket", ylabel="fraction of NAV")
    ax[1].legend(fontsize=6)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(OUT / "multi_summary.png", dpi=130)
    log("report written")


def _md(df):
    out = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(f"{v:.4f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="combine", choices=STAGES)
    a = ap.parse_args()
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    for st in STAGES[STAGES.index(a.start):]:
        log(f"=== multi {st}")
        globals()[f"stage_{st}"](cfg)
