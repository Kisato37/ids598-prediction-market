"""Temporal dimension: central treasury, rolling re-optimisation, execution, settlement.
Multi-bucket: snapshots carry `bucket` and `macro`; lambda, rho and payout lag may be per bucket."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import csk, risk


@dataclass
class RunSpec:
    name: str
    prob_col: str = "q_fused"        # column with the strategy's posterior P(YES)
    mode: str = "csk"                # "csk" | "independent"
    lam: float | dict = 1.0          # fractional-Kelly cap lambda_b (float = same for all buckets)
    rho: float | dict = 0.0          # one-factor correlation per bucket
    opts: csk.CSKOptions = field(default_factory=csk.CSKOptions)
    edge_min: float | None = None    # override config
    fill_rule: str = "lenient"       # "lenient": pi x max(next-60m prints, avg hourly vol); "strict": next-60m prints
    participation: float | None = None
    buckets: tuple | None = None     # restrict trading to these buckets (leave-one-bucket-out)


def _per_bucket(x, b, default=0.0):
    return x.get(b, default) if isinstance(x, dict) else x


def fee(px, n, theta):
    return math.ceil(100 * theta * n * px * (1 - px) - 1e-9) / 100


def run(snap: pd.DataFrame, cats: pd.DataFrame, cfg: dict, spec: RunSpec, start: str, end: str,
        payout_lag_h, log=None) -> dict:
    theta = cfg["costs"]["taker_theta"] * cfg["costs"]["fee_multiplier"]
    cand_cfg, rk, tp = cfg["candidates"], cfg["risk"], cfg["temporal"]
    edge_min = spec.edge_min if spec.edge_min is not None else cand_cfg["edge_min"]
    pi = spec.participation if spec.participation is not None else rk["participation"]
    S = cfg["scenarios"]["S"]
    t0 = pd.Timestamp(start, tz="UTC").timestamp()
    t1 = (pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=8)).timestamp()
    df = snap[(snap["t"] >= t0) & (snap["t"] <= t1)]
    if "bucket" not in df:
        df = df.assign(bucket="weather", macro="Weather")
    if spec.buckets is not None:
        df = df[df["bucket"].isin(spec.buckets)]
    cats = cats.copy()
    if "cat_hi" not in cats:  # partition-only category table (one paying category per market)
        cats["cat_hi"] = cats["cat"]
    if "n_cat" not in cats:
        cats["n_cat"] = cats.merge(df[["ticker", "event"]].drop_duplicates(), on="ticker")\
            .groupby("event")["ticker"].transform("size").reindex(cats.index)
    df = df.merge(cats[["ticker", "cat", "cat_hi", "n_cat"]], on="ticker", how="left")
    if "event_is_ladder" not in df:
        df = df.assign(event_is_ladder=False)
    clus_col = "cluster_key" if "cluster_key" in df else "target_date"
    buckets = sorted(df["bucket"].unique())
    macros = sorted(df["macro"].unique())
    b_idx = {b: i for i, b in enumerate(buckets)}
    m_idx = {m: i for i, m in enumerate(macros)}
    macro_of = df.drop_duplicates("bucket").set_index("bucket")["macro"].to_dict()
    macro_of_bucket = np.array([m_idx[macro_of[b]] for b in buckets])
    last_target = pd.Timestamp(end).date()
    close_col = "sched_close_ts" if "sched_close_ts" in df else "close_ts"  # ex-ante close for durations
    by_t = {t: g for t, g in df.groupby("t")}
    times = sorted(by_t)
    mi = df.drop_duplicates("ticker")
    mkt_info = {tk: (st if np.isfinite(st) else np.inf, res, sv, b) for tk, st, res, sv, b in
                zip(mi["ticker"], mi["settle_ts"], mi["result"], mi["settlement_value"], mi["bucket"])}
    cash = float(rk["bankroll"])
    pos: dict[str, dict] = {}
    last_mark: dict[str, float] = {}
    evt_probs: dict[str, np.ndarray] = {}
    evt_meta: dict[str, dict] = {}
    nav_log, trades, solves = [], [], []
    windows = np.array(tp["windows_hours"], dtype=float)
    ctx = dict(buckets=buckets, b_idx=b_idx, macros=macros, macro_of_bucket=macro_of_bucket, windows=windows)
    for t in times:
        g = by_t[t]
        # 1) settlement
        cash += _settle_due(pos, t, trades)
        # 2) marks (liquidation value per contract of the held side)
        gi = g.set_index("ticker")
        for tk, p in pos.items():
            if tk in gi.index:
                r = gi.loc[tk]
                m = r["bid"] if p["dir"] == 1 else 1 - r["ask"]
                if np.isfinite(m):
                    last_mark[tk] = m
        nav = cash + sum(p["n"] * last_mark.get(tk, 0.0) for tk, p in pos.items())
        if spec.mode == "csk" and spec.opts.risk_constraints:
            cash = _forced_reduction(pos, last_mark, nav, cash, t, theta, rk, trades, macro_of)
        # update event distributions (latest coherent posterior per event, natural orientation)
        w = g[g["in_window"] & g[spec.prob_col].notna()]
        for ev, ge in w.groupby("event"):
            if ge["cat"].notna().all() and (ge["event_is_partition"].iloc[0] or ge["event_is_ladder"].iloc[0]):
                pr = risk.event_distribution(ge["cat"], ge["cat_hi"], ge[spec.prob_col], int(ge["n_cat"].iloc[0]))
                if pr is not None:
                    b = ge["bucket"].iloc[0]
                    evt_probs[ev] = pr
                    evt_meta[ev] = {"cluster": f"{b}|{ge[clus_col].iloc[0]}", "bucket": b,
                                    "payout": ge[close_col].iloc[0] + _per_bucket(payout_lag_h, b, 0.0) * 3600}
        # 3) candidates
        c = w[(w["target_date"] <= last_target) & (w["bid"] > 0) & (w["ask"] < 1) &
              (w["z_spread"] <= cand_cfg["spread_max"]) & w["event"].isin(evt_probs.keys())]
        rows = []
        for r in c.itertuples():
            if _per_bucket(spec.lam, r.bucket) <= 0:
                continue
            for d in (1, -1):
                px = r.ask if d == 1 else 1 - r.bid
                if not (cand_cfg["price_band"][0] <= px <= cand_cfg["price_band"][1]):
                    continue
                held = pos.get(r.ticker)
                if held and held["dir"] != d:
                    continue
                cc = px + theta * px * (1 - px)
                qd = getattr(r, spec.prob_col) if d == 1 else 1 - getattr(r, spec.prob_col)
                if qd - cc > edge_min:
                    vref = max(r.v60, r.v_avg_h)
                    vfill = r.exec_vnext if spec.fill_rule == "strict" else max(r.exec_vnext, r.v_avg_h)
                    rows.append((r.ticker, r.event, r.bucket, d, int(r.cat), int(r.cat_hi), px, cc, qd, vref,
                                 r.exec_yes_px if d == 1 else r.exec_no_px, vfill, r.bid if d == 1 else 1 - r.ask))
        if rows and nav > 0:
            C = pd.DataFrame(rows, columns=["ticker", "event", "bucket", "dir", "cat", "cat_hi", "px", "c", "q", "v60", "xpx",
                                            "vnext", "mk"])
            f = _decide(C, pos, last_mark, evt_probs, evt_meta, nav, cash, t, spec, cfg, S, pi, ctx)
            solves.append({"t": t, "n_cand": len(C), "ok": f is not None, "status": csk.LAST_STATUS})
            if f is not None:
                cash = _execute(C, f, pos, nav, cash, t, theta, tp, trades, last_mark, mkt_info, pi)
        nav_log.append(_nav_row(t, cash, pos, last_mark, buckets))
    cash = _settle_remaining(pos, cash, trades, nav_log, last_mark, buckets)
    return {"nav": pd.DataFrame(nav_log), "trades": pd.DataFrame(trades), "solves": pd.DataFrame(solves),
            "open_positions": len(pos)}


def _settle_due(pos, t, trades):
    """Pay out every held position whose settlement time is <= t; returns the cash received."""
    got = 0.0
    for tk in [k for k, p in pos.items() if p["settle_ts"] <= t]:
        p = pos.pop(tk)
        yes = p["result"] if not np.isnan(p["result"]) else p["sv"]
        pay = p["n"] * (yes if p["dir"] == 1 else 1 - yes)
        got += pay
        trades.append({"t": t, "ticker": tk, "type": "settle", "dir": p["dir"], "n": p["n"], "px": np.nan,
                       "cash_flow": pay, "fee": 0.0, "bucket": p["bucket"]})
    return got


def _nav_row(t, cash, pos, last_mark, buckets):
    expo_b = {b: 0.0 for b in buckets}
    for tk, p in pos.items():
        expo_b[p["bucket"]] += p["n"] * last_mark.get(tk, 0.0)
    return {"t": t, "nav": cash + sum(expo_b.values()), "cash": cash, "n_pos": len(pos),
            "exposure": sum(expo_b.values()), **{f"expo_{b}": v for b, v in expo_b.items()}}


def _settle_remaining(pos, cash, trades, nav_log, last_mark, buckets):
    """End of data: positions bought near the last snapshot settle after it. Pay them out at their own
    settlement times (no further decisions), so final NAV equals cash and matches cash-flow P&L. Positions
    without a known settlement stay marked at their last liquidation value."""
    for st in sorted({p["settle_ts"] for p in pos.values() if np.isfinite(p["settle_ts"])}):
        cash += _settle_due(pos, st, trades)
        nav_log.append(_nav_row(st, cash, pos, last_mark, buckets))
    return cash


def _decide(C, pos, last_mark, evt_probs, evt_meta, nav, cash, t, spec, cfg, S, pi, ctx):
    rk, tp = cfg["risk"], cfg["temporal"]
    n = len(C)
    lam = np.array([_per_bucket(spec.lam, b) for b in C["bucket"]])
    fstar = csk.single_kelly(C["q"].to_numpy(), C["c"].to_numpy())
    h_mkt = np.array([pos[tk]["n"] * last_mark.get(tk, 0.0) / nav if tk in pos and pos[tk]["dir"] == d else 0.0
                      for tk, d in zip(C["ticker"], C["dir"])])
    kelly_cap = np.maximum(lam * fstar - h_mkt, 0.0)
    part_cap = pi * C["v60"].to_numpy() * C["c"].to_numpy() / nav
    if spec.mode == "independent":
        f = np.minimum(kelly_cap, part_cap)
        room = max(cash / nav - rk["cash_buffer"], 0.0)
        return f * min(1.0, room / f.sum()) if f.sum() > 0 else f
    events = sorted(set(C["event"]) | {p["event"] for p in pos.values() if p["event"] in evt_probs})
    rng = np.random.default_rng(cfg["scenarios"]["seed"] + int(t) % 100000)
    clusters = {e: evt_meta[e]["cluster"] for e in events}
    rho_c = {evt_meta[e]["cluster"]: _per_bucket(spec.rho, evt_meta[e]["bucket"]) for e in events}
    O = risk.simulate_outcomes({e: evt_probs[e] for e in events}, clusters, rho_c, S, rng)
    R = np.empty((S, n))
    for j, r in enumerate(C.itertuples()):
        yes = (O[r.event] >= r.cat) & (O[r.event] <= r.cat_hi)
        win = yes if r.dir == 1 else ~yes
        R[:, j] = win / r.c - 1
    windows, b_idx = ctx["windows"], ctx["b_idx"]

    def gid(bucket, tau_h):  # group = (inner bucket, resolution window)
        return b_idx[bucket] * 100 + int(np.searchsorted(windows, tau_h, side="right"))
    tau_c = np.array([max((evt_meta[e]["payout"] - t) / 3600, tp["tau_floor_hours"]) for e in C["event"]])
    groups = np.array([gid(b, x) for b, x in zip(C["bucket"], tau_c)])
    tau_g: dict[int, list] = {}
    for gg, x in zip(groups, tau_c):
        tau_g.setdefault(gg, []).append(x)
    nb = len(ctx["buckets"])
    A_by_group: dict[int, np.ndarray] = {}
    A_by_bucket = np.zeros((nb, S))
    h_bucket = np.zeros(nb)
    h_evt = np.zeros(len(events))
    ev_idx = {e: i for i, e in enumerate(events)}
    for tk, p in pos.items():
        mk = last_mark.get(tk, 0.0)
        val = p["n"] * mk / nav
        bi = b_idx[p["bucket"]]
        h_bucket[bi] += val
        if p["event"] in ev_idx:
            h_evt[ev_idx[p["event"]]] += val
        if p["event"] not in O:
            continue
        yes = (O[p["event"]] >= p["cat"]) & (O[p["event"]] <= p["cat_hi"])
        win = yes if p["dir"] == 1 else ~yes
        pnl = p["n"] * (win - mk) / nav
        A_by_bucket[bi] += pnl
        gg = gid(p["bucket"], max((evt_meta[p["event"]]["payout"] - t) / 3600, tp["tau_floor_hours"]))
        A_by_group[gg] = A_by_group.get(gg, 0.0) + pnl
    h_macro = np.zeros(len(ctx["macros"]))
    np.add.at(h_macro, ctx["macro_of_bucket"], h_bucket)
    group_w = {gg: tp["T_year_hours"] / np.mean(v) for gg, v in tau_g.items()}
    return csk.solve(R, groups, group_w, A_by_group, h_mkt, np.array([ev_idx[e] for e in C["event"]]), h_evt,
                     np.array([b_idx[b] for b in C["bucket"]]), h_bucket, A_by_bucket, ctx["macro_of_bucket"],
                     h_macro, cash / nav, kelly_cap, part_cap, cfg, spec.opts)


def _forced_reduction(pos, last_mark, nav, cash, t, theta, rk, trades, macro_of):
    """Hard limits (hard_mult x soft caps on event / inner bucket / macro bucket) breached after price
    moves -> sell at the bid down to the soft cap. CVaR is enforced ex ante in the optimiser."""
    if nav <= 0 or not pos:
        return cash
    hard = rk["hard_mult"]
    ev_val, b_val, m_val = {}, {}, {}
    for tk, p in pos.items():
        v = p["n"] * last_mark.get(tk, 0.0)
        ev_val[p["event"]] = ev_val.get(p["event"], 0.0) + v
        b_val[p["bucket"]] = b_val.get(p["bucket"], 0.0) + v
        m_val[macro_of[p["bucket"]]] = m_val.get(macro_of[p["bucket"]], 0.0) + v
    scale_e = {e: rk["u_evt"] * nav / v for e, v in ev_val.items() if v / nav > hard * rk["u_evt"]}
    scale_b = {b: rk["u_bucket"] * nav / v for b, v in b_val.items() if v / nav > hard * rk["u_bucket"]}
    scale_m = {m: rk["U_macro"] * nav / v for m, v in m_val.items() if v / nav > hard * rk["U_macro"]}
    if not (scale_e or scale_b or scale_m):
        return cash
    for tk, p in list(pos.items()):
        s = min(scale_e.get(p["event"], 1.0), scale_b.get(p["bucket"], 1.0), scale_m.get(macro_of[p["bucket"]], 1.0))
        mk = last_mark.get(tk, 0.0)
        if s >= 1 or mk <= 0:
            continue
        sell = math.floor(p["n"] * (1 - s))
        if sell < 1:
            continue
        fe = fee(mk, sell, theta)
        cash += sell * mk - fe
        p["n"] -= sell
        trades.append({"t": t, "ticker": tk, "type": "forced_sell", "dir": p["dir"], "n": sell, "px": mk,
                       "fee": fe, "cash_flow": sell * mk - fe, "event": p["event"], "bucket": p["bucket"]})
        if p["n"] <= 0:
            pos.pop(tk)
    return cash


def _execute(C, f, pos, nav, cash, t, theta, tp, trades, last_mark, mkt_info, pi):
    for j, r in enumerate(C.itertuples()):
        held = pos.get(r.ticker)
        held_frac = held["n"] * last_mark.get(r.ticker, 0.0) / nav if held else 0.0
        target = f[j]
        if target <= max(tp["no_trade_abs"], tp["no_trade_rel"] * (held_frac + target)):
            continue
        dollars = target * nav
        if dollars < tp["min_order_usd"] or not np.isfinite(r.xpx) or r.xpx <= 0 or r.xpx >= 1:
            continue
        px = float(r.xpx)
        per = px + theta * px * (1 - px)
        n = math.floor(dollars / per)
        n = min(n, math.floor(pi * r.vnext))
        if n < 1:
            continue
        fe = fee(px, n, theta)
        cost = n * px + fe
        if cost > cash:
            continue
        cash -= cost
        p = pos.get(r.ticker)
        if p is None:
            st, res, sv, b = mkt_info[r.ticker]
            pos[r.ticker] = {"dir": r.dir, "n": n, "event": r.event, "cat": r.cat, "cat_hi": r.cat_hi, "cost": cost,
                             "settle_ts": st, "result": res, "sv": sv, "bucket": b}
            last_mark[r.ticker] = r.mk  # liquidation value at decision time until the next quote
        else:
            p["n"] += n
            p["cost"] += cost
        trades.append({"t": t, "ticker": r.ticker, "type": "buy", "dir": r.dir, "n": n, "px": px, "fee": fe,
                       "cash_flow": -cost, "q": r.q, "c_dec": r.c, "f": target, "event": r.event,
                       "bucket": r.bucket})
    return cash
