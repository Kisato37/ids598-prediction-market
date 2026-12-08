"""Micro pricing: market bias correction (P1), empirical-Bayes fusion (P4), constant blend (P3),
and event-level coherence. All fits are forward-chaining monthly (walk-forward)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .features import FEATURES

EMBARGO_DAYS = 2
FUSION_FEATURES = FEATURES + ["z_ofi_perp"]


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


def valid_quotes(df: pd.DataFrame, max_spread: float = 0.25) -> pd.Series:
    return (df["bid"] > 0) & (df["ask"] < 1) & (df["ask"] > df["bid"]) & (df["z_spread"] <= max_spread)


def snapshot_weights(df: pd.DataFrame) -> np.ndarray:
    """Each market contributes equally regardless of how many hourly snapshots it has."""
    return (1.0 / df.groupby("ticker")["t"].transform("size")).to_numpy()


def _train_mask(df, month, start):
    cut = pd.Period(month).start_time - pd.Timedelta(days=EMBARGO_DAYS)
    td = pd.to_datetime(df["target_date"])
    return (td >= pd.Timestamp(start)) & (td < cut) & df["result"].notna()


# ---------- P1: market recalibration ----------
def _fit_logit(X, y, w, l2=1e-3):
    def f(b):
        z = X @ b
        p = sigmoid(z)
        ll = -(w * (y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1)))).sum() / w.sum()
        return ll + l2 * (b[1:] ** 2).sum()
    b0 = np.zeros(X.shape[1]); b0[1] = 1.0
    return minimize(f, b0, method="L-BFGS-B").x


def calib_design(df):
    return np.column_stack([np.ones(len(df)), logit(df["mid"]), np.log1p(df["tau_close_h"].clip(lower=0))])


def walk_forward_calibration(snap: pd.DataFrame, months: list[str], start: str) -> pd.Series:
    out = pd.Series(np.nan, index=snap.index)
    vq = valid_quotes(snap)
    for m in months:
        tr = snap[vq & _train_mask(snap, m, start)]
        te = snap[vq & (snap["month"] == m)]
        if len(tr) < 500 or te.empty:
            continue
        b = _fit_logit(calib_design(tr), tr["result"].to_numpy(), snapshot_weights(tr))
        out.loc[te.index] = calib_design(te) @ b
    return out  # calibrated market logit x_mkt_tilde


# ---------- P3/P4: fusion ----------
def fusion_matrix(df: pd.DataFrame, mean=None, std=None):
    Z = df[FUSION_FEATURES].to_numpy(dtype=float)
    Z = np.where(np.isfinite(Z), Z, np.nan)
    if mean is None:
        mean, std = np.nanmean(Z, axis=0), np.nanstd(Z, axis=0) + 1e-9
    Z = np.nan_to_num((Z - mean) / std)
    return np.column_stack([np.ones(len(df)), Z]), mean, std


def fit_fusion(df: pd.DataFrame, constant: bool = False, l2: float = 1e-2):
    y = df["result"].to_numpy()
    xm, xk = logit(df["p_mod"]).to_numpy(), df["x_mkt"].to_numpy()
    w8 = snapshot_weights(df)
    X, mean, std = fusion_matrix(df)
    if constant:
        X = X[:, :1]

    def f(g):
        w = sigmoid(X @ g)
        q = sigmoid(w * xm + (1 - w) * xk)
        ll = -(w8 * (y * np.log(np.clip(q, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - q, 1e-9, 1)))).sum() / w8.sum()
        return ll + l2 * (g[1:] ** 2).sum()
    g0 = np.zeros(X.shape[1]); g0[0] = -1.0
    g = minimize(f, g0, method="L-BFGS-B").x
    return {"g": g, "mean": mean, "std": std, "constant": constant}


def apply_fusion(df: pd.DataFrame, model: dict):
    X, _, _ = fusion_matrix(df, model["mean"], model["std"])
    if model["constant"]:
        X = X[:, :1]
    w = sigmoid(X @ model["g"])
    q = sigmoid(w * logit(df["p_mod"]).to_numpy() + (1 - w) * df["x_mkt"].to_numpy())
    return q, w


def add_ofi_perp(df: pd.DataFrame) -> pd.DataFrame:
    df["z_ofi_perp"] = df["z_ofi60"] * np.sign(logit(df["p_mod"]) - df["x_mkt"])
    return df


def walk_forward_fusion(snap: pd.DataFrame, months: list[str], start: str, constant=False):
    q = pd.Series(np.nan, index=snap.index)
    w = pd.Series(np.nan, index=snap.index)
    models = {}
    ok = snap["p_mod"].notna() & snap["x_mkt"].notna()
    for m in months:
        tr = snap[ok & _train_mask(snap, m, start)]
        te = snap[ok & (snap["month"] == m)]
        if len(tr) < 500 or te.empty:
            continue
        mod = fit_fusion(tr, constant=constant)
        qq, ww = apply_fusion(te, mod)
        q.loc[te.index], w.loc[te.index] = qq, ww
        models[m] = mod
    return q, w, models


def coherent(df: pd.DataFrame, col: str) -> pd.Series:
    """Renormalise probabilities within (event, t) when the event's markets partition the outcome
    space (two tails + interior ranges); otherwise return unchanged."""
    s = df.groupby(["event", "t"])[col].transform("sum")
    n = df.groupby(["event", "t"])[col].transform("count")
    full = df.groupby("event")["ticker"].transform("nunique")
    part = (n == full) & df["event_is_partition"]
    out = pd.Series(np.where(part, df[col] / s, df[col]), index=df.index)
    if "event_is_ladder" in df and df["event_is_ladder"].fillna(False).any():
        out = coherent_ladder(df.assign(_v=out), "_v")
    return out


def coherent_ladder(df: pd.DataFrame, col: str) -> pd.Series:
    """Cumulative 'above K' ladders: P(S_T > K) must be non-increasing in K within (event, t).
    Isotonic (pool-adjacent-violators) projection per (event, t); other rows unchanged."""
    from sklearn.isotonic import isotonic_regression
    out = df[col].copy()
    lad = df["event_is_ladder"].fillna(False).astype(bool) & df[col].notna()
    if not lad.any():
        return out
    sub = df.loc[lad, ["event", "t", "floor", col]].sort_values(["event", "t", "floor"])
    v = sub[col].to_numpy(float, copy=True)
    key = sub["event"].astype(str).to_numpy() + "|" + sub["t"].astype(str).to_numpy()
    cuts = np.flatnonzero(key[1:] != key[:-1]) + 1
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(v)]):
        if b - a > 1:
            v[a:b] = isotonic_regression(v[a:b], increasing=False)
    out.loc[sub.index] = v
    return out


def event_partition_flags(markets: pd.DataFrame) -> pd.Series:
    """True if an event's markets are exactly one 'less', one 'greater' and contiguous 'between' ranges."""
    flags = {}
    for ev, g in markets.groupby("event"):
        st = g["strike_type"].tolist()
        if st.count("less") != 1 or st.count("greater") != 1:
            flags[ev] = False
            continue
        lo = g.loc[g.strike_type == "less", "cap"].iloc[0]
        hi = g.loc[g.strike_type == "greater", "floor"].iloc[0]
        b = g[g.strike_type == "between"].sort_values("floor")
        edges_ok = len(b) > 0 and b["floor"].iloc[0] == lo and b["cap"].iloc[-1] == hi and \
            (b["floor"].to_numpy()[1:] == b["cap"].to_numpy()[:-1] + 1).all()
        flags[ev] = bool(edges_ok)
    return pd.Series(flags)


def price_all(snap: pd.DataFrame, cal_months: list[str], cal_start: str, fu_months: list[str], fu_start: str):
    """Full micro-pricing pass on one bucket's snapshots (in-window rows): P1 market calibration,
    P4 EB fusion, P3 constant blend, EB fallback to the model where the quote is unusable, and
    event-level coherence. Returns (snap, fusion_models)."""
    inw = snap["in_window"]
    snap["x_mkt"] = walk_forward_calibration(snap[inw], cal_months, cal_start).reindex(snap.index)
    snap["p_mkt_cal"] = sigmoid(snap["x_mkt"])
    snap = add_ofi_perp(snap)
    q, w, models = walk_forward_fusion(snap[inw], fu_months, fu_start)
    snap["q_fused_raw"], snap["w_model"] = q.reindex(snap.index), w.reindex(snap.index)
    qc, _, _ = walk_forward_fusion(snap[inw], fu_months, fu_start, constant=True)
    snap["q_const"] = qc.reindex(snap.index)
    snap["q_fallback"] = inw & snap["q_fused_raw"].isna() & snap["p_mod"].notna()
    for c in ("q_fused_raw", "q_const"):
        snap.loc[inw, c] = snap.loc[inw, c].fillna(snap.loc[inw, "p_mod"])
    snap.loc[inw, "p_mkt_cal"] = snap.loc[inw, "p_mkt_cal"].fillna(snap.loc[inw, "mid"].clip(0.01, 0.99))
    for src, dst in (("q_fused_raw", "q_fused"), ("p_mod", "p_mod_c"), ("p_mkt_cal", "p_mkt_cal_c"),
                     ("q_const", "q_const_c")):
        snap[dst] = coherent(snap, src)
    return snap, models
