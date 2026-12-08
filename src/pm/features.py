"""Decision-time snapshots: best-quote state, liquidity and order-flow features.

Design constraint: every z_* feature is computed only from 1-minute best bid/ask bars and
trade prints with timestamps <= t. exec_* columns look *forward* and are used only by the
execution simulator, never as model inputs (enforced by tests/test_leakage.py).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .kalshi import decision_window_end_ts

FEATURES = ["z_spread", "z_rel_spread", "z_logv60", "z_logv_open", "z_log_illiq", "z_ntr60",
            "z_stale_trade", "z_stale_quote", "z_ofi60", "z_absofi60", "z_logtau", "z_extreme"]


def _logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def quote_and_flow(t: np.ndarray, bars: dict, trades: dict) -> dict:
    """Features for one ticker at grid times t (unix seconds). Uses only data with ts <= t."""
    out = {}
    bt = bars["ts"]
    i = np.searchsorted(bt, t, side="right") - 1
    has = i >= 0
    ii = np.where(has, i, 0)
    out["bid"] = np.where(has, bars["bid_c"][ii], np.nan)
    out["ask"] = np.where(has, bars["ask_c"][ii], np.nan)
    out["z_stale_quote"] = np.where(has, (t - bt[ii]) / 60.0, np.nan)

    tt, tp, tc, ts_ = trades["ts"], trades["price"], trades["count"], trades["sign"]
    csum_c = np.concatenate([[0.0], np.cumsum(tc)])
    csum_dv = np.concatenate([[0.0], np.cumsum(tc * tp)])
    csum_sc = np.concatenate([[0.0], np.cumsum(tc * ts_)])
    hi = np.searchsorted(tt, t, side="right")
    lo = np.searchsorted(tt, t - 3600, side="right")
    v60 = csum_c[hi] - csum_c[lo]
    out["v60"] = v60
    out["z_logv60"] = np.log1p(v60)
    out["z_logv_open"] = np.log1p(csum_c[hi])
    out["z_ntr60"] = np.log1p(hi - lo)
    ofi = np.where(v60 > 0, (csum_sc[hi] - csum_sc[lo]) / np.maximum(v60, 1e-9), 0.0)
    out["z_ofi60"] = ofi
    out["z_absofi60"] = np.abs(ofi)
    last = np.where(hi > 0, tt[np.maximum(hi - 1, 0)], np.nan) if len(tt) else np.full(len(t), np.nan)
    out["z_stale_trade"] = np.log1p(np.where(hi > 0, (t - last) / 60.0, 1e4))
    # Amihud on the logit scale over minutes with trades in (t-60min, t]
    illiq = np.full(len(t), np.nan)
    for k in range(len(t)):
        a, b = lo[k], hi[k]
        if b - a < 2:
            continue
        mins = (tt[a:b] // 60).astype(np.int64)
        dv = tc[a:b] * tp[a:b]
        u, inv = np.unique(mins, return_inverse=True)
        if len(u) < 2:
            continue
        dvm = np.bincount(inv, weights=dv)
        cm = np.bincount(inv, weights=tc[a:b])
        vwap = dvm / np.maximum(cm, 1e-9)
        r = np.abs(np.diff(_logit(vwap)))
        illiq[k] = np.mean(r / np.maximum(dvm[1:], 1e-6))
    out["z_log_illiq"] = np.log(illiq + 1e-6)
    return out


def execution_view(t: np.ndarray, bars: dict, trades: dict, latency_s: int = 60, horizon_s: int = 3600) -> dict:
    """Forward-looking quantities for fill simulation only (NOT features)."""
    bt = bars["ts"]
    j = np.searchsorted(bt, t + latency_s, side="right") - 1
    has = j >= 0
    jj = np.where(has, j, 0)
    exact = has & (bt[jj] > t)  # a bar inside (t, t+latency]
    ask_worse = np.where(exact, np.maximum(bars["ask_o"][jj], bars["ask_c"][jj]), bars["ask_c"][jj])
    bid_worse = np.where(exact, np.minimum(bars["bid_o"][jj], bars["bid_c"][jj]), bars["bid_c"][jj])
    tt, tc = trades["ts"], trades["count"]
    csum = np.concatenate([[0.0], np.cumsum(tc)])
    vnext = csum[np.searchsorted(tt, t + horizon_s, side="right")] - csum[np.searchsorted(tt, t, side="right")]
    return {"exec_yes_px": np.where(has, ask_worse, np.nan),
            "exec_no_px": np.where(has, 1 - bid_worse, np.nan),
            "exec_vnext": vnext}


def grid_times(open_ts: int, end_ts: int, step_s: int) -> np.ndarray:
    first = (open_ts // step_s + 1) * step_s
    return np.arange(first, end_ts + 1, step_s, dtype=np.int64)


def build_snapshots(markets: pd.DataFrame, bars: pd.DataFrame, trades: pd.DataFrame, cfg: dict,
                    include_exec: bool = True, window_end: dict | None = None) -> pd.DataFrame:
    """window_end: optional {event: unix ts} decision-window end (default: weather rule, 12:00 LST)."""
    step = cfg["decision"]["grid_minutes"] * 60
    end_h = cfg["decision"]["window_end_lst_hour"]
    lat = cfg["decision"]["latency_minutes"] * 60
    bars_g = {k: g for k, g in bars.groupby("ticker")}
    tr_g = {k: g for k, g in trades.groupby("ticker")}
    empty_tr = {"ts": np.array([]), "price": np.array([]), "count": np.array([]), "sign": np.array([])}
    rows = []
    for ev, mg in markets.groupby("event"):
        city = mg["city"].iloc[0]
        td = mg["target_date"].iloc[0]
        if window_end is not None:
            if ev not in window_end:
                continue
            wend = int(window_end[ev])
        else:
            wend = decision_window_end_ts(td, cfg["cities"][city]["lst_offset_h"], end_h)
        # grid over the full market life (marks for held positions); in_window flags decision times
        t = grid_times(int(mg["open_ts"].min()), int(mg["close_ts"].max()), step)
        if len(t) == 0:
            continue
        for _, m in mg.iterrows():
            b = bars_g.get(m.ticker)
            if b is None or b.empty:
                continue
            bd = {c: b[c].to_numpy() for c in ["ts", "bid_c", "ask_c", "bid_o", "ask_o"]}
            tg = tr_g.get(m.ticker)
            td_ = empty_tr if tg is None else {c: tg[c].to_numpy() for c in ["ts", "price", "count", "sign"]}
            f = quote_and_flow(t, bd, td_)
            df = pd.DataFrame(f)
            df["t"] = t
            if include_exec:
                for k, v in execution_view(t, bd, td_, lat).items():
                    df[k] = v
            df["ticker"] = m.ticker
            df["event"] = ev
            df["in_window"] = t <= min(wend, int(m.close_ts))
            # typical hourly volume since open (known at t) -> reference for the participation cap
            df["v_avg_h"] = np.expm1(df["z_logv_open"]) / np.maximum((t - int(m.open_ts)) / 3600.0, 1.0)
            rows.append(df)
    snap = pd.concat(rows, ignore_index=True)
    mk = markets.copy()
    # Scheduled close, known ex ante. For settled sports markets close_ts is the *actual* close (it moves with
    # game length / overtime), so it must not feed features or durations; weather close times are scheduled.
    if "sched_close_ts" not in mk:
        mk["sched_close_ts"] = mk["close_ts"]
    snap = snap.merge(mk[["ticker", "city", "target_date", "strike_type", "floor", "cap", "close_ts", "sched_close_ts",
                          "settle_ts", "result", "settlement_value", "rules_source"]], on="ticker")
    snap["mid"] = (snap["bid"] + snap["ask"]) / 2
    snap["z_spread"] = snap["ask"] - snap["bid"]
    snap["z_rel_spread"] = snap["z_spread"] / snap["mid"].clip(lower=0.01)
    snap["tau_close_h"] = (snap["sched_close_ts"] - snap["t"]) / 3600.0
    snap["z_logtau"] = np.log1p(snap["tau_close_h"].clip(lower=0))
    snap["z_extreme"] = (snap["mid"] - 0.5).abs()
    snap["month"] = pd.to_datetime(snap["target_date"]).dt.to_period("M").astype(str)
    return snap
