import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import backtest, csk, features, fomc_data, pricing, risk  # noqa: E402
from pm.config import load_config  # noqa: E402

CFG = load_config()


def _solve1(R, cfg, opt):
    """One candidate, one bucket, one macro bucket, no held positions."""
    S = R.shape[0]
    return csk.solve(R, np.array([0]), {0: 1.0}, {}, np.zeros(1), np.array([0]), np.zeros(1),
                     np.array([0]), np.zeros(1), np.zeros((1, S)), np.array([0]), np.zeros(1),
                     1.0, np.array([1.0]), np.array([1.0]), cfg, opt)


def test_single_bet_kelly_recovered_by_csk():
    """With one candidate, no risk constraints and rho=0, the CSK optimum equals (q-c)/(1-c)."""
    q, c, S = 0.6, 0.5, 40000
    rng = np.random.default_rng(0)
    win = rng.uniform(size=S) < q
    R = (win / c - 1).reshape(-1, 1)
    f = _solve1(R, {**CFG, "risk": {**CFG["risk"], "cash_buffer": 0.0}}, csk.CSKOptions(risk_constraints=False))
    assert abs(f[0] - csk.single_kelly(q, c)) < 0.02


def test_cvar_constraint_binds():
    q, c, S = 0.6, 0.5, 20000
    rng = np.random.default_rng(1)
    R = ((rng.uniform(size=S) < q) / c - 1).reshape(-1, 1)
    cfg = {**CFG, "risk": {**CFG["risk"], "u_mkt": 1, "u_evt": 1, "u_bucket": 1, "U_macro": 1, "gross_G": 1,
                           "hhi_max": 1, "cash_buffer": 0.0}}
    f = _solve1(R, cfg, csk.CSKOptions())
    # a single binary bet loses its whole stake in the tail -> CVaR = f <= min(kappa)
    assert f[0] <= min(cfg["risk"]["cvar_kappa_bucket"], cfg["risk"]["cvar_kappa_port"]) + 1e-3


def test_rho_recovered_from_simulated_pit():
    rng = np.random.default_rng(2)
    rho_true, rows = 0.3, []
    probs = np.array([0.1, 0.2, 0.4, 0.2, 0.1])
    for d in range(600):
        z = rng.standard_normal()
        for city in range(4):
            u = np.sqrt(rho_true) * z + np.sqrt(1 - rho_true) * rng.standard_normal()
            from scipy.stats import norm
            o = int(np.minimum(np.searchsorted(np.cumsum(probs), norm.cdf(u)), 4))
            rows.append({"cluster": d, "u": risk.randomized_pit(probs, o, rng)})
    est = risk.estimate_rho(pd.DataFrame(rows))
    assert abs(est["rho"] - rho_true) < 0.08


def test_feature_time_travel_invariance():
    """Features at t must not change when all data after t is deleted."""
    rng = np.random.default_rng(3)
    bt = np.sort(rng.choice(np.arange(0, 86400, 60), 300, replace=False)).astype(np.int64)
    bars = {"ts": bt, "bid_c": rng.uniform(0.2, 0.4, 300), "ask_c": rng.uniform(0.41, 0.6, 300),
            "bid_o": rng.uniform(0.2, 0.4, 300), "ask_o": rng.uniform(0.41, 0.6, 300)}
    tt = np.sort(rng.uniform(0, 86400, 2000))
    trades = {"ts": tt, "price": rng.uniform(0.3, 0.6, 2000), "count": rng.integers(1, 50, 2000).astype(float),
              "sign": rng.choice([-1, 1], 2000)}
    t = np.arange(3600, 86400, 3600)
    full = features.quote_and_flow(t, bars, trades)
    for k, tk in enumerate(t):
        cut_b = {c: v[bars["ts"] <= tk] for c, v in bars.items()}
        cut_t = {c: v[trades["ts"] <= tk] for c, v in trades.items()}
        part = features.quote_and_flow(np.array([tk]), cut_b, cut_t)
        for name in full:
            a, b = full[name][k], part[name][0]
            assert (np.isnan(a) and np.isnan(b)) or np.isclose(a, b), name


def test_fusion_features_whitelist():
    """Design constraint: model inputs are best-quote/trade features only; no forward-looking columns."""
    assert all(f.startswith("z_") for f in pricing.FUSION_FEATURES)
    assert not any("exec" in f for f in pricing.FUSION_FEATURES)


def test_hhi_limits_concentration_across_macro_buckets():
    """Two equally attractive candidates in different macro buckets: the HHI surrogate forces the
    optimiser to split capital instead of loading one bucket."""
    S = 20000
    rng = np.random.default_rng(4)
    R = np.column_stack([((rng.uniform(size=S) < 0.7) / 0.5 - 1), ((rng.uniform(size=S) < 0.7) / 0.5 - 1)])
    cfg = {**CFG, "risk": {**CFG["risk"], "u_mkt": 1, "u_evt": 1, "u_bucket": 1, "U_macro": 1, "gross_G": 1,
                           "hhi_max": 0.1, "cash_buffer": 0.0}}
    f = csk.solve(R, np.array([0, 1]), {0: 1.0, 1: 1.0}, {}, np.zeros(2), np.array([0, 1]), np.zeros(2),
                  np.array([0, 1]), np.zeros(2), np.zeros((2, S)), np.array([0, 1]), np.zeros(2),
                  1.0, np.array([1.0, 1.0]), np.array([1.0, 1.0]), cfg, csk.CSKOptions(cvar=False))
    assert (f ** 2).sum() <= 0.1 + 1e-4
    assert abs(f[0] - f[1]) < 0.02


def test_tail_mean_equals_cvar_lp():
    """Held-book CVaR used to relax kappa must equal the LP value, or f=0 becomes infeasible."""
    import cvxpy as cp
    x = np.random.default_rng(5).normal(size=1000)
    for alpha in (0.975, 0.99):
        xi = cp.Variable()
        v = cp.Problem(cp.Minimize(xi + cp.sum(cp.pos(x - xi)) / ((1 - alpha) * len(x)))).solve()
        assert abs(v - csk._tail_mean(x, alpha)) < 1e-6


def test_features_ignore_actual_close_time():
    """Settled sports markets report the *actual* close (game length / overtime). Decision-time features
    must depend only on the scheduled close, so two markets differing only in actual close are identical."""
    rng = np.random.default_rng(6)
    open_ts, tip = 1_700_000_000, 1_700_000_000 + 48 * 3600
    bt = np.arange(open_ts + 60, tip, 60, dtype=np.int64)
    n = len(bt)
    mk_rows, bar_rows, tr_rows = [], [], []
    tt = np.sort(rng.uniform(open_ts, tip, 500))
    for tk, actual_close in (("A", tip + 2.3 * 3600), ("B", tip + 4.9 * 3600)):
        mk_rows.append({"ticker": tk, "event": f"E{tk}", "city": "NBA", "target_date": "2023-11-16",
                        "strike_type": None, "floor": np.nan, "cap": np.nan, "open_ts": open_ts,
                        "close_ts": int(actual_close), "sched_close_ts": tip + 3 * 3600, "settle_ts": actual_close,
                        "result": 1.0, "settlement_value": 1.0, "rules_source": "x"})
        bar_rows.append(pd.DataFrame({"ticker": tk, "ts": bt, "bid_c": np.full(n, 0.40), "ask_c": np.full(n, 0.42),
                                      "bid_o": np.full(n, 0.40), "ask_o": np.full(n, 0.42)}))
        tr_rows.append(pd.DataFrame({"ticker": tk, "ts": tt, "price": np.full(500, 0.41),
                                     "count": np.full(500, 10.0), "sign": np.where(np.arange(500) % 2, 1, -1)}))
    snap = features.build_snapshots(pd.DataFrame(mk_rows), pd.concat(bar_rows), pd.concat(tr_rows), CFG,
                                    include_exec=False, window_end={"EA": tip, "EB": tip})
    a = snap[(snap.ticker == "A") & snap.in_window].reset_index(drop=True)
    b = snap[(snap.ticker == "B") & snap.in_window].reset_index(drop=True)
    assert len(a) == len(b) > 0
    for c in features.FEATURES + ["tau_close_h"]:
        assert np.allclose(a[c].to_numpy(float), b[c].to_numpy(float), equal_nan=True), c


def test_ladder_event_distribution_and_payoffs():
    """'Above K' ladder: markets are survival probabilities P(O >= j). The event distribution must
    reproduce them (after isotonic repair of a non-monotone input), and simulated payoffs on the
    category interval [cat, cat_hi] must match each market's probability."""
    q = np.array([0.9, 0.7, 0.72, 0.3, 0.05])       # non-monotone at j=3
    cat, hi, n_cat = np.arange(1, 6), np.full(5, 5), 6
    pr = risk.event_distribution(cat, hi, q, n_cat)
    assert pr is not None and abs(pr.sum() - 1) < 1e-12 and (pr >= 0).all()
    surv = 1 - np.concatenate([[0], np.cumsum(pr)])[:-1]          # P(O >= c), c = 0..5
    assert np.allclose(surv[[1, 2, 3, 4, 5]], [0.9, 0.71, 0.71, 0.3, 0.05])
    O = risk.simulate_outcomes({"e": pr}, {"e": "c"}, 0.0, 200000, np.random.default_rng(7))["e"]
    for j in range(5):
        assert abs(((O >= cat[j]) & (O <= hi[j])).mean() - surv[j + 1]) < 0.01
    assert risk.realized_category(cat, hi, [1, 1, 1, 0, 0]) == 3
    assert risk.realized_category(cat, hi, [1, 0, 1, 0, 0]) is None      # inconsistent ladder
    assert risk.realized_category(cat, hi, [0, 0, 0, 0, 0]) == 0
    # partition events keep their old behaviour
    assert np.allclose(risk.event_distribution([0, 1, 2], [0, 1, 2], [0.2, 0.3, 0.5], 3), [0.2, 0.3, 0.5])


def test_coherent_ladder_is_monotone():
    df = pd.DataFrame({"event": ["E"] * 4 + ["F"] * 2, "t": [1] * 6, "floor": [100, 200, 300, 400, 1, 2],
                       "x": [0.8, 0.5, 0.6, 0.1, 0.4, 0.6],
                       "event_is_ladder": [True] * 4 + [False] * 2})
    out = pricing.coherent_ladder(df, "x")
    assert (np.diff(out[:4].to_numpy()) <= 1e-12).all()
    assert np.allclose(out[4:].to_numpy(), [0.4, 0.6])                      # non-ladder rows untouched


def test_positions_open_at_end_of_data_are_settled():
    """A position bought at the last snapshot settles after it. The backtest must still pay it out, so the
    final NAV equals cash and equals bankroll + sum of cash flows (no mark-to-bid residue)."""
    pos = {"A": {"n": 10.0, "dir": 1, "settle_ts": 500.0, "result": 1.0, "sv": np.nan, "bucket": "btc"},
           "B": {"n": 4.0, "dir": -1, "settle_ts": 700.0, "result": 1.0, "sv": np.nan, "bucket": "btc"},
           "C": {"n": 2.0, "dir": 1, "settle_ts": np.inf, "result": np.nan, "sv": np.nan, "bucket": "btc"}}
    trades = [{"t": 100, "cash_flow": -8.0}]
    nav_log = []
    cash = backtest._settle_remaining(pos, 92.0, trades, nav_log, {"A": 0.9, "B": 0.2, "C": 0.5}, ["btc"])
    assert cash == 102.0 and list(pos) == ["C"]                      # A pays 10, B (NO on a YES) pays 0
    assert [r["t"] for r in nav_log] == [500.0, 700.0]
    assert nav_log[-1]["nav"] == 102.0 + 2 * 0.5                       # unsettled C stays marked
    assert 92.0 + 8.0 + sum(t["cash_flow"] for t in trades) == cash


def test_fomc_features_are_point_in_time():
    """A FRED value for day d is usable only from the next business day 21:00 UTC, and a meeting's decision
    counts as the previous move only after 20:00 UTC on the meeting day."""
    idx = pd.to_datetime(["2026-01-08", "2026-01-09"])            # Thursday, Friday
    fred = pd.DataFrame({"DTB4WK": [3.5, 3.9], "DTB3": [3.6, 4.0], "DTB6": [3.7, 4.1], "mid": [3.625, 3.625]},
                        index=idx)
    av = fomc_data.availability(fred)
    meet = pd.DataFrame({"meeting": pd.to_datetime(["2026-01-12", "2026-03-18"])})
    dec = meet.assign(chg=[-0.25, np.nan], y=[1, -1])
    ts = lambda s: int(pd.Timestamp(s, tz="UTC").timestamp())  # noqa: E731
    M = ts("2026-03-18 18:55")
    t = np.array([ts(x) for x in ["2026-01-09 20:59", "2026-01-09 21:00", "2026-01-12 19:59", "2026-01-12 20:00",
                                  "2026-01-12 21:00"]])
    f = fomc_data.features_at(av, meet, dec, t, np.full(len(t), M))
    assert np.isnan(f["s4"].iloc[0])                               # Thursday's value is out only at Fri 21:00
    assert np.isclose(f["s4"].iloc[1], 3.5 - 3.625)                # Thursday's value from Fri 21:00
    assert np.isclose(f["s4"].iloc[3], 3.5 - 3.625)                # Friday's value not out before Mon 21:00
    assert np.isclose(f["s4"].iloc[4], 3.9 - 3.625)
    assert f["prev"].iloc[2] == 0 and f["prev"].iloc[3] == -1      # the Jan-12 cut is known from 20:00 UTC
    assert f["n_between"].iloc[2] == 1 and f["n_between"].iloc[3] == 0
