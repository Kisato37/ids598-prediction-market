"""Kalshi public market-data collector (no API key).

Routes every request to the live or historical endpoint using GET /historical/cutoff,
stores one gzipped JSON per event under data/raw/kalshi/<series>/<event>.json.gz, and is
resumable (existing files are skipped).
"""
from __future__ import annotations

import gzip
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone

import httpx

from .config import RAW

BASE = "https://external-api.kalshi.com/trade-api/v2"
MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


class RateLimiter:
    def __init__(self, rate_per_s: float):
        self.interval = 1.0 / rate_per_s
        self.lock = threading.Lock()
        self.next_t = time.monotonic()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next_t)
            self.next_t = t + self.interval
        delay = t - time.monotonic()
        if delay > 0:
            time.sleep(delay)


class CostLimiter:
    """Client-side mirror of Kalshi's public token bucket (response headers x-ratelimit-limit=600,
    x-ratelimit-cost=50 for live/candlestick requests, 10 for /historical/trades; measured refill
    ~250 units/s). Threads acquire `cost` units before each request; the server's remaining-budget
    header pulls the local estimate down when other traffic has used the budget."""

    def __init__(self, refill_per_s: float, cap: float = 550.0):
        self.refill, self.cap = refill_per_s, cap
        self.tokens, self.t = cap, time.monotonic()
        self.lock = threading.Lock()

    def _update(self):
        now = time.monotonic()
        self.tokens = min(self.cap, self.tokens + (now - self.t) * self.refill)
        self.t = now

    def acquire(self, cost: float):
        while True:
            with self.lock:
                self._update()
                if self.tokens >= cost:
                    self.tokens -= cost
                    return
                wait = (cost - self.tokens) / self.refill
            time.sleep(wait)

    def sync(self, remaining):
        if remaining is None:
            return
        with self.lock:
            self._update()
            self.tokens = min(self.tokens, float(remaining))

    def penalize(self, seconds: float):
        with self.lock:
            self._update()
            self.tokens = min(self.tokens, -seconds * self.refill)


def request_cost(path: str) -> float:
    return 10.0 if path.startswith("/historical/trades") else 50.0


class KalshiClient:
    def __init__(self, rate_per_s: float = 4.6):
        """rate_per_s: sustained rate of full-cost (50-unit) requests; cheaper requests go faster."""
        self.http = httpx.Client(timeout=60.0, headers={"User-Agent": "research-backtest/0.1"})
        self.limiter = CostLimiter(50.0 * rate_per_s)
        self.n_requests = 0
        self.n_throttled = 0

    def get(self, path: str, **params):
        params = {k: v for k, v in params.items() if v is not None}
        cost = request_cost(path)
        for attempt in range(10):
            self.limiter.acquire(cost)
            try:
                r = self.http.get(BASE + path, params=params)
            except httpx.HTTPError:
                time.sleep(2 ** min(attempt, 5))
                continue
            self.n_requests += 1
            self.limiter.sync(r.headers.get("x-ratelimit-remaining"))
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return {"_error": r.status_code, "_body": r.text[:500]}
            if r.status_code == 429:
                self.n_throttled += 1
                reset = r.headers.get("x-ratelimit-reset")
                self.limiter.penalize(float(reset) if reset else 1.0)
                continue
            time.sleep(min(60, 2 ** attempt))  # 5xx
        raise RuntimeError(f"failed after retries: {path} {params}")

    def paginate(self, path: str, key: str, **params):
        out, cursor = [], None
        while True:
            d = self.get(path, cursor=cursor, **params)
            if "_error" in d:
                return out
            items = d.get(key) or []
            out.extend(items)
            cursor = d.get("cursor")
            if not cursor or not items:
                return out


def to_ts(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


def event_target_date(event_ticker: str) -> date | None:
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", event_ticker)
    if not m or m.group(2) not in MONTHS:
        return None
    return date(2000 + int(m.group(1)), MONTHS[m.group(2)], int(m.group(3)))


def decision_window_end_ts(target: date, lst_offset_h: int, end_hour_lst: int) -> int:
    """Unix ts of <end_hour_lst>:00 local standard time on the target date."""
    t = datetime(target.year, target.month, target.day, end_hour_lst, tzinfo=timezone.utc)
    return int((t - timedelta(hours=lst_offset_h)).timestamp())


def list_settled_events(client: KalshiClient, series: str) -> list[dict]:
    return client.paginate("/events", "events", series_ticker=series, status="settled", limit=200)


def fetch_event_bundle(client: KalshiClient, series: str, event_ticker: str, cutoff: dict,
                       trades_end_ts: int, skip_zero_volume: bool = False, data_start_ts: int | None = None) -> dict:
    """data_start_ts: optional first timestamp of candles/trades (long-lived markets need only their
    decision window, not the full listing period)."""
    live = client.paginate("/markets", "markets", event_ticker=event_ticker, limit=100)
    hist = client.paginate("/historical/markets", "markets", event_ticker=event_ticker, limit=100)
    markets = {}
    for m in hist:
        markets[m["ticker"]] = {**m, "_source": "historical"}
    for m in live:
        markets[m["ticker"]] = {**m, "_source": "live"}
    trades_cut = to_ts(cutoff["trades_created_ts"])
    bundle = {"event_ticker": event_ticker, "series": series, "cutoff": cutoff,
              "fetched_at": datetime.now(timezone.utc).isoformat(), "markets": [], "candles": {},
              "trades": {}}
    for tk, m in markets.items():
        bundle["markets"].append(m)
        if skip_zero_volume and float(m.get("volume_fp") or m.get("volume") or 0) == 0:
            bundle["candles"][tk], bundle["trades"][tk] = [], []
            continue
        o, c = to_ts(m["open_time"]), to_ts(m["close_time"])
        if data_start_ts is not None:
            o = max(o, int(data_start_ts))
        # 1-minute candles over the full market life (<= 5,000 per request)
        candles, start = [], o
        while start < c:
            end = min(c, start + 4900 * 60)
            if m["_source"] == "historical":
                d = client.get(f"/historical/markets/{tk}/candlesticks", start_ts=start, end_ts=end,
                               period_interval=1)
            else:
                d = client.get(f"/series/{series}/markets/{tk}/candlesticks", start_ts=start,
                               end_ts=end, period_interval=1)
            candles.extend(d.get("candlesticks") or [])
            start = end
        bundle["candles"][tk] = candles
        # trades inside the decision window (+ fill-check buffer)
        t_end = min(trades_end_ts, c)
        trades = []
        if o < trades_cut:
            trades += client.paginate("/historical/trades", "trades", ticker=tk, min_ts=o,
                                      max_ts=min(t_end, trades_cut), limit=1000)
        if t_end >= trades_cut:
            trades += client.paginate("/markets/trades", "trades", ticker=tk,
                                      min_ts=max(o, trades_cut), max_ts=t_end, limit=1000)
        seen, uniq = set(), []
        for t in trades:
            if t["trade_id"] not in seen:
                seen.add(t["trade_id"])
                uniq.append(t)
        bundle["trades"][tk] = uniq
    return bundle


def collect_series(series: str, start: date, end: date, trades_end_fn, workers: int = 6, rate: float = 4.6,
                   log=print, event_filter=None, skip_zero_volume: bool = False, target_date_fn=None,
                   data_start_fn=None) -> None:
    """Generic collector for one series. trades_end_fn(event_ticker, markets) -> unix ts after which
    trade prints are not needed (end of decision window + fill-check buffer). event_filter(event_ticker)
    -> bool restricts which events are fetched (e.g. only the daily 17:00 ET BTC event)."""
    client = KalshiClient(rate)
    cutoff = client.get("/historical/cutoff")
    outdir = RAW / "kalshi" / series
    outdir.mkdir(parents=True, exist_ok=True)
    evs = list_settled_events(client, series)
    with open(outdir / "_events.json", "w") as f:
        json.dump(evs, f)
    jobs = []
    for ev in evs:
        td = (target_date_fn or event_target_date)(ev["event_ticker"])
        path = outdir / f"{ev['event_ticker']}.json.gz"
        if td is None or not (start <= td <= end) or path.exists():
            continue
        if event_filter is not None and not event_filter(ev["event_ticker"]):
            continue
        jobs.append((ev["event_ticker"], path))
    log(f"{series}: cutoff={cutoff} events_to_fetch={len(jobs)}")

    def run(job):
        et, path = job
        live = client.paginate("/markets", "markets", event_ticker=et, limit=100)
        hist = client.paginate("/historical/markets", "markets", event_ticker=et, limit=100)
        t_end = trades_end_fn(et, live or hist)
        d0 = data_start_fn(et, live or hist) if data_start_fn is not None else None
        b = fetch_event_bundle(client, series, et, cutoff, t_end, skip_zero_volume, d0)
        tmp = path.with_suffix(".tmp")
        with gzip.open(tmp, "wt") as f:
            json.dump(b, f)
        tmp.rename(path)
        return et, len(b["markets"]), sum(len(v) for v in b["trades"].values())

    done, t0 = 0, time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(run, j) for j in jobs]
        for fu in as_completed(futs):
            try:
                et, nm, nt = fu.result()
            except Exception as e:
                log(f"ERROR {e}")
                continue
            done += 1
            if done % 10 == 0 or done == len(jobs):
                el = time.time() - t0
                log(f"{done}/{len(jobs)} events, {client.n_requests} requests, {client.n_throttled} throttled, "
                    f"{client.n_requests / max(el, 1):.1f} req/s, last={et} mkts={nm} trades={nt}")


def close_trades_end(event_ticker: str, markets: list[dict]) -> int:
    """Keep prints over the whole market life (decision window ends 1 h before the scheduled close)."""
    return max(to_ts(m["close_time"]) for m in markets)


def nba_trades_end(event_ticker: str, markets: list[dict]) -> int:
    """Tip-off ~= expected_expiration_time - 3h; keep prints until tip-off + 1h (fill-check buffer)."""
    exp = min(to_ts(m["expected_expiration_time"]) for m in markets if m.get("expected_expiration_time"))
    return exp - 2 * 3600


def collect(cfg: dict, workers: int = 6, rate: float = 10.0, limit_events: int | None = None,
            cities: list[str] | None = None, log=print) -> None:
    client = KalshiClient(rate)
    cutoff = client.get("/historical/cutoff")
    start = date.fromisoformat(cfg["dates"]["kalshi_start"])
    end = date.fromisoformat(cfg["dates"]["kalshi_end"])
    end_hour = cfg["decision"]["window_end_lst_hour"]
    buffer_s = (cfg["decision"]["fill_check_minutes"] + 5) * 60
    jobs = []
    for city, cc in cfg["cities"].items():
        if cities and city not in cities:
            continue
        series = cc["series"]
        outdir = RAW / "kalshi" / series
        outdir.mkdir(parents=True, exist_ok=True)
        evs = list_settled_events(client, series)
        with open(outdir / "_events.json", "w") as f:
            json.dump(evs, f)
        for ev in evs:
            td = event_target_date(ev["event_ticker"])
            if td is None or not (start <= td <= end):
                continue
            path = outdir / f"{ev['event_ticker']}.json.gz"
            if path.exists():
                continue
            t_end = decision_window_end_ts(td, cc["lst_offset_h"], end_hour) + buffer_s
            jobs.append((series, ev["event_ticker"], path, t_end))
    jobs.sort(key=lambda j: j[1])
    if limit_events:
        jobs = jobs[:limit_events]
    log(f"cutoff={cutoff} events_to_fetch={len(jobs)}")

    def run(job):
        series, et, path, t_end = job
        b = fetch_event_bundle(client, series, et, cutoff, t_end)
        tmp = path.with_suffix(".tmp")
        with gzip.open(tmp, "wt") as f:
            json.dump(b, f)
        tmp.rename(path)
        return et, len(b["markets"]), sum(len(v) for v in b["trades"].values())

    done = 0
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(run, j) for j in jobs]
        for fu in as_completed(futs):
            try:
                et, nm, nt = fu.result()
            except Exception as e:  # keep going; failed events are retried on the next run
                log(f"ERROR {e}")
                continue
            done += 1
            if done % 50 == 0 or done == len(jobs):
                el = time.time() - t0
                log(f"{done}/{len(jobs)} events, {client.n_requests} requests, "
                    f"{client.n_requests / max(el, 1):.1f} req/s, last={et} mkts={nm} trades={nt}")
