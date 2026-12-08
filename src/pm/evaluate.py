"""Predictive and portfolio metrics."""
from __future__ import annotations

import numpy as np
import pandas as pd


def logloss(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def predictive_table(df: pd.DataFrame, cols: dict) -> pd.DataFrame:
    """Market-weighted log loss / Brier for each forecast column, plus date-clustered paired test of
    each column vs. the first one (the baseline)."""
    d = df.dropna(subset=list(cols.values()) + ["result"]).copy()
    w = 1.0 / d.groupby("ticker")["t"].transform("size")
    out, base = [], None
    for name, c in cols.items():
        ll = logloss(d[c].to_numpy(), d["result"].to_numpy())
        br = (d[c].to_numpy() - d["result"].to_numpy()) ** 2
        row = {"forecast": name, "log_loss": float(np.average(ll, weights=w)),
               "brier": float(np.average(br, weights=w)), "n_snapshots": len(d), "n_markets": d["ticker"].nunique()}
        if base is None:
            base = ll
        else:
            diff = pd.Series((ll - base) * w.to_numpy()).groupby(d["target_date"].to_numpy()).sum()
            wd = pd.Series(w.to_numpy()).groupby(d["target_date"].to_numpy()).sum()
            per_day = diff / wd
            row["dlogloss_vs_base"] = float(per_day.mean())
            row["t_stat_date_clustered"] = float(per_day.mean() / (per_day.std(ddof=1) / np.sqrt(len(per_day))))
        out.append(row)
    return pd.DataFrame(out)


def reliability(df: pd.DataFrame, col: str, bins: int = 10) -> pd.DataFrame:
    d = df.dropna(subset=[col, "result"])
    b = pd.cut(d[col], np.linspace(0, 1, bins + 1), include_lowest=True)
    return d.groupby(b, observed=True).agg(pred=(col, "mean"), obs=("result", "mean"), n=("result", "size")).reset_index()


def portfolio_metrics(nav: pd.DataFrame, trades: pd.DataFrame, bankroll: float) -> dict:
    if nav.empty:
        return {}
    s = nav.set_index(pd.to_datetime(nav["t"], unit="s", utc=True))["nav"]
    daily = s.resample("1D").last().dropna()
    days = max((s.index[-1] - s.index[0]).total_seconds() / 86400, 1)
    r = np.log(daily).diff().dropna()
    peak = s.cummax()
    dd = (s / peak - 1).min()
    buys = trades[trades["type"] == "buy"] if len(trades) else trades
    m = {"final_nav": float(s.iloc[-1]), "total_return": float(s.iloc[-1] / bankroll - 1),
         "ann_log_growth": float(np.log(s.iloc[-1] / bankroll) * 365 / days),
         "sharpe_daily_ann": float(r.mean() / r.std() * np.sqrt(365)) if r.std() > 0 else np.nan,
         "max_drawdown": float(dd), "cvar95_daily": float(-r[r <= r.quantile(0.05)].mean()) if len(r) > 20 else np.nan,
         "n_buys": int(len(buys)), "contracts": float(buys["n"].sum()) if len(buys) else 0.0,
         "fees": float(buys["fee"].sum()) if len(buys) else 0.0,
         "gross_bought": float(-buys["cash_flow"].sum()) if len(buys) else 0.0,
         "avg_exposure_frac": float((nav["exposure"] / nav["nav"]).mean()),
         "days": float(days)}
    return m


def edge_realization(trades: pd.DataFrame, mkt_info: pd.DataFrame, block_reps: int = 1000, seed: int = 0) -> dict:
    """Per-dollar realised vs predicted return on executed buys; day-block bootstrap SE of the ratio."""
    if trades.empty or "type" not in trades:
        return {"n": 0}
    b = trades[trades["type"] == "buy"].merge(mkt_info[["ticker", "result", "settlement_value"]], on="ticker")
    if b.empty:
        return {"n": 0}
    yes = b["result"].fillna(b["settlement_value"])
    win = np.where(b["dir"] == 1, yes, 1 - yes)
    cost_per = (-b["cash_flow"]) / b["n"]
    b["realized"] = win / cost_per - 1
    b["predicted"] = b["q"] / cost_per - 1
    b["day"] = pd.to_datetime(b["t"], unit="s", utc=True).dt.date
    ratio = b["realized"].mean() / b["predicted"].mean()
    rng = np.random.default_rng(seed)
    days = b["day"].unique()
    g = {d: x for d, x in b.groupby("day")}
    boots = []
    for _ in range(block_reps):
        s = pd.concat([g[d] for d in rng.choice(days, len(days))])
        if s["predicted"].mean() > 0:
            boots.append(s["realized"].mean() / s["predicted"].mean())
    return {"n": int(len(b)), "mean_realized": float(b["realized"].mean()), "mean_predicted": float(b["predicted"].mean()),
            "err": float(ratio), "err_se": float(np.std(boots)), "hit_rate": float(win.mean()),
            "n_days": int(len(days))}
