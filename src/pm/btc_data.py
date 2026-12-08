"""Third inner bucket: BTC daily 17:00 ET above/below (KXBTCD). External data = Coinbase Exchange public
5-minute BTC-USD candles (no key). Kalshi settles on CF Benchmarks BRTI (60-s average before 17:00 ET);
the Coinbase print is a free proxy with small basis risk (measured in the build integrity report)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import numpy as np
import pandas as pd

from .config import CLEAN, RAW

CB_URL = "https://api.exchange.coinbase.com/products/BTC-USD/candles"
GRAN = 300                     # 5-minute candles
RAW_DIR = RAW / "coinbase"
OUT_DIR = CLEAN / "btc"


def collect_coinbase(start: str = "2022-01-01", end: str = "2026-12-02", log=print, pause: float = 0.35) -> None:
    """Sequential, polite download of 5-min candles; one parquet per month (resumable)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    months = pd.period_range(start, end, freq="M")
    with httpx.Client(headers={"User-Agent": "research-backtest/0.1"}, timeout=30) as cli:
        for p in months:
            path = RAW_DIR / f"BTC-USD_5m_{p}.parquet"
            if path.exists():
                continue
            t0 = p.start_time.tz_localize("UTC")
            t1 = min((p + 1).start_time.tz_localize("UTC"), pd.Timestamp(end, tz="UTC"))
            rows, cur = [], t0
            while cur < t1:
                nxt = min(cur + timedelta(seconds=GRAN * 300), t1)
                for attempt in range(8):
                    r = cli.get(CB_URL, params={"granularity": GRAN, "start": cur.isoformat(), "end": nxt.isoformat()})
                    if r.status_code == 200:
                        break
                    time.sleep(2 ** attempt)
                r.raise_for_status()
                rows += r.json()
                cur = nxt
                time.sleep(pause)
            df = pd.DataFrame(rows, columns=["ts", "low", "high", "open", "close", "volume"])
            df = df.drop_duplicates("ts").sort_values("ts")
            df = df[(df.ts >= t0.timestamp()) & (df.ts < t1.timestamp())]
            df.to_parquet(path, index=False)
            log(f"coinbase {p}: {len(df)} candles")


# ---------------------------------------------------------------- price grid and point-in-time features
def load_grid() -> pd.DataFrame:
    """Regular 5-minute grid keyed by candle END time (a candle [s, s+300) is known at s+300).
    Missing candles (no trades / outages) carry the last close forward and are flagged."""
    fs = sorted(RAW_DIR.glob("BTC-USD_5m_*.parquet"))
    df = pd.concat([pd.read_parquet(f) for f in fs]).drop_duplicates("ts").sort_values("ts")
    end = df["ts"].to_numpy(np.int64) + GRAN
    grid = np.arange(end[0], end[-1] + GRAN, GRAN, dtype=np.int64)
    close = pd.Series(df["close"].to_numpy(float), index=end).reindex(grid)
    g = pd.DataFrame({"end_ts": grid, "close": close.ffill().to_numpy(), "missing": close.isna().to_numpy()})
    r = np.diff(np.log(g["close"].to_numpy()), prepend=np.nan)
    g["r2"] = np.nan_to_num(r) ** 2
    g["csum_r2"] = np.cumsum(g["r2"].to_numpy())
    return g


WINDOWS = {"rv1h": 12, "rv24h": 288, "rv7d": 2016}   # in 5-minute steps
FEATS = ["log_rv1h", "log_rv24h", "log_rv7d", "log_h", "log_h2", "weekend"]


def features_at(g: pd.DataFrame, t: np.ndarray, T: np.ndarray) -> pd.DataFrame:
    """Spot = close of the last candle that ended at or before t; realized variances per 5-minute step
    over windows ending at t (data with end_ts <= t only); horizon h = T - t in hours."""
    ends = g["end_ts"].to_numpy()
    idx = np.searchsorted(ends, t, side="right") - 1
    cs = g["csum_r2"].to_numpy()
    out = {"spot": g["close"].to_numpy()[np.clip(idx, 0, None)]}
    for k, w in WINDOWS.items():
        lo = np.clip(idx - w, 0, None)
        out[k] = (cs[np.clip(idx, 0, None)] - cs[lo]) / w
    f = pd.DataFrame(out)
    f.loc[idx < WINDOWS["rv7d"], ["spot"] + list(WINDOWS)] = np.nan  # not enough history
    h = (np.asarray(T) - np.asarray(t)) / 3600.0
    floor = 1e-8
    for k in WINDOWS:
        f[f"log_{k}"] = np.log(np.maximum(f[k], floor))
    f["log_h"] = np.log(h)
    f["log_h2"] = f["log_h"] ** 2
    dow = pd.to_datetime(np.asarray(t), unit="s", utc=True).tz_convert("America/New_York").dayofweek
    f["weekend"] = (np.asarray(dow) >= 5).astype(float)
    f["h"] = h
    return f


def price_at(g: pd.DataFrame, T: np.ndarray) -> np.ndarray:
    """Coinbase proxy for the settlement print: close of the 5-minute candle ending at T."""
    ends = g["end_ts"].to_numpy()
    idx = np.searchsorted(ends, T, side="right") - 1
    return g["close"].to_numpy()[idx]


def settle_times(start: str, end: str) -> np.ndarray:
    """Daily 17:00 America/New_York settlement instants (unix s)."""
    d = pd.date_range(start, end, freq="D")
    loc = pd.DatetimeIndex([pd.Timestamp(x.date()) + pd.Timedelta(hours=17) for x in d]).tz_localize("America/New_York")
    return ((loc - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).to_numpy(np.int64)


def training_frame(g: pd.DataFrame, start: str = "2022-01-10", end: str = "2026-12-01") -> pd.DataFrame:
    """One row per (settlement day, decision hour h = 1..24 before 17:00 ET): features at t, target
    y = log(S_T / S_t) from the Coinbase proxy. Uses only Coinbase data."""
    T = settle_times(start, end)
    T = T[T + GRAN <= g["end_ts"].iloc[-1]]
    hs = np.arange(1, 25)
    TT = np.repeat(T, len(hs))
    tt = TT - np.tile(hs, len(T)) * 3600
    f = features_at(g, tt, TT)
    f["t"], f["T"] = tt, TT
    f["y"] = np.log(price_at(g, TT) / f["spot"])
    f["settle_date"] = pd.to_datetime(TT, unit="s", utc=True).tz_convert("America/New_York").date
    return f.dropna(subset=FEATS + ["y"]).reset_index(drop=True)


# ---------------------------------------------------------------- Student-t scale model
def _nll(theta, X, y):
    from scipy.special import gammaln
    beta, nu = theta[:-1], 2.0 + np.exp(theta[-1])
    ls = X @ beta
    z = y / np.exp(ls)
    ll = gammaln((nu + 1) / 2) - gammaln(nu / 2) - 0.5 * np.log(nu * np.pi) - ls - (nu + 1) / 2 * np.log1p(z * z / nu)
    return -ll.mean()


def design(f: pd.DataFrame) -> np.ndarray:
    return np.column_stack([np.ones(len(f)), f[FEATS].to_numpy(float)])


def fit(tr: pd.DataFrame) -> np.ndarray:
    """log sigma = X beta (horizon-total scale of log(S_T/S_t)); nu = 2 + exp(theta_nu). MLE."""
    from scipy.optimize import minimize
    X, y = design(tr), tr["y"].to_numpy(float)
    th0 = np.zeros(X.shape[1] + 1)
    th0[0], th0[2], th0[4], th0[-1] = 0.5 * np.log(12.0), 0.5, 0.5, np.log(3.0)  # sqrt(12*h*rv) start
    return minimize(_nll, th0, args=(X, y), method="L-BFGS-B").x


def predictive(theta: np.ndarray, f: pd.DataFrame):
    return np.exp(design(f) @ theta[:-1]), 2.0 + np.exp(theta[-1])


def prob_above(theta: np.ndarray, f: pd.DataFrame, K: np.ndarray) -> np.ndarray:
    from scipy.stats import t as student_t
    sig, nu = predictive(theta, f)
    return student_t.sf(np.log(np.asarray(K, float) / f["spot"].to_numpy(float)) / sig, nu)


def walk_forward(tr: pd.DataFrame, months: list[str], embargo_days: int = 2) -> dict:
    """Refit monthly on settlement days strictly before (month start - embargo)."""
    out = {}
    sd = pd.to_datetime(tr["settle_date"])
    for m in months:
        cut = pd.Period(m).start_time - pd.Timedelta(days=embargo_days)
        out[m] = fit(tr[sd < cut])
    return out


def save(df: pd.DataFrame, name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)


def read(name: str) -> pd.DataFrame:
    return pd.read_parquet(OUT_DIR / f"{name}.parquet")
