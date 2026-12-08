"""Lighthouse share of the KXBTCD daily-17:00 download: target dates 2026-04-01 .. 2026-10-06.

The download was split by date between the Mac and Lighthouse (the Kalshi rate limit is per IP); the Mac
collected the remaining dates with scripts/collect.py --exclude. Run from a copy of the project root
(it imports from ./src). Logs: data/logs/lighthouse/collect*.log."""
import sys
import time
from datetime import date

sys.path.insert(0, "src")
from pm import kalshi  # noqa: E402


def log(m):
    print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)


def flt(et):
    td = kalshi.event_target_date(et)
    return et.endswith("17") and td is not None and date(2026, 4, 1) <= td <= date(2026, 10, 6)


kalshi.collect_series("KXBTCD", date(2025, 1, 1), date(2026, 11, 30), kalshi.close_trades_end, workers=8,
                      rate=4.6, log=log, event_filter=flt, skip_zero_volume=True)
log("finished")
