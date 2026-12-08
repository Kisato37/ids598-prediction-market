"""Constrained Simultaneous Kelly (CSK) program solved at each decision time (multi-bucket).

Decision variable f_i >= 0: fraction of NAV spent (fees included) buying candidate i (YES or NO
side of one market). Held positions enter through their scenario P&L and their current
liquidation value. All caps limit *new* buying (rhs floored at 0), so price moves on existing
holdings never make the program infeasible."""
from __future__ import annotations

from dataclasses import dataclass

import cvxpy as cp
import numpy as np


@dataclass
class CSKOptions:
    risk_constraints: bool = True    # C1-C6 (cash constraint always on)
    annualize: bool = True
    cvar: bool = True
    hhi: bool = True
    bucket_caps: bool = True


LAST_STATUS = None


def single_kelly(q, c):
    return np.maximum((q - c) / (1 - c), 0.0)


def _tail_mean(x: np.ndarray, alpha: float) -> float:
    """Discrete CVaR_alpha of losses x, identical to the Rockafellar-Uryasev LP value
    min_xi xi + E[(x - xi)^+]/(1-alpha) (handles non-integer (1-alpha)*S without rounding)."""
    xs = np.sort(x)[::-1]
    m = (1 - alpha) * len(xs)
    k = int(np.floor(m + 1e-9))
    tail = xs[:k].sum() + (m - k) * (xs[k] if k < len(xs) else 0.0)
    return float(tail / m)


def solve(R: np.ndarray, groups: np.ndarray, group_w: dict, A_by_group: dict,
          h_mkt: np.ndarray, evt_index: np.ndarray, h_evt: np.ndarray,
          bucket_index: np.ndarray, h_bucket: np.ndarray, A_by_bucket: np.ndarray,
          macro_of_bucket: np.ndarray, h_macro: np.ndarray,
          cash_frac: float, kelly_cap: np.ndarray, part_cap: np.ndarray, cfg: dict, opt: CSKOptions):
    """R: (S, n) per-dollar returns of candidates. groups: (n,) group id; group_w: id -> annualisation
    weight; A_by_group: id -> (S,) held P&L / NAV in that group. h_mkt: (n,) held value in the same
    market; evt_index: (n,) -> h_evt (E,). bucket_index: (n,) -> h_bucket (B,), A_by_bucket (B, S);
    macro_of_bucket: (B,) -> h_macro (M,). Returns f (n,) or None."""
    S, n = R.shape
    rk = cfg["risk"]
    f = cp.Variable(n, nonneg=True)
    cons = [f <= np.maximum(np.minimum(kelly_cap, part_cap), 0.0),
            cp.sum(f) <= max(cash_frac - rk["cash_buffer"], 0.0)]
    if opt.risk_constraints:
        nb, nm = len(h_bucket), len(h_macro)
        Mb = np.zeros((nb, n)); Mb[bucket_index, np.arange(n)] = 1.0
        Mm = np.zeros((nm, nb)); Mm[macro_of_bucket, np.arange(nb)] = 1.0
        Me = np.zeros((len(h_evt), n)); Me[evt_index, np.arange(n)] = 1.0
        cons.append(f <= np.maximum(rk["u_mkt"] - h_mkt, 0.0))
        cons.append(Me @ f <= np.maximum(rk["u_evt"] - h_evt, 0.0))
        fb = Mb @ f                     # new exposure per inner bucket
        fm = Mm @ fb                    # new exposure per macro bucket
        if opt.bucket_caps:
            cons.append(fb <= np.maximum(rk["u_bucket"] - h_bucket, 0.0))
            cons.append(fm <= np.maximum(rk["U_macro"] - h_macro, 0.0))
        cons.append(cp.sum(f) <= max(rk["gross_G"] - h_bucket.sum(), 0.0))
        if opt.hhi:  # convex surrogate: sum_B x_B^2 <= HHI_max * G^2 (never tighter than the held book)
            rhs = max(rk["hhi_max"] * rk["gross_G"] ** 2, float((h_macro ** 2).sum()) + 1e-6)
            cons.append(cp.sum_squares(h_macro + fm) <= rhs)
        if opt.cvar:
            for b in range(nb):
                idx = np.where(bucket_index == b)[0]
                if len(idx) == 0:
                    continue
                Lb = -(A_by_bucket[b] + R[:, idx] @ f[idx])
                kap = max(rk["cvar_kappa_bucket"], _tail_mean(-A_by_bucket[b], rk["cvar_alpha_bucket"]) + 1e-6)
                xi = cp.Variable()
                cons.append(xi + cp.sum(cp.pos(Lb - xi)) / ((1 - rk["cvar_alpha_bucket"]) * S) <= kap)
            A_tot = A_by_bucket.sum(axis=0)
            L = -(A_tot + R @ f)
            kap = max(rk["cvar_kappa_port"], _tail_mean(-A_tot, rk["cvar_alpha_port"]) + 1e-6)
            xi = cp.Variable()
            cons.append(xi + cp.sum(cp.pos(L - xi)) / ((1 - rk["cvar_alpha_port"]) * S) <= kap)
    wmax = max(group_w.values()) if opt.annualize else 1.0
    obj = 0
    for g in np.unique(groups):
        idx = np.where(groups == g)[0]
        w = (group_w[g] / wmax) if opt.annualize else 1.0
        obj += w * cp.sum(cp.log(1 + A_by_group.get(g, 0.0) + R[:, idx] @ f[idx])) / S
    prob = cp.Problem(cp.Maximize(obj), cons)
    global LAST_STATUS
    try:
        prob.solve(solver=cp.CLARABEL)
    except Exception:
        try:
            prob.solve(solver=cp.SCS, max_iters=5000)
        except Exception:
            return None
    LAST_STATUS = prob.status
    if f.value is None or prob.status not in ("optimal", "optimal_inaccurate"):
        return None
    return np.clip(f.value, 0, None)
