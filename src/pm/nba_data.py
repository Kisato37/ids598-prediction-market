"""NBA inner bucket: ESPN public scoreboard (free, no key) -> games, point-in-time Elo and
schedule features, and a walk-forward logistic model for P(home team wins)."""
from __future__ import annotations

import gzip
import json
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from .config import CLEAN, RAW

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard"
ET = ZoneInfo("America/New_York")
# ESPN abbreviation -> Kalshi ticker code (verified by join coverage in build_games)
ESPN_TO_KALSHI = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}
GAME_LEN_S = int(2.5 * 3600)  # result treated as known 2.5 h after tip-off


def collect_espn(start: date = date(2018, 9, 25), end: date = date(2026, 12, 5), pause: float = 0.25, log=print):
    out = RAW / "espn_nba"
    out.mkdir(parents=True, exist_ok=True)
    http = httpx.Client(timeout=30, headers={"User-Agent": "research-backtest/0.1"})
    d, n = start, 0
    while d <= end:
        p = out / f"{d:%Y%m%d}.json.gz"
        if not p.exists():
            for attempt in range(6):
                try:
                    r = http.get(ESPN, params={"dates": f"{d:%Y%m%d}"})
                    if r.status_code == 200:
                        with gzip.open(p, "wt") as f:
                            f.write(r.text)
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(5 * (attempt + 1))
            time.sleep(pause)
            n += 1
            if n % 200 == 0:
                log(f"espn {d} ({n} requests)")
        d += timedelta(days=1)


def build_games() -> pd.DataFrame:
    rows = []
    for p in sorted((RAW / "espn_nba").glob("*.json.gz")):
        for e in json.load(gzip.open(p)).get("events", []):
            c = e["competitions"][0]
            if c["status"]["type"]["name"] != "STATUS_FINAL":
                continue
            st = e.get("season", {}).get("type")
            if st not in (2, 3, 5):  # regular season, postseason, play-in
                continue
            tm = {x["homeAway"]: x for x in c["competitors"]}
            start = pd.Timestamp(e["date"]).tz_convert("UTC")
            rows.append({
                "game_id": e["id"], "start_ts": int(start.timestamp()),
                "date_et": start.tz_convert(ET).date(), "season": e["season"]["year"], "season_type": st,
                "neutral": bool(c.get("neutralSite", False)),
                "home": ESPN_TO_KALSHI.get(tm["home"]["team"]["abbreviation"], tm["home"]["team"]["abbreviation"]),
                "away": ESPN_TO_KALSHI.get(tm["away"]["team"]["abbreviation"], tm["away"]["team"]["abbreviation"]),
                "home_pts": float(tm["home"]["score"]), "away_pts": float(tm["away"]["score"])})
    g = pd.DataFrame(rows).drop_duplicates("game_id").sort_values("start_ts").reset_index(drop=True)
    g["home_win"] = (g["home_pts"] > g["away_pts"]).astype(float)
    return g


# ---------------- point-in-time Elo (538-style) ----------------
K, HCA, CARRY, MEAN = 20.0, 100.0, 0.75, 1505.0


def elo_timeline(g: pd.DataFrame) -> pd.DataFrame:
    """Rows (team, ts, elo, pd_sum, n_games, season): team state valid from ts on. Pre-season
    regression rows are dated 1 day before the team's first game of a season."""
    elo, last_season, pdsum, ngames = {}, {}, {}, {}
    out = []
    for r in g.itertuples():
        for tm in (r.home, r.away):
            if last_season.get(tm) != r.season:
                elo[tm] = CARRY * elo.get(tm, 1500.0) + (1 - CARRY) * MEAN if tm in elo else 1500.0
                last_season[tm], pdsum[tm], ngames[tm] = r.season, 0.0, 0
                out.append((tm, r.start_ts - 86400, elo[tm], 0.0, 0, r.season))
        hca = 0.0 if r.neutral else HCA
        diff = elo[r.home] + hca - elo[r.away]
        exp_h = 1 / (1 + 10 ** (-diff / 400))
        mov = abs(r.home_pts - r.away_pts)
        win_diff = diff if r.home_win == 1 else -diff
        mult = ((mov + 3) ** 0.8) / (7.5 + 0.006 * win_diff)
        delta = K * mult * (r.home_win - exp_h)
        elo[r.home] += delta
        elo[r.away] -= delta
        pdsum[r.home] += r.home_pts - r.away_pts
        pdsum[r.away] += r.away_pts - r.home_pts
        ngames[r.home] += 1
        ngames[r.away] += 1
        t_known = r.start_ts + GAME_LEN_S
        for tm in (r.home, r.away):
            out.append((tm, t_known, elo[tm], pdsum[tm], ngames[tm], r.season))
    return pd.DataFrame(out, columns=["team", "ts", "elo", "pd_sum", "n_games", "season"]).sort_values(["team", "ts"])


def state_asof(tl: pd.DataFrame, team: np.ndarray, t: np.ndarray) -> pd.DataFrame:
    """Team Elo / season point-diff per game as known at time t."""
    out = np.full((len(t), 3), np.nan)
    for tm, idx in pd.Series(range(len(team))).groupby(team).groups.items():
        x = tl[tl.team == tm]
        if x.empty:
            continue
        j = np.searchsorted(x["ts"].to_numpy(), t[idx], side="right") - 1
        ok = j >= 0
        jj = np.where(ok, j, 0)
        vals = np.column_stack([x["elo"].to_numpy()[jj], x["pd_sum"].to_numpy()[jj], x["n_games"].to_numpy()[jj]])
        vals[~ok] = np.nan
        out[np.asarray(idx)] = vals
    return pd.DataFrame(out, columns=["elo", "pd_sum", "n_games"])


def rest_days(g: pd.DataFrame) -> pd.DataFrame:
    """Days since each team's previous scheduled game (schedule is public in advance)."""
    rows = []
    for side in ("home", "away"):
        rows.append(g[["game_id", "start_ts", side]].rename(columns={side: "team"}).assign(side=side))
    s = pd.concat(rows).sort_values(["team", "start_ts"])
    s["rest"] = s.groupby("team")["start_ts"].diff() / 86400
    s["rest"] = s["rest"].fillna(7).clip(upper=7)
    r = s.pivot_table(index="game_id", columns="side", values="rest")
    return r.rename(columns={"home": "rest_h", "away": "rest_a"}).reset_index()


def features_at(g: pd.DataFrame, tl: pd.DataFrame, game_ids: np.ndarray, t: np.ndarray) -> pd.DataFrame:
    gg = g.set_index("game_id").loc[game_ids].reset_index()
    h = state_asof(tl, gg["home"].to_numpy(), t)
    a = state_asof(tl, gg["away"].to_numpy(), t)
    f = pd.DataFrame({"game_id": game_ids, "t": t})
    f["elo_diff"] = (h["elo"] - a["elo"] + np.where(gg["neutral"], 0.0, HCA)) / 100.0
    f["pd_diff"] = (h["pd_sum"] / h["n_games"].clip(lower=1) - a["pd_sum"] / a["n_games"].clip(lower=1)) / 10.0
    f["rest_diff"] = (gg["rest_h"] - gg["rest_a"]).clip(-3, 3).to_numpy()
    f["b2b_h"] = (gg["rest_h"] <= 1.01).astype(float).to_numpy()
    f["b2b_a"] = (gg["rest_a"] <= 1.01).astype(float).to_numpy()
    f["playoff"] = (gg["season_type"] != 2).astype(float).to_numpy()
    return f


FEATS = ["elo_diff", "pd_diff", "rest_diff", "b2b_h", "b2b_a", "playoff"]


def fit_logit(X: np.ndarray, y: np.ndarray, l2: float = 1e-3) -> np.ndarray:
    Xb = np.column_stack([np.ones(len(X)), X])

    def f(b):
        p = 1 / (1 + np.exp(-(Xb @ b)))
        return -np.mean(y * np.log(np.clip(p, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-9, 1))) + l2 * (b[1:] ** 2).sum()
    return minimize(f, np.zeros(Xb.shape[1]), method="L-BFGS-B").x


def predict(b: np.ndarray, X: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-(np.column_stack([np.ones(len(X)), X]) @ b)))


def training_frame(g: pd.DataFrame, tl: pd.DataFrame) -> pd.DataFrame:
    """One row per game with features as of tip-off."""
    f = features_at(g, tl, g["game_id"].to_numpy(), g["start_ts"].to_numpy() - 60)
    return f.merge(g[["game_id", "start_ts", "date_et", "home_win"]], on="game_id")


def walk_forward(train: pd.DataFrame, months: list[str], start: str = "2018-11-01") -> dict:
    params = {}
    for m in months:
        cut = pd.Period(m).start_time - pd.Timedelta(days=1)
        d = pd.to_datetime(train["date_et"])
        tr = train[(d >= start) & (d < cut)].dropna(subset=FEATS)
        params[m] = fit_logit(tr[FEATS].to_numpy(), tr["home_win"].to_numpy())
    return params


def save(df: pd.DataFrame, name: str):
    (CLEAN / "nba").mkdir(parents=True, exist_ok=True)
    df.to_parquet(CLEAN / "nba" / f"{name}.parquet", index=False)


def read(name: str) -> pd.DataFrame:
    return pd.read_parquet(CLEAN / "nba" / f"{name}.parquet")
