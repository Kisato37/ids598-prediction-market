"""Macro horizontal dimension: one-factor joint scenarios and rho estimation (PIT-ICC)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm


def category_order(markets: pd.DataFrame) -> pd.DataFrame:
    """Order each event's markets from coldest to warmest (natural orientation = warmer)."""
    m = markets.copy()
    key = np.where(m.strike_type == "less", -1e9, np.where(m.strike_type == "greater", 1e9, m["floor"]))
    m["_k"] = key
    m["cat"] = m.sort_values("_k").groupby("event").cumcount()
    m = m.drop(columns="_k")
    m["cat_hi"] = m["cat"]
    m["n_cat"] = m.groupby("event")["ticker"].transform("size")
    return m[["ticker", "event", "cat", "cat_hi", "n_cat"]]


def ladder_order(markets: pd.DataFrame) -> pd.DataFrame:
    """Cumulative 'above K' ladder (every market strike_type 'greater'). With ascending strikes
    K_1 < ... < K_n the outcome category O = #{j: S_T > K_j} in {0..n}; market j pays YES iff O >= j,
    i.e. on the category interval [cat, cat_hi] = [j, n]. Natural orientation = higher price."""
    m = markets.sort_values(["event", "floor"]).copy()
    m["cat"] = m.groupby("event").cumcount() + 1
    m["cat_hi"] = m.groupby("event")["ticker"].transform("size")
    m["n_cat"] = m["cat_hi"] + 1
    return m[["ticker", "event", "cat", "cat_hi", "n_cat"]]


def event_distribution(cat, cat_hi, q, n_cat: int):
    """Category distribution of one event from its markets' P(YES), or None if it cannot be formed.
    Partition events (every market pays on one category): the normalised q, all markets required.
    Ladder events (market pays on [cat, n_cat-1]): q is the survival function P(O >= cat); it is
    projected onto non-increasing sequences (isotonic) and differenced."""
    from sklearn.isotonic import isotonic_regression
    cat, hi, q = np.asarray(cat, int), np.asarray(cat_hi, int), np.asarray(q, float)
    if not np.isfinite(q).all():
        return None
    if (cat == hi).all():
        if len(cat) != n_cat:
            return None
        pr = np.zeros(n_cat)
        pr[cat] = q
        return pr / pr.sum() if (pr > 0).all() else None
    if len(cat) != n_cat - 1 or not (hi == n_cat - 1).all():
        return None
    o = np.argsort(cat)
    sv = isotonic_regression(np.clip(q[o], 0.0, 1.0), increasing=False)
    surv = np.concatenate([[1.0], sv, [0.0]])
    pr = np.clip(surv[:-1] - surv[1:], 0.0, None)
    return pr / pr.sum() if pr.sum() > 0 else None


def realized_category(cat, cat_hi, result):
    """Realised outcome category from market results (None if inconsistent or unresolved)."""
    cat, hi, res = np.asarray(cat, int), np.asarray(cat_hi, int), np.asarray(result, float)
    if np.isnan(res).any():
        return None
    if (cat == hi).all():
        w = cat[res == 1]
        return int(w[0]) if len(w) == 1 else None
    o = int(cat[res == 1].max()) if (res == 1).any() else 0
    return o if ((res == 1) == (cat <= o)).all() else None


def randomized_pit(probs: np.ndarray, realized: int, rng) -> float:
    """probs ordered cold->warm; returns u ~ U(0,1) under a calibrated forecast."""
    cdf = np.concatenate([[0.0], np.cumsum(probs)])
    cdf = cdf / cdf[-1]
    return cdf[realized] + rng.uniform() * (cdf[realized + 1] - cdf[realized])


def estimate_rho(pit: pd.DataFrame) -> dict:
    """pit: columns [cluster, u]. One-way random-effects ICC of eta = Phi^-1(u) (ANOVA/REML-equivalent
    moment estimator for unbalanced groups)."""
    d = pit.copy()
    d["eta"] = norm.ppf(np.clip(d["u"], 1e-6, 1 - 1e-6))
    g = d.groupby("cluster")["eta"]
    k = g.ngroups
    n_i = g.size().to_numpy()
    N = n_i.sum()
    grand = d["eta"].mean()
    ssb = (n_i * (g.mean().to_numpy() - grand) ** 2).sum()
    ssw = ((d["eta"] - g.transform("mean")) ** 2).sum()
    msb, msw = ssb / max(k - 1, 1), ssw / max(N - k, 1)
    n0 = (N - (n_i ** 2).sum() / N) / max(k - 1, 1)
    if N - k < 30:  # no (or too little) replication within clusters: rho is not identified
        return {"rho": 0.0, "rho_se": np.nan, "identified": False, "mean_eta": float(grand),
                "sd_eta": float(d["eta"].std()), "n_events": int(N), "n_clusters": int(k)}
    s2b = max((msb - msw) / n0, 0.0)
    rho = s2b / (s2b + msw) if (s2b + msw) > 0 else 0.0
    # cluster bootstrap SE
    rng = np.random.default_rng(0)
    cl = d["cluster"].unique()
    boots = []
    groups = {c: v for c, v in d.groupby("cluster")}
    for _ in range(200):
        pick = rng.choice(cl, len(cl))
        s = pd.concat([groups[c].assign(cluster=j) for j, c in enumerate(pick)], ignore_index=True)
        gb = s.groupby("cluster")["eta"]
        ni = gb.size().to_numpy(); Nn = ni.sum(); kk = len(ni)
        if kk < 3:
            continue
        msb_ = (ni * (gb.mean().to_numpy() - s["eta"].mean()) ** 2).sum() / (kk - 1)
        msw_ = ((s["eta"] - gb.transform("mean")) ** 2).sum() / max(Nn - kk, 1)
        n0_ = (Nn - (ni ** 2).sum() / Nn) / (kk - 1)
        sb = max((msb_ - msw_) / n0_, 0.0)
        boots.append(sb / (sb + msw_))
    return {"rho": float(rho), "rho_se": float(np.std(boots)) if boots else np.nan, "identified": True,
            "mean_eta": float(grand),
            "sd_eta": float(d["eta"].std()), "n_events": int(N), "n_clusters": int(k)}


def simulate_outcomes(event_probs: dict, event_cluster: dict, rho, S: int, rng) -> dict:
    """event_probs: event -> probs ordered cold->warm. Returns event -> int array (S,) of category draws.
    U_e = sqrt(rho) Z_cluster + sqrt(1-rho) eps_e (antithetic pairs), o_e = F_e^{-1}(Phi(U_e))."""
    half = S // 2
    clusters = sorted(set(event_cluster.values()))
    Z = {c: rng.standard_normal(half) for c in clusters}
    out = {}
    for e, p in event_probs.items():
        eps = rng.standard_normal(half)
        r = rho[event_cluster[e]] if isinstance(rho, dict) else rho
        U = np.sqrt(r) * Z[event_cluster[e]] + np.sqrt(1 - r) * eps
        U = np.concatenate([U, -U])
        cdf = np.cumsum(p) / np.sum(p)
        out[e] = np.minimum(np.searchsorted(cdf, norm.cdf(U), side="right"), len(p) - 1)
    return out
