"""Fourth inner bucket: FOMC rate decisions (KXFEDDECISION, Economics macro bucket), the long-horizon bucket.

Each scheduled FOMC meeting is one event with five mutually exclusive markets:
C26 (cut > 25 bp), C25 (cut 25 bp), H0 (hold), H25 (hike 25 bp), H26 (hike > 25 bp).

Free external data (no keys):
- FRED daily series (fredgraph.csv): 4-week, 3-month and 6-month T-bill yields and the target rate/range.
  A daily H.15 value for date d is treated as known from the next business day, 21:00 UTC.
- Federal Reserve meeting calendars (fomccalendars.htm, fomchistoricalYYYY.htm): scheduled meeting dates,
  including meetings where the rate was held. The calendar is published about a year ahead.

Private model: ordered logit over the five outcomes on bill-minus-target spreads, horizon, number of
scheduled meetings before the target meeting and the direction of the previous decision; fitted on all
scheduled meetings since 2001-08 and refit monthly (walk-forward, 2-day embargo).
"""
from __future__ import annotations

import re
import time
import urllib.request
from datetime import date

import numpy as np
import pandas as pd

from .config import CLEAN, RAW

FRED_IDS = ["DTB4WK", "DTB3", "DTB6", "DFEDTAR", "DFEDTARU", "DFEDTARL"]
FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
FED_CAL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FED_HIST = "https://www.federalreserve.gov/monetarypolicy/fomchistorical{}.htm"
RAW_FRED, RAW_FED, OUT_DIR = RAW / "fred", RAW / "fed", CLEAN / "fomc"
CATS = ["C26", "C25", "H0", "H25", "H26"]            # natural orientation: tighter policy = higher category
WINDOW_DAYS = 90                                     # decision window: last 90 days before the market close
FEATS = ["s4", "s3", "s6", "s4_next", "n_between", "prev", "log_h"]
MONTHS = {m: i + 1 for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT",
                                          "NOV", "DEC"])}
MONTH_NAMES = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                               "August", "September", "October", "November", "December"])}
UA = {"User-Agent": "Mozilla/5.0 (research backtest)"}


def _unix(x) -> np.ndarray:
    """Unix seconds of tz-aware timestamps, independent of the datetime unit (us in pandas 3)."""
    return np.asarray((pd.DatetimeIndex(x) - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1), dtype=np.int64)


# ---------- collection ----------
def _get(url: str) -> bytes:
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except Exception:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"download failed: {url}")


def collect(log=print, first_year: int = 1994, last_hist_year: int = 2020) -> None:
    RAW_FRED.mkdir(parents=True, exist_ok=True)
    RAW_FED.mkdir(parents=True, exist_ok=True)
    for s in FRED_IDS:
        (RAW_FRED / f"{s}.csv").write_bytes(_get(FRED_URL.format(s)))
        log(f"FRED {s}")
    (RAW_FED / "fomccalendars.htm").write_bytes(_get(FED_CAL))
    for y in range(first_year, last_hist_year + 1):
        p = RAW_FED / f"fomchistorical{y}.htm"
        if not p.exists():
            p.write_bytes(_get(FED_HIST.format(y)))
            time.sleep(0.5)
    log("Fed calendars saved")


def event_month(event_ticker: str) -> date | None:
    """KXFEDDECISION-26JAN / FEDDECISION-24MAR20 -> first day of the meeting month."""
    m = re.search(r"-(\d{2})([A-Z]{3})", event_ticker)
    return date(2000 + int(m.group(1)), MONTHS[m.group(2)], 1) if m and m.group(2) in MONTHS else None


def window_start_ts(event_ticker: str, markets: list[dict]) -> int:
    close = max(pd.Timestamp(m["close_time"]).timestamp() for m in markets)
    return int(close - (WINDOW_DAYS + 1) * 86400)


# ---------- calendar and decisions ----------
def scheduled_meetings() -> pd.DataFrame:
    """Decision dates (last day) of scheduled FOMC meetings, 1994 to the latest published calendar."""
    rows = []
    for p in sorted(RAW_FED.glob("fomchistorical*.htm")):
        y = int(re.search(r"(\d{4})", p.name).group(1))
        for lab in re.findall(r"<h5[^>]*>([^<]*)</h5>", p.read_text(encoding="utf-8", errors="ignore")):
            if "Meeting" not in lab or re.search(r"unscheduled|cancelled|notation|Conference", lab):
                continue
            months = [v for w in re.findall(r"[A-Z][a-z]+", lab) for k, v in MONTH_NAMES.items()
                      if w in (k, k[:3])]                   # "January 30-31" and "Jan/Feb 31-1"
            days = [int(d) for d in re.findall(r"\b(\d{1,2})\b", lab.split("Meeting")[0])]
            if months and days:
                rows.append(date(y, months[-1], days[-1]))
    cal = (RAW_FED / "fomccalendars.htm").read_text(encoding="utf-8", errors="ignore")
    for y, blk in re.findall(r"(\d{4}) FOMC Meetings(.*?)(?=\d{4} FOMC Meetings|$)", cal, re.S):
        for mon, d in re.findall(r"fomc-meeting__month[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^>]*>([^<]+)<",
                                 blk, re.S):
            if "(" in d:
                continue
            mname = mon.split("/")[-1].strip()
            mm = next((v for k, v in MONTH_NAMES.items() if k.startswith(mname[:3])), None)
            days = [int(x) for x in re.findall(r"\d{1,2}", d)]
            if mm and days:
                rows.append(date(int(y), mm, days[-1]))
    out = pd.DataFrame({"meeting": pd.to_datetime(sorted(set(rows)))})
    # two dated entries for one meeting (e.g. 2003-09-15/16): keep the later one
    keep = out["meeting"].diff(-1).abs().fillna(pd.Timedelta(days=99)) > pd.Timedelta(days=2)
    return out[keep].reset_index(drop=True)


def load_fred() -> pd.DataFrame:
    """Daily frame indexed by observation date with bills and the target midpoint (percent)."""
    fr = []
    for s in FRED_IDS:
        d = pd.read_csv(RAW_FRED / f"{s}.csv")
        d.columns = ["date", s]
        d["date"] = pd.to_datetime(d["date"])
        d[s] = pd.to_numeric(d[s], errors="coerce")
        fr.append(d.set_index("date"))
    f = pd.concat(fr, axis=1).sort_index()
    f = f.reindex(pd.date_range(f.index.min(), f.index.max(), freq="D"))
    tgt = f[["DFEDTAR", "DFEDTARU", "DFEDTARL"]].ffill()
    mid = (tgt["DFEDTARU"] + tgt["DFEDTARL"]) / 2
    f["mid"] = mid.where(f.index >= "2008-12-16", tgt["DFEDTAR"])
    f["last_obs"] = f["DFEDTARU"].dropna().index.max()
    return f[["DTB4WK", "DTB3", "DTB6", "mid", "last_obs"]]


def decisions(meet: pd.DataFrame, fred: pd.DataFrame) -> pd.DataFrame:
    """Change in the target midpoint across each scheduled meeting, mapped to the five Kalshi categories."""
    mid = fred["mid"]
    d = meet.copy()
    d["chg"] = [mid.asof(m + pd.Timedelta(days=2)) - mid.asof(m - pd.Timedelta(days=1)) for m in d["meeting"]]
    d["y"] = np.select([d["chg"] <= -0.375, d["chg"] <= -0.125, d["chg"] < 0.125, d["chg"] < 0.375],
                       [0, 1, 2, 3], 4)
    d.loc[d["chg"].isna() | (d["meeting"] + pd.Timedelta(days=2) > fred["last_obs"].iloc[0]), "y"] = -1  # not yet decided
    return d


def availability(fred: pd.DataFrame) -> pd.DataFrame:
    """Each observation becomes usable at the next business day 21:00 UTC (H.15 release lag)."""
    obs = fred.dropna(how="all", subset=["DTB4WK", "DTB3", "DTB6"]).copy()
    obs["avail_ts"] = _unix((obs.index + pd.offsets.BDay(1)).tz_localize("UTC") + pd.Timedelta(hours=21))
    return obs.reset_index(names="obs_date").sort_values("avail_ts")


def features_at(avail: pd.DataFrame, meet: pd.DataFrame, dec: pd.DataFrame, t: np.ndarray, M_ts: np.ndarray) -> pd.DataFrame:
    """Point-in-time features at unix times t for meetings whose decision is at M_ts (unix)."""
    a = avail.reset_index(drop=True)
    idx = np.searchsorted(a["avail_ts"].to_numpy(), t, side="right") - 1
    ok = idx >= 0
    row = a.iloc[np.where(ok, idx, 0)]
    mid = row["mid"].to_numpy(float)
    out = pd.DataFrame({"s4": row["DTB4WK"].to_numpy(float) - mid, "s3": row["DTB3"].to_numpy(float) - mid,
                        "s6": row["DTB6"].to_numpy(float) - mid})
    out.loc[~ok] = np.nan
    # a decision counts as known at 20:00 UTC on the meeting day (after the 2 pm ET statement, summer or winter)
    mts = _unix(meet["meeting"].dt.tz_localize("UTC") + pd.Timedelta(hours=20))
    nb = np.searchsorted(mts, M_ts, side="left") - np.searchsorted(mts, t, side="right")
    out["n_between"] = np.clip(nb, 0, None).astype(float)
    out["s4_next"] = np.where(nb == 0, out["s4"], 0.0)          # 4-week bill speaks to the next meeting only
    dts = _unix(dec["meeting"].dt.tz_localize("UTC") + pd.Timedelta(hours=20))
    k = np.searchsorted(dts, t, side="right") - 1                 # last decision announced before t
    chg = dec["chg"].to_numpy(float)
    out["prev"] = np.where(k >= 0, np.sign(np.round(chg[np.clip(k, 0, None)], 3)), 0.0)
    out["log_h"] = np.log(np.maximum((M_ts - t) / 86400.0, 1 / 24))
    return out


def training_frame(avail, meet, dec, start: str = "2001-08-01", step_h: int = 24) -> pd.DataFrame:
    """One row per (scheduled meeting, decision time) with 1 h <= horizon <= WINDOW_DAYS, daily at 18:00 UTC."""
    rows = []
    for _, r in dec[(dec["meeting"] >= start) & (dec["y"] >= 0)].iterrows():
        M = int((r["meeting"].tz_localize("UTC") + pd.Timedelta(hours=18)).timestamp())
        t = np.arange(M - WINDOW_DAYS * 86400, M - 3600, step_h * 3600)
        f = features_at(avail, meet, dec, t, np.full(len(t), M))
        f["y"], f["meeting"], f["w"] = int(r["y"]), r["meeting"], 1.0 / len(t)
        rows.append(f)
    tr = pd.concat(rows, ignore_index=True)
    return tr.dropna(subset=["s3", "s6"]).fillna({"s4": 0.0, "s4_next": 0.0})


# ---------- ordered logit ----------
def _unpack(th, k):
    beta, c0, inc = th[:k], th[k], np.exp(th[k + 1:])
    return beta, np.concatenate([[c0], c0 + np.cumsum(inc)])


def probs(th: np.ndarray, X: np.ndarray) -> np.ndarray:
    beta, cut = _unpack(th, X.shape[1])
    eta = X @ beta
    cdf = 1 / (1 + np.exp(-(cut[None, :] - eta[:, None])))
    cdf = np.hstack([np.zeros((len(X), 1)), cdf, np.ones((len(X), 1))])
    return np.clip(np.diff(cdf, axis=1), 1e-9, 1)


def fit(tr: pd.DataFrame, l2: float = 1e-2) -> np.ndarray:
    from scipy.optimize import minimize
    X, y, w = tr[FEATS].to_numpy(float), tr["y"].to_numpy(int), tr["w"].to_numpy(float)
    k = X.shape[1]

    def nll(th):
        p = probs(th, X)[np.arange(len(y)), y]
        return -(w * np.log(p)).sum() / w.sum() + l2 * (th[:k] ** 2).sum()
    th0 = np.concatenate([np.zeros(k), [-4.0], np.log([2.0, 4.0, 2.0])])
    return minimize(nll, th0, method="L-BFGS-B").x


def walk_forward(tr: pd.DataFrame, months: list[str], embargo_days: int = 2) -> dict:
    """Refit for each decision month on meetings decided strictly before (month start - embargo)."""
    return {m: fit(tr[tr["meeting"] < pd.Period(m).start_time - pd.Timedelta(days=embargo_days)]) for m in months}


def save(df: pd.DataFrame, name: str) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_DIR / f"{name}.parquet", index=False)


def read(name: str) -> pd.DataFrame:
    return pd.read_parquet(OUT_DIR / f"{name}.parquet")
