"""Free weather data from the Iowa Environmental Mesonet (IEM).

- NWS daily climate report (CLI) highs: /json/cli.py            (training truth)
- Model Output Statistics archive: /cgi-bin/request/mos.py      (NBM text "NBS", GFS MOS)
- ASOS observations: /cgi-bin/request/asos.py                   (intraday max-so-far)

IEM throttles aggressive clients, so requests are strictly sequential with a pause.
"""
from __future__ import annotations

import gzip
import time
from datetime import date

import httpx

from .config import RAW

IEM = "https://mesonet.agron.iastate.edu"


def _get(http: httpx.Client, url: str, params: dict, pause: float = 3.0) -> str:
    for attempt in range(8):
        time.sleep(pause)
        try:
            r = http.get(url, params=params, timeout=180)
        except httpx.HTTPError:
            time.sleep(10 * (attempt + 1))
            continue
        if r.status_code == 200 and "Too many requests" not in r.text[:200]:
            return r.text
        time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"IEM failed: {url} {params}")


def _save(path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt") as f:
        f.write(text)
    tmp.rename(path)


def month_starts(start: date, end: date):
    y, m = start.year, start.month
    while date(y, m, 1) <= end:
        yield date(y, m, 1)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def collect(cfg: dict, log=print) -> None:
    http = httpx.Client(headers={"User-Agent": "research-backtest/0.1"})
    start = date.fromisoformat(cfg["dates"]["emos_train_start"])
    end = date.fromisoformat(cfg["dates"]["kalshi_end"])
    out = RAW / "iem"
    for city, cc in cfg["cities"].items():
        # CLI daily highs (one request per station-year)
        for y in range(start.year, end.year + 1):
            p = out / "cli" / f"{cc['cli']}_{y}.json.gz"
            if not p.exists():
                _save(p, _get(http, f"{IEM}/json/cli.py", {"station": cc["cli"], "year": y}))
        # ASOS temperatures (one request per station-year, Kalshi window only)
        k0 = date.fromisoformat(cfg["dates"]["kalshi_start"])
        for y in range(k0.year - 1, end.year + 1):
            p = out / "asos" / f"{cc['asos']}_{y}.csv.gz"
            if p.exists():
                continue
            params = [("station", cc["asos"]), ("data", "tmpf"), ("year1", y), ("month1", 1),
                      ("day1", 1), ("year2", y + 1), ("month2", 1), ("day2", 1),
                      ("tz", "Etc/UTC"), ("format", "onlycomma"), ("latlon", "no"),
                      ("missing", "M"), ("trace", "T"), ("report_type", 3), ("report_type", 4)]
            _save(p, _get(http, f"{IEM}/cgi-bin/request/asos.py", params))
        # MOS archives (monthly chunks)
        for model in ("NBS", "GFS"):
            for ms in month_starts(start, end):
                me = date(ms.year + (ms.month == 12), 1 if ms.month == 12 else ms.month + 1, 1)
                p = out / "mos" / model / f"{cc['mos']}_{ms:%Y%m}.csv.gz"
                if p.exists():
                    continue
                txt = _get(http, f"{IEM}/cgi-bin/request/mos.py",
                           {"station": cc["mos"], "model": model, "sts": f"{ms}T00:00Z",
                            "ets": f"{me}T00:00Z", "format": "csv"})
                _save(p, txt)
            log(f"{city} {model} done")
        log(f"{city} complete")
