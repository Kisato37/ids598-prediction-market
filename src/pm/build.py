"""Raw JSON/CSV -> clean Parquet tables for the weather slice."""
from __future__ import annotations

import glob
import gzip
import io
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from .config import CLEAN, RAW, unix_s
from .kalshi import event_target_date, to_ts


def _f(x):
    return np.nan if x is None else float(x)


def build_kalshi(cfg: dict) -> dict[str, pd.DataFrame]:
    return build_kalshi_series([(city, cc["series"]) for city, cc in cfg["cities"].items()])


def _num_or_nan(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return np.nan


def build_kalshi_series(series_list: list[tuple[str, str]], files: dict | None = None) -> dict[str, pd.DataFrame]:
    """series_list: [(label, series_ticker)]; label goes into the `city` column (e.g. 'NY' or 'NBA').
    files: optional {series: [paths]} to parse only a subset (batch builds of large series)."""
    mrows, brows, trows = [], [], []
    for city, series in series_list:
        cc = {"series": series}
        paths = files[series] if files and series in files else \
            sorted(glob.glob(str(RAW / "kalshi" / cc["series"] / "*.json.gz")))
        for p in paths:
            b = json.load(gzip.open(p))
            td = event_target_date(b["event_ticker"])
            for m in b["markets"]:
                rules = m.get("rules_primary", "") or ""
                src = "TWC" if "Weather Company" in rules else ("NWS" if "National Weather Service" in rules
                                                               or "Climate Report" in rules else "OTHER")
                res = m.get("result")
                mrows.append(dict(
                    city=city, series=cc["series"], event=b["event_ticker"], target_date=td,
                    ticker=m["ticker"], strike_type=m.get("strike_type"),
                    floor=_f(m.get("floor_strike")), cap=_f(m.get("cap_strike")),
                    open_ts=to_ts(m["open_time"]), close_ts=to_ts(m["close_time"]),
                    settle_ts=to_ts(m["settlement_ts"]) if m.get("settlement_ts") else np.nan,
                    result=1.0 if res == "yes" else (0.0 if res == "no" else np.nan),
                    settlement_value=_f(m.get("settlement_value_dollars")),
                    volume=_f(m["volume_fp"] if m.get("volume_fp") is not None else m.get("volume")), rules_source=src, api_source=m["_source"],
                    expected_exp_ts=to_ts(m["expected_expiration_time"]) if m.get("expected_expiration_time") else np.nan,
                    expiration_value=_num_or_nan(m.get("expiration_value")),  # text label for FOMC events
                    team=m["ticker"].rsplit("-", 1)[-1] if m.get("strike_type") in (None, "structured") else None))
                for c in b["candles"].get(m["ticker"], []):
                    # archive candles use open/close/volume; live candles use *_dollars / *_fp names
                    ya, yb, pr = c.get("yes_ask") or {}, c.get("yes_bid") or {}, c.get("price") or {}
                    g = lambda d, k: d.get(k, d.get(f"{k}_dollars"))  # noqa: E731
                    brows.append((m["ticker"], int(c["end_period_ts"]), _f(g(yb, "open")), _f(g(yb, "close")),
                                  _f(g(ya, "open")), _f(g(ya, "close")), _f(g(pr, "close")),
                                  _f(g(pr, "mean")), _f(c.get("volume", c.get("volume_fp"))),
                                  _f(c.get("open_interest", c.get("open_interest_fp")))))
                for t in b["trades"].get(m["ticker"], []):
                    ts = pd.Timestamp(t["created_time"]).timestamp()
                    sign = 1 if t.get("taker_side") == "yes" else -1
                    trows.append((m["ticker"], ts, float(t["yes_price_dollars"]), float(t["count_fp"]), sign))
    markets = fill_missing_strikes(pd.DataFrame(mrows))
    bars = pd.DataFrame(brows, columns=["ticker", "ts", "bid_o", "bid_c", "ask_o", "ask_c", "px_c", "px_mean",
                                        "volume", "oi"])
    trades = pd.DataFrame(trows, columns=["ticker", "ts", "price", "count", "sign"])
    bars = bars.sort_values(["ticker", "ts"]).reset_index(drop=True)
    trades = trades.sort_values(["ticker", "ts"]).reset_index(drop=True)
    return {"markets": markets, "bars": bars, "trades": trades}


def fill_missing_strikes(m: pd.DataFrame) -> pd.DataFrame:
    """Some archived settled markets (typically the winning one) come back with strike_type/floor/cap
    empty. Infer them from the ticker suffix: B<x> -> between [x-0.5, x+0.5]; T<x> -> the upper tail
    ('greater', floor=x) if x is at/above every other strike in the event, else the lower tail
    ('less', cap=x)."""
    m = m.copy()
    m["strike_inferred"] = False
    for ev, g in m[m["strike_type"].isna()].groupby("event"):
        allg = m[m["event"] == ev]
        others = pd.concat([allg["floor"], allg["cap"]]).dropna()
        for i, tk in zip(g.index, g["ticker"]):
            suf = tk.rsplit("-", 1)[-1]
            try:
                x = float(suf[1:])
            except ValueError:  # non-ladder market (e.g. NBA team code): nothing to infer
                continue
            if suf[0] == "B":
                m.loc[i, ["strike_type", "floor", "cap"]] = ["between", x - 0.5, x + 0.5]
            elif suf[0] == "T":
                known = set(allg["strike_type"].dropna())
                if known and known <= {"greater", "greater_or_equal"}:  # cumulative 'above K' ladder
                    m.loc[i, ["strike_type", "floor", "cap"]] = ["greater", x, np.nan]
                elif len(others) == 0 or x >= others.max():
                    m.loc[i, ["strike_type", "floor", "cap"]] = ["greater", x, np.nan]
                else:
                    m.loc[i, ["strike_type", "floor", "cap"]] = ["less", np.nan, x]
            m.loc[i, "strike_inferred"] = True
    return m


def build_weather(cfg: dict) -> dict[str, pd.DataFrame]:
    cli_rows, nbs_rows, gfs_rows, obs = [], [], [], []
    for city, cc in cfg["cities"].items():
        for p in sorted(glob.glob(str(RAW / "iem" / "cli" / f"{cc['cli']}_*.json.gz"))):
            for r in json.load(gzip.open(p)).get("results", []):
                if isinstance(r.get("high"), (int, float)):
                    cli_rows.append((city, pd.Timestamp(r["valid"]).date(), float(r["high"]), r.get("product")))
        lag = cfg["availability_lag_hours"]
        for model, rows, col in (("NBS", nbs_rows, "txn"), ("GFS", gfs_rows, "n_x")):
            for p in sorted(glob.glob(str(RAW / "iem" / "mos" / model / f"{cc['mos']}_*.csv.gz"))):
                txt = gzip.open(p, "rt").read()
                if not txt.strip() or "runtime" not in txt[:50]:
                    continue
                df = pd.read_csv(io.StringIO(txt))
                if col not in df:
                    continue
                df = df[df[col].notna()].copy()
                ft = pd.to_datetime(df["ftime"], utc=True)
                df = df[ft.dt.hour == 0]  # 00Z verification time == daytime maximum of the previous local day
                if df.empty:
                    continue
                rt = pd.to_datetime(df["runtime"], utc=True)
                out = pd.DataFrame({
                    "city": city,
                    "target_date": (pd.to_datetime(df["ftime"], utc=True) - timedelta(days=1)).dt.date,
                    "runtime": rt, "avail": rt + pd.Timedelta(hours=lag[model]),
                    "fcst": df[col].astype(float)})
                if model == "NBS":
                    out["spread"] = df["xnd"].astype(float) if "xnd" in df else np.nan
                rows.append(out)
        for p in sorted(glob.glob(str(RAW / "iem" / "asos" / f"{cc['asos']}_*.csv.gz"))):
            df = pd.read_csv(p, na_values=["M"])
            df = df[df["tmpf"].notna()]
            obs.append(pd.DataFrame({"city": city, "ts": unix_s(df["valid"]).astype("int64"),
                                     "tmpf": df["tmpf"].astype(float)}))
    cli = pd.DataFrame(cli_rows, columns=["city", "date", "high", "product"]).drop_duplicates(["city", "date"])
    nbs = pd.concat(nbs_rows, ignore_index=True).drop_duplicates(["city", "target_date", "runtime"])
    gfs = pd.concat(gfs_rows, ignore_index=True).drop_duplicates(["city", "target_date", "runtime"])
    obs = pd.concat(obs, ignore_index=True).drop_duplicates(["city", "ts"]).sort_values(["city", "ts"])
    return {"cli": cli, "nbs": nbs, "gfs": gfs, "obs": obs}


def write(tables: dict[str, pd.DataFrame]) -> None:
    CLEAN.mkdir(parents=True, exist_ok=True)
    for k, v in tables.items():
        v.to_parquet(CLEAN / f"{k}.parquet", index=False)


def read(name: str) -> pd.DataFrame:
    return pd.read_parquet(CLEAN / f"{name}.parquet")


def integrity_report(markets: pd.DataFrame, trades: pd.DataFrame, cli: pd.DataFrame | None = None) -> dict:
    """Basic data checks; returns a dict that is written into the slice report."""
    rep = {"n_events": int(markets["event"].nunique()), "n_markets": int(len(markets)),
           "markets_without_result": int(markets["result"].isna().sum()),
           "rules_source_counts": markets.groupby("rules_source")["event"].nunique().to_dict()}
    ev = markets.groupby("event").agg(n=("ticker", "size"), s=("result", "sum"))
    rep["events_not_exactly_one_yes"] = int((ev["s"] != 1).sum())
    rep["markets_per_event"] = ev["n"].value_counts().to_dict()
    if cli is not None and len(cli):
        m = markets.merge(cli.rename(columns={"date": "target_date"}), on=["city", "target_date"], how="inner")
        m["pred"] = [market_yes(st, fl, ca, h) for st, fl, ca, h in zip(m.strike_type, m["floor"], m["cap"], m.high)]
        ok = m[m.result.notna()]
        rep["cli_semantics_agreement"] = float((ok.pred == ok.result).mean())
        rep["cli_semantics_agreement_by_source"] = ok.assign(a=ok.pred == ok.result).groupby("rules_source")["a"].mean().to_dict()
    return rep


def market_yes(strike_type: str, floor: float, cap: float, high: float) -> float:
    """YES condition of a daily-high market given the realised integer high."""
    if strike_type == "greater":
        return float(high > floor)
    if strike_type == "less":
        return float(high < cap)
    if strike_type == "between":
        return float(floor <= high <= cap)
    return np.nan
