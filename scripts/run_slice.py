"""End-to-end vertical slice: US city daily highs (one inner bucket).

    python scripts/run_slice.py            # all stages (cached stages are reused)
    python scripts/run_slice.py --from snapshots

Stages: build -> snapshots -> emos -> pricing -> calibrate (rho, ERR->lambda on validation)
        -> test (S*, baselines, ablations) -> report
"""
import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import backtest, build, emos, evaluate, features, pricing, risk  # noqa: E402
from pm.config import CLEAN, REPORTS, load_config  # noqa: E402
from pm.csk import CSKOptions  # noqa: E402

STAGES = ["build", "snapshots", "emos", "pricing", "calibrate", "test", "report"]
OUT = REPORTS / "slice_weather"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def months(a, b):
    return [str(p) for p in pd.period_range(a, b, freq="M")]


def stage_build(cfg):
    k = build.build_kalshi(cfg)
    w = build.build_weather(cfg)
    flags = pricing.event_partition_flags(k["markets"])
    k["markets"]["event_is_partition"] = k["markets"]["event"].map(flags).fillna(False)
    build.write({**k, **w})
    rep = build.integrity_report(k["markets"], k["trades"], w["cli"])
    vol = k["markets"].groupby("ticker")["volume"].first()
    tv = k["trades"].groupby("ticker")["count"].sum()
    rep["share_markets_with_trades_in_window"] = float((tv.reindex(vol.index).fillna(0) > 0).mean())
    # regression guard: quote coverage by API source (live vs archive candle schemas differ)
    has_q = k["bars"].groupby("ticker")["ask_c"].apply(lambda x: x.notna().any())
    src = k["markets"].set_index("ticker")["api_source"]
    rep["share_markets_with_quotes_by_source"] = has_q.reindex(src.index).fillna(False).groupby(src).mean().to_dict()
    rep["event_partition_share"] = float(flags.mean())
    OUT.mkdir(parents=True, exist_ok=True)
    json.dump(rep, open(OUT / "data_integrity.json", "w"), indent=2, default=str)
    log(f"build: {rep}")


def stage_snapshots(cfg):
    m, b, t = build.read("markets"), build.read("bars"), build.read("trades")
    snap = features.build_snapshots(m, b, t, cfg)
    snap = snap.merge(m[["ticker", "event_is_partition"]], on="ticker")
    snap.to_parquet(CLEAN / "snapshots.parquet", index=False)
    log(f"snapshots: {len(snap):,} rows, in-window {snap['in_window'].sum():,}")


def stage_emos(cfg):
    d = cfg["dates"]
    cli, nbs, gfs, obs = build.read("cli"), build.read("nbs"), build.read("gfs"), build.read("obs")
    tr = emos.training_frame(cli, nbs, gfs, cfg)
    ms = months(d["kalshi_start"], d["kalshi_end"])
    params = emos.walk_forward_params(tr, ms, d["emos_train_start"])
    snap = pd.read_parquet(CLEAN / "snapshots.parquet")
    win = snap[snap["in_window"]]
    pred = emos.predict_snapshots(win, nbs, gfs, obs, params, cfg)
    snap = snap.merge(pred[["ticker", "t", "mu", "sigma", "L", "p_mod"]], on=["ticker", "t"], how="left")
    snap.to_parquet(CLEAN / "snapshots_model.parquet", index=False)
    # EMOS skill on its own training-frame (out-of-sample by month) for the report
    tr["month"] = pd.to_datetime(tr["target_date"]).dt.to_period("M").astype(str)
    rows = []
    for m in ms:
        te = tr[tr["month"] == m]
        if te.empty:
            continue
        mu, s = emos.mu_sigma(params[m], te)
        rows.append(pd.DataFrame({"err_mu": te["high"] - mu, "err_nbs": te["high"] - te["nbs"], "sigma": s,
                                  "lead_h": te["lead_h"]}))
    sk = pd.concat(rows)
    skill = {"mae_emos": float(sk.err_mu.abs().mean()), "mae_nbs_raw": float(sk.err_nbs.abs().mean()),
             "mean_sigma": float(sk.sigma.mean()),
             "pit_coverage_1sigma": float((sk.err_mu.abs() <= sk.sigma).mean()),
             "n": int(len(sk)), "last_params": params[ms[-1]].round(4).tolist()}
    json.dump(skill, open(OUT / "emos_skill.json", "w"), indent=2)
    log(f"emos: {skill}")


def stage_pricing(cfg):
    d = cfg["dates"]
    snap = pd.read_parquet(CLEAN / "snapshots_model.parquet")
    ms_cal = months("2025-03", d["kalshi_end"])
    snap["x_mkt"] = pricing.walk_forward_calibration(snap[snap["in_window"]], ms_cal, d["kalshi_start"]).reindex(snap.index)
    snap["p_mkt_cal"] = pricing.sigmoid(snap["x_mkt"])
    snap = pricing.add_ofi_perp(snap)
    ms_fu = months(d["valid_start"], d["kalshi_end"])
    q, w, models = pricing.walk_forward_fusion(snap[snap["in_window"]], ms_fu, "2025-03-01")
    snap["q_fused_raw"], snap["w_model"] = q.reindex(snap.index), w.reindex(snap.index)
    qc, _, _ = pricing.walk_forward_fusion(snap[snap["in_window"]], ms_fu, "2025-03-01", constant=True)
    snap["q_const"] = qc.reindex(snap.index)
    # Where the market quote is unusable (one-sided / too wide) the EB weight on the model -> 1:
    # fall back to the model probability so every event keeps a complete distribution.
    inw = snap["in_window"]
    snap["q_fallback"] = inw & snap["q_fused_raw"].isna() & snap["p_mod"].notna()
    for c in ("q_fused_raw", "q_const"):
        snap.loc[inw, c] = snap.loc[inw, c].fillna(snap.loc[inw, "p_mod"])
    snap.loc[inw, "p_mkt_cal"] = snap.loc[inw, "p_mkt_cal"].fillna(snap.loc[inw, "mid"].clip(0.01, 0.99))
    for src, dst in (("q_fused_raw", "q_fused"), ("p_mod", "p_mod_c"), ("p_mkt_cal", "p_mkt_cal_c"), ("q_const", "q_const_c")):
        snap[dst] = pricing.coherent(snap, src)
    snap.to_parquet(CLEAN / "snapshots_priced.parquet", index=False)
    # fusion coefficients (last validation month model = fitted on data before test) for H1b signs
    last_valid = months(d["valid_start"], d["valid_end"])[-1]
    g = models[last_valid]["g"]
    coefs = dict(zip(["intercept"] + pricing.FUSION_FEATURES, np.round(g, 4).tolist()))
    json.dump({"fusion_model_month": last_valid, "coef_log_sigma2_mkt_minus_model": coefs},
              open(OUT / "fusion_coefficients.json", "w"), indent=2)
    log(f"pricing: fusion coefs {coefs}")


def payout_lag_hours(m: pd.DataFrame, before: str) -> float:
    x = m[pd.to_datetime(m["target_date"]) < pd.Timestamp(before)]
    return float(((x["settle_ts"] - x["close_ts"]) / 3600).median())


def stage_calibrate(cfg):
    d = cfg["dates"]
    snap = pd.read_parquet(CLEAN / "snapshots_priced.parquet")
    m = build.read("markets")
    cats = risk.category_order(m)
    lag = payout_lag_hours(m, d["valid_start"])
    # rho: PIT of fused posterior at the last in-window snapshot at/before 06:00 LST on the target day
    v = snap[snap["in_window"] & (snap["month"] >= d["valid_start"][:7]) & (snap["month"] <= d["valid_end"][:7])]
    v = v.merge(cats[["ticker", "cat"]], on="ticker")
    rng = np.random.default_rng(1)
    n_cat = cats.groupby("event").size()
    rows = []
    for ev, g in v[v["event_is_partition"] & v["q_fused"].notna()].groupby("event"):
        c = g["city"].iloc[0]
        td = g["target_date"].iloc[0]
        t6 = emos.noon_lst_ts(td, cfg["cities"][c]["lst_offset_h"]) - 6 * 3600
        gg = g[g["t"] <= t6]
        if gg.empty:
            continue
        gg = gg[gg["t"] == gg["t"].max()]
        if len(gg) != n_cat[ev] or gg["result"].isna().any():
            continue
        pr = np.zeros(n_cat[ev]); pr[gg["cat"].to_numpy()] = gg["q_fused"].to_numpy()
        realized = int(gg.loc[gg["result"] == 1, "cat"].iloc[0]) if (gg["result"] == 1).sum() == 1 else None
        if realized is None:
            continue
        rows.append({"cluster": str(td), "u": risk.randomized_pit(pr, realized, rng), "city": c})
    pit = pd.DataFrame(rows)
    rho = risk.estimate_rho(pit)
    log(f"rho: {rho}")
    # ERR on validation: full system with lambda = 1
    spec = backtest.RunSpec("validation_lambda1", lam=1.0, rho=rho["rho"])
    res = backtest.run(snap, cats, cfg, spec, d["valid_start"], d["valid_end"], lag, log)
    err = evaluate.edge_realization(res["trades"], m, cfg["err"]["bootstrap_reps"])
    lam = float(np.clip(err.get("err", 0) - cfg["err"]["lcb_z"] * err.get("err_se", 0), 0, 1)) if err["n"] else 0.0
    pm = evaluate.portfolio_metrics(res["nav"], res["trades"], cfg["risk"]["bankroll"])
    tuned = {"rho": rho, "payout_lag_h": lag, "err_validation": err, "lambda": lam, "validation_lambda1": pm}
    json.dump(tuned, open(OUT / "tuned.json", "w"), indent=2, default=float)
    res["nav"].to_csv(OUT / "nav_validation_lambda1.csv", index=False)
    res["trades"].to_csv(OUT / "trades_validation_lambda1.csv", index=False)
    log(f"calibrate: lambda={lam:.3f} err={err} portfolio={pm}")


def _run_spec(args):
    """Worker: one backtest run (separate process)."""
    sp, start, end = args
    cfg = load_config()
    snap = pd.read_parquet(CLEAN / "snapshots_priced.parquet")
    m = build.read("markets")
    cats = risk.category_order(m)
    lag = json.load(open(OUT / "tuned.json"))["payout_lag_h"]
    t0 = time.time()
    res = backtest.run(snap, cats, cfg, sp, start, end, lag)
    pm = evaluate.portfolio_metrics(res["nav"], res["trades"], cfg["risk"]["bankroll"])
    pm["err_test"] = evaluate.edge_realization(res["trades"], m, 300)
    pm["solve_fail_rate"] = float(1 - res["solves"]["ok"].mean()) if len(res["solves"]) else np.nan
    pm["runtime_s"] = round(time.time() - t0, 1)
    res["nav"].to_csv(OUT / f"nav_test_{sp.name}.csv", index=False)
    res["trades"].to_csv(OUT / f"trades_test_{sp.name}.csv", index=False)
    return sp.name, pm


def stage_test(cfg, quick=False):
    from concurrent.futures import ProcessPoolExecutor
    d = cfg["dates"]
    tuned = json.load(open(OUT / "tuned.json"))
    lam, rho = tuned["lambda"], tuned["rho"]["rho"]
    base = backtest.RunSpec("S*_full", lam=lam, rho=rho)
    specs = [base,
             backtest.RunSpec("S1_model_only_indep_halfKelly", prob_col="p_mod_c", mode="independent", lam=0.5),
             backtest.RunSpec("S2_mktcal_indep_halfKelly", prob_col="p_mkt_cal_c", mode="independent", lam=0.5),
             backtest.RunSpec("S3_constblend_indep_halfKelly", prob_col="q_const_c", mode="independent", lam=0.5),
             replace(base, name="S5_no_risk_constraints", opts=CSKOptions(risk_constraints=False)),
             replace(base, name="A4_rho0", rho=0.0),
             replace(base, name="A7_no_annualization", opts=CSKOptions(annualize=False)),
             replace(base, name="A8_uniform_lambda0.5", lam=0.5),
             replace(base, name="R1_strict_fill", fill_rule="strict"),
             replace(base, name="R2_participation_25pct", participation=0.25)]
    if lam == 0:
        # lambda=0 switches the bucket off, so ablations on the frozen system are trivially zero;
        # re-run them on a diagnostic base with lambda forced to 0.5 (clearly labelled, not a result
        # of the frozen protocol) to exercise each component.
        diag = replace(base, name="D1_lambda_forced_0.5_diagnostic", lam=0.5)
        specs += [diag,
                  replace(diag, name="D1+S5_no_risk_constraints", opts=CSKOptions(risk_constraints=False)),
                  replace(diag, name="D1+A4_rho0", rho=0.0),
                  replace(diag, name="D1+A4b_rho_x2", rho=min(1.0, 2 * rho + 0.1)),
                  replace(diag, name="D1+A7_no_annualization", opts=CSKOptions(annualize=False)),
                  replace(diag, name="D1+R1_strict_fill", fill_rule="strict"),
                  replace(diag, name="D1+R2_participation_25pct", participation=0.25)]
    if quick:
        specs = specs[:1]
    results = {}
    with ProcessPoolExecutor(max_workers=min(8, len(specs))) as ex:
        for name, pm in ex.map(_run_spec, [(sp, d["test_start"], d["test_end"]) for sp in specs]):
            results[name] = pm
            log(f"test {name}: growth={pm.get('ann_log_growth')} mdd={pm.get('max_drawdown')} buys={pm.get('n_buys')}")
    json.dump(results, open(OUT / "test_results.json", "w"), indent=2, default=float)


def stage_report(cfg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    d = cfg["dates"]
    snap = pd.read_parquet(CLEAN / "snapshots_priced.parquet")
    ok = snap["in_window"] & pricing.valid_quotes(snap)
    cols = {"P0_market_mid": "mid", "P1_market_calibrated": "p_mkt_cal", "P2_model_EMOS": "p_mod",
            "P3_constant_blend": "q_const", "P4_EB_fusion": "q_fused_raw"}
    tabs = {}
    for name, (a, b) in {"validation": (d["valid_start"], d["valid_end"]), "test": (d["test_start"], d["test_end"])}.items():
        s = snap[ok & (pd.to_datetime(snap["target_date"]) >= a) & (pd.to_datetime(snap["target_date"]) <= b)]
        tabs[name] = evaluate.predictive_table(s, cols)
        tabs[name].to_csv(OUT / f"predictive_{name}.csv", index=False)
    test = snap[ok & (pd.to_datetime(snap["target_date"]) >= d["test_start"])]
    fig, ax = plt.subplots(1, 2, figsize=(11, 4.5))
    for name, c in (("market mid", "mid"), ("EMOS", "p_mod"), ("EB fusion", "q_fused_raw")):
        r = evaluate.reliability(test, c)
        ax[0].plot(r["pred"], r["obs"], marker="o", label=name)
    ax[0].plot([0, 1], [0, 1], "k--", lw=0.8)
    ax[0].set(xlabel="forecast", ylabel="observed frequency", title="Reliability (test snapshots)")
    ax[0].legend()
    res = json.load(open(OUT / "test_results.json"))
    for name in res:
        p = OUT / f"nav_test_{name}.csv"
        if p.exists():
            n = pd.read_csv(p)
            ax[1].plot(pd.to_datetime(n["t"], unit="s"), n["nav"] / cfg["risk"]["bankroll"], label=name, lw=1)
    ax[1].set(title="Test NAV (mark-to-bid, start = 1)", ylabel="NAV / bankroll")
    ax[1].legend(fontsize=7)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(OUT / "slice_summary.png", dpi=130)
    write_summary(cfg, tabs)
    log("report written")
    for k, v in tabs.items():
        log(f"\n{k}\n{v.to_string(index=False)}")


def _md_table(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(f"{v:.4f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


def write_summary(cfg, tabs):
    J = lambda n: json.load(open(OUT / n)) if (OUT / n).exists() else {}  # noqa: E731
    integ, skill, fus, tuned, res = (J("data_integrity.json"), J("emos_skill.json"), J("fusion_coefficients.json"),
                                     J("tuned.json"), J("test_results.json"))
    keys = ["ann_log_growth", "total_return", "max_drawdown", "sharpe_daily_ann", "n_buys", "contracts", "fees",
            "avg_exposure_frac"]
    rows = []
    for name, pm in res.items():
        e = pm.get("err_test", {})
        rows.append({"run": name, **{k: pm.get(k, np.nan) for k in keys},
                     "ERR_test": e.get("err", np.nan), "hit_rate": e.get("hit_rate", np.nan)})
    lines = ["# Vertical slice — US city daily highs (Kalshi)", "",
             f"Generated {time.strftime('%Y-%m-%d %H:%M')}. Splits: validation {cfg['dates']['valid_start']}→{cfg['dates']['valid_end']}, "
             f"test {cfg['dates']['test_start']}→{cfg['dates']['test_end']}.", "",
             "## Data integrity", "```", json.dumps(integ, indent=1, default=str), "```", "",
             "## Private model (EMOS) skill, walk-forward", "```", json.dumps(skill, indent=1), "```", "",
             "## Fusion coefficients (log σ²_mkt − log σ²_mod, standardized features)", "```", json.dumps(fus, indent=1), "```", "",
             "## Calibrated on validation (frozen for test)", "```", json.dumps(tuned, indent=1, default=float), "```", ""]
    for k, v in tabs.items():
        lines += [f"## Predictive accuracy — {k}", _md_table(v), ""]
    if rows:
        lines += ["## Test backtests ($100k, mark-to-bid NAV)", _md_table(pd.DataFrame(rows)), ""]
    lines += ["![summary](slice_summary.png)"]
    (OUT / "SUMMARY.md").write_text("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="start", default="build", choices=STAGES)
    ap.add_argument("--only", default=None, choices=STAGES)
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    OUT.mkdir(parents=True, exist_ok=True)
    todo = [a.only] if a.only else STAGES[STAGES.index(a.start):]
    for st in todo:
        log(f"=== {st}")
        if st == "test":
            stage_test(cfg, quick=a.quick)
        else:
            globals()[f"stage_{st}"](cfg)
