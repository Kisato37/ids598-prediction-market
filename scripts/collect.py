"""Data collection entry point.

    python scripts/collect.py kalshi [--limit N] [--cities NY CHI]
    python scripts/collect.py weather
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pm import kalshi, weather_data  # noqa: E402
from pm.config import load_config  # noqa: E402


def log(msg):
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["kalshi", "weather", "kalshi_nba", "espn_nba", "kalshi_btc", "coinbase_btc",
                                     "kalshi_fomc", "fomc_external"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--cities", nargs="*", default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--rate", type=float, default=4.6)
    ap.add_argument("--exclude", nargs=2, default=None, metavar=("FROM", "TO"),
                    help="skip target dates in [FROM, TO] (fetched on another machine)")
    a = ap.parse_args()
    cfg = load_config()
    if a.what == "kalshi":
        kalshi.collect(cfg, workers=a.workers, rate=a.rate, limit_events=a.limit, cities=a.cities, log=log)
    elif a.what == "weather":
        weather_data.collect(cfg, log=log)
    elif a.what == "kalshi_nba":
        from datetime import date
        kalshi.collect_series("KXNBAGAME", date(2025, 1, 1), date(2026, 11, 30), kalshi.nba_trades_end,
                              workers=a.workers, rate=a.rate, log=log)
    elif a.what == "kalshi_btc":
        from datetime import date
        # daily 17:00 ET "Bitcoin price above/below" events only (the hourly ones live 1 h)
        ex = [date.fromisoformat(x) for x in a.exclude] if a.exclude else None

        def flt(et):
            td = kalshi.event_target_date(et)
            return et.endswith("17") and not (ex and td and ex[0] <= td <= ex[1])
        kalshi.collect_series("KXBTCD", date(2025, 1, 1), date(2026, 11, 30), kalshi.close_trades_end,
                              workers=a.workers, rate=a.rate, log=log, event_filter=flt, skip_zero_volume=True)
    elif a.what == "kalshi_fomc":
        from datetime import date
        from pm import fomc_data
        # every settled scheduled-meeting event; candles and trades only over the 90-day decision window
        kalshi.collect_series("KXFEDDECISION", date(2023, 1, 1), date(2026, 11, 30), kalshi.close_trades_end,
                              workers=a.workers, rate=a.rate, log=log, target_date_fn=fomc_data.event_month,
                              data_start_fn=fomc_data.window_start_ts)
    elif a.what == "fomc_external":
        from pm import fomc_data
        fomc_data.collect(log=log)
    elif a.what == "coinbase_btc":
        from pm import btc_data
        btc_data.collect_coinbase(log=log)
    else:
        from pm import nba_data
        nba_data.collect_espn(log=log)
    log("finished")
