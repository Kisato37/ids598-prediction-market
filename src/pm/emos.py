"""Private domain model for daily-high markets: EMOS (non-homogeneous Gaussian regression)
on NBM text (NBS) + GFS MOS forecasts, discretised to integer °F, with intraday truncation at
the observed max-so-far. Walk-forward: refit monthly using only targets settled before the
month starts (minus an embargo)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

from .config import unix_s

CITIES = ["NY", "CHI", "MIA", "AUS"]


def noon_lst_ts(d: date, off: int) -> int:
    return int((datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc) - timedelta(hours=off)).timestamp())


def asof_forecasts(nbs: pd.DataFrame, gfs: pd.DataFrame, keys: pd.DataFrame) -> pd.DataFrame:
    """For each row of keys (city, target_date, t) attach the latest NBS and GFS forecast for that
    target date whose availability time is <= t."""
    out = keys.copy()
    out["_t"] = pd.to_datetime(out["t"], unit="s", utc=True)
    out = out.sort_values("_t")
    ng = {k: v.sort_values("avail") for k, v in nbs.groupby(["city", "target_date"])}
    gg = {k: v.sort_values("avail") for k, v in gfs.groupby(["city", "target_date"])}
    empty = nbs.iloc[:0]
    res = []
    for (c, d), g in out.groupby(["city", "target_date"], sort=False):
        n = ng.get((c, d), empty)
        f = gg.get((c, d), empty)
        g = g.copy()
        if len(n):
            g = pd.merge_asof(g, n[["avail", "fcst", "spread"]].rename(columns={"fcst": "nbs", "avail": "nbs_avail"}),
                              left_on="_t", right_on="nbs_avail", direction="backward")
        else:
            g["nbs"], g["spread"], g["nbs_avail"] = np.nan, np.nan, pd.NaT
        if len(f):
            g = pd.merge_asof(g, f[["avail", "fcst"]].rename(columns={"fcst": "gfs", "avail": "gfs_avail"}),
                              left_on="_t", right_on="gfs_avail", direction="backward")
        else:
            g["gfs"], g["gfs_avail"] = np.nan, pd.NaT
        res.append(g)
    return pd.concat(res, ignore_index=True).drop(columns="_t")


def design(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    d = df.copy()
    d["has_gfs"] = d["gfs"].notna().astype(float)
    d["gfs_diff"] = (d["gfs"] - d["nbs"]).fillna(0.0)
    d["spread"] = d["spread"].fillna(3.0).clip(lower=0.5)
    off = d["city"].map({c: cfg["cities"][c]["lst_offset_h"] for c in cfg["cities"]})
    noon = [noon_lst_ts(td, o) for td, o in zip(d["target_date"], off)]
    d["lead_h"] = np.clip((np.array(noon) - unix_s(d["nbs_avail"]).to_numpy()) / 3600.0, 0, None)
    return d


def _params_unpack(theta):
    a = theta[:4]          # city intercepts
    b1, b2 = theta[4], theta[5]
    c0, c1, c2 = theta[6], theta[7], theta[8]
    return a, b1, b2, c0, c1, c2


def mu_sigma(theta, d: pd.DataFrame):
    a, b1, b2, c0, c1, c2 = _params_unpack(theta)
    ci = d["city"].map({c: i for i, c in enumerate(CITIES)}).to_numpy()
    mu = a[ci] + b1 * d["nbs"].to_numpy() + b2 * d["gfs_diff"].to_numpy()
    sig = np.exp(c0 + c1 * np.log(d["spread"].to_numpy()) + c2 * np.log1p(d["lead_h"].to_numpy()))
    return mu, np.clip(sig, 0.5, 20)


def fit(train: pd.DataFrame) -> np.ndarray:
    y = train["high"].to_numpy()

    def nll(theta):
        mu, s = mu_sigma(theta, train)
        p = norm.cdf((y + 0.5 - mu) / s) - norm.cdf((y - 0.5 - mu) / s)
        return -np.mean(np.log(np.clip(p, 1e-9, 1)))

    x0 = np.array([0, 0, 0, 0, 1.0, 0.3, 0.5, 0.5, 0.1])
    r = minimize(nll, x0, method="L-BFGS-B")
    return r.x


def surv(k, mu, s):
    """P(T >= k) for integer k under the discretised normal."""
    return 1 - norm.cdf((k - 0.5 - mu) / s)


def market_prob(strike_type, floor, cap, mu, s, L):
    """P(YES) with left truncation T >= L (L = -inf when no observation)."""
    SL = np.where(np.isfinite(L), surv(L, mu, s), 1.0)
    SL = np.maximum(SL, 1e-12)

    def P_ge(k):
        return np.where(k <= L, 1.0, surv(k, mu, s) / SL)

    st = np.asarray(strike_type)
    fl = np.nan_to_num(np.asarray(floor, dtype=float))
    ca = np.nan_to_num(np.asarray(cap, dtype=float))
    out = np.full(len(st), np.nan)
    g, l, b = st == "greater", st == "less", st == "between"
    out[g] = P_ge(fl + 1)[g]
    out[l] = (1 - P_ge(ca))[l]
    out[b] = (P_ge(fl) - P_ge(ca + 1))[b]
    return np.clip(out, 1e-4, 1 - 1e-4)


def max_so_far(obs: pd.DataFrame, keys: pd.DataFrame, cfg: dict) -> np.ndarray:
    """Lower bound L on the day's high from ASOS obs in [00:00 LST of target day, t]."""
    L = np.full(len(keys), -np.inf)
    og = {c: g for c, g in obs.groupby("city")}
    for i, (c, td, t) in enumerate(zip(keys["city"], keys["target_date"], keys["t"])):
        off = cfg["cities"][c]["lst_offset_h"]
        start = int((datetime(td.year, td.month, td.day, tzinfo=timezone.utc) - timedelta(hours=off)).timestamp())
        if t <= start or c not in og:
            continue
        g = og[c]
        ts = g["ts"].to_numpy()
        a, b = np.searchsorted(ts, start, "left"), np.searchsorted(ts, t, "right")
        if b > a:
            L[i] = np.round(g["tmpf"].to_numpy()[a:b].max()) - 1
    return L


def training_frame(cli: pd.DataFrame, nbs: pd.DataFrame, gfs: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """One row per (city, target date, NBS run) with lead 0..60h before local noon."""
    n = nbs.merge(cli.rename(columns={"date": "target_date"})[["city", "target_date", "high"]],
                  on=["city", "target_date"])
    keys = n[["city", "target_date"]].copy()
    keys["t"] = unix_s(n["avail"]).to_numpy().astype("int64")
    f = asof_forecasts(nbs, gfs, keys)
    f = f.merge(cli.rename(columns={"date": "target_date"})[["city", "target_date", "high"]], on=["city", "target_date"])
    d = design(f, cfg)
    return d[(d.lead_h >= 0) & (d.lead_h <= 60) & d.nbs.notna()]


def walk_forward_params(train_df: pd.DataFrame, months: list[str], start: str, embargo_days: int = 2) -> dict:
    """Fit one parameter vector per prediction month using targets < month start - embargo."""
    params = {}
    td = pd.to_datetime(train_df["target_date"])
    for m in months:
        cut = pd.Period(m).start_time - pd.Timedelta(days=embargo_days)
        tr = train_df[(td >= pd.Timestamp(start)) & (td < cut)]
        params[m] = fit(tr)
    return params


def predict_snapshots(snap: pd.DataFrame, nbs, gfs, obs, params: dict, cfg: dict) -> pd.DataFrame:
    keys = snap[["city", "target_date", "t"]].drop_duplicates().reset_index(drop=True)
    f = asof_forecasts(nbs, gfs, keys)
    d = design(f, cfg)
    d["L"] = max_so_far(obs, d, cfg)
    d["month"] = pd.to_datetime(d["target_date"]).dt.to_period("M").astype(str)
    mus, sigs = np.full(len(d), np.nan), np.full(len(d), np.nan)
    for m, idx in d.groupby("month").groups.items():
        if m not in params:
            continue
        sub = d.loc[idx]
        ok = sub["nbs"].notna()
        mu, s = mu_sigma(params[m], sub[ok])
        mus[np.asarray(idx)[ok.to_numpy()]] = mu
        sigs[np.asarray(idx)[ok.to_numpy()]] = s
    d["mu"], d["sigma"] = mus, sigs
    out = snap.merge(d[["city", "target_date", "t", "mu", "sigma", "L", "nbs", "gfs"]],
                     on=["city", "target_date", "t"], how="left")
    ok = out["mu"].notna()
    out["p_mod"] = np.nan
    out.loc[ok, "p_mod"] = market_prob(out.loc[ok, "strike_type"].to_numpy(), out.loc[ok, "floor"].to_numpy(),
                                       out.loc[ok, "cap"].to_numpy(), out.loc[ok, "mu"].to_numpy(),
                                       out.loc[ok, "sigma"].to_numpy(), out.loc[ok, "L"].to_numpy())
    return out
