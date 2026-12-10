# A Three-Dimensional Constrained Simultaneous Kelly Framework for Heterogeneous Prediction Markets — Evidence from Kalshi

**IDS 598 Final Project — Research & Implementation Plan (v1.0, 2026-12-06)**

> **Scope snapshot (confirmed with the project owner on 2026-12-06)**
> - Venue and primary data: Kalshi official Trade API v2 (minute candlesticks, trade-by-trade prints, Series → Event → Market hierarchy).
> - Macro buckets (5): Sports, Weather, Economics, Financials, Politics. Inner buckets (10) are listed in §2.1.3.
> - Simulated starting bankroll: **$100,000** (plus a capacity curve from $10k to $1M).
> - External data budget: **free sources only**. Predexon is used on its free tier, and only for validation.
> - Timeline: **5–8 weeks**. The core plan is 6 weeks plus up to 2 weeks of buffer (§6).
> - Design constraint: every feature of the core model must be computable from **best bid/ask plus trade prints** over the full sample. No feature may depend on multi-level depth.
>
> Every assumption and judgment call that goes beyond the original concept note is listed in **Appendix A (Decision & Assumption Log)**.

---

## 0. Current Phase — Vertical Slice (v1.1, 2026-12-06)

**Scope reduction (owner request):** before building ten inner buckets, run **one inner bucket end to end** through every stage of the framework:

```
data → features → private model → fusion → factor/ρ → ERR/λ → CSK → treasury backtest → evaluation
```

**Slice bucket: US city daily highs** (`KXHIGHNY`, `KXHIGHCHI`, `KXHIGHMIA`, `KXHIGHAUS`). Why this bucket:
- Longest Kalshi history of the candidates.
- A recurring daily event with a 6-market ladder, which exercises coherence and the event-level copula.
- Free external data that needs no API key: IEM daily climate reports, archived NBM/GFS model forecasts, station observations.
- The four cities on the same date form a natural factor cluster for estimating ρ.

**Slice-specific simplifications.** Each one reverts in the full plan:

| Item | Full plan | Slice |
|---|---|---|
| Kalshi window | Series start → 2026-11 | Target dates 2025-01-01 → 2026-11-30 (liquid period) |
| Decision grid | 15 min | 60 min |
| Decision window | Open → close | Open → 12:00 local standard time on the target day |
| Trades collected | Open → window end + 60 min | Same (≈ 1 request per market for 1-min bars; trades paginated) |
| Participation cap | Predexon-calibrated | Fixed 5% of trailing-60-min volume ex ante; ex-post fill ≤ 5% of next-60-min prints |
| Scenarios | S = 2,000 | S = 1,000 |
| Macro constraints | 5 macro buckets | One macro bucket (HHI/caps are present in code but trivially slack or bucket-bound) |
| ERR shrinkage | Toward the macro bucket | Lower confidence bound only (no sibling buckets) |
| Thresholds | Tuned on validation | Config defaults (no tuning, to avoid overfitting a single bucket) |
| Baselines/ablations | Full list | S1, S2, S3 (independent ½-Kelly on model / calibrated market / constant blend), S5, A4, A7, A8 |

**Slice splits:**
- EMOS trains on CLI + forecasts from 2022-01, refit monthly (walk-forward).
- Market calibration and fusion are forward-chaining monthly from 2025-03.
- Validation (ρ, ERR → λ): 2025-07 → 2026-02.
- Test: 2026-03 → 2026-11.

**Code:** `src/pm/` (collectors, build, features, emos, pricing, risk, csk, backtest, evaluate); `scripts/run_slice.py` (stages); `tests/test_core.py` (Kelly recovery, CVaR binding, ρ recovery, time-travel invariance, feature whitelist). Outputs go to `reports/slice_weather/`.

**Data findings from the slice so far:**
- Archived settled markets can lose `strike_type`/`floor`/`cap` (typically the winning market). These are inferred from the ticker (`B<x>` → range [x−0.5, x+0.5]; `T<x>` → upper or lower tail by position in the ladder).
- Contract semantics were validated against the NWS daily highs (100% agreement on the sample checked).
- The weather settlement source switched from NWS CLI to The Weather Company in 2026; `rules_source` is recorded per market.

### 0.1 Slice results (run 2026-12-06; full output in `reports/slice_weather/SUMMARY.md`)

**Data.**
- 2,796 events and 16,776 markets (4 cities × 699 target dates), with 1-minute bars and in-window trade prints.
- Contract semantics agree with NWS daily highs on 99.99% of markets (TWC-settled: 99.92%).
- One settlement was delayed 155 hours (target date 2026-11-13). Capital stays locked until it settles, which shows up as a NAV dip.

**Micro (RQ1).**
- **Private model:** EMOS MAE is 1.91°F vs 1.94°F for raw NBM. On its own, EMOS is far worse than the market (test log loss 0.391 vs 0.320).
- **Fusion and calibration:** both beat the market mid significantly but by little:

  | Forecast | Test Δ log loss vs mid | t (date-clustered) |
  |---|---|---|
  | EB fusion | −0.0028 | −5.0 |
  | Calibrated market | −0.0029 | −3.4 |
- **Fusion signs:**
  - wider spread → more model weight;
  - more volume → less model weight;
  - OFI⊥ has the expected positive sign but is tiny;
  - Amihud has no effect.

**Macro (RQ2).**
- ρ = 0.017 (SE 0.025) from 972 events in 243 date clusters. Cross-city joint-tail dependence is negligible in this bucket.
- Caps, HHI and CVaR **never bind** at $100k. The participation cap binds first, keeping average exposure at about 1.4% of NAV.

**Temporal (RQ3).**
- Validation ERR = 0.094 (SE 0.186) on 8,826 triggered trades. The 80% lower confidence bound is below 0, so **λ = 0**: the frozen system does not trade in test (0% return).
- On triggered trades the posterior overstates the win rate by about 2 points, and the realized win rate ≈ fill cost. This is the winner's curse.
- Naive alternatives all lose in test (annualized log growth / max drawdown):

  | Strategy | Log growth | Max drawdown |
  |---|---|---|
  | S1, EMOS + independent ½ Kelly | −22.3% | −20.1% |
  | S2, calibrated market + ½ Kelly | −5.4% | −8.1% |
  | S3, constant blend | −7.7% | −11.3% |
  | Full CSK with λ forced to 0.5 (diagnostic) | −8.6% | −11.5% |

**Diagnostic ablations** (base: λ forced to 0.5):
- Removing the risk constraints or the annualization changes nothing: both are non-binding.
- ρ×2 is slightly worse.
- The strict fill rule is slightly worse.
- π = 25% raises exposure to 6.5% of NAV, and log growth falls to −51%.

**Conclusion.** The slice runs end to end. In this bucket the edge is consumed by fees, spread and the winner's curse. The temporal dimension's ERR gate correctly keeps the system out of the market, while every naive variant loses money.

### 0.2 Implementation decisions added during the slice

- Bucket choice (weather); Kalshi window 2025-01 → 2026-11; hourly grid; decision window ends at 12:00 LST.
- Forecast availability lags: NBM text +2 h, GFS MOS +5 h after run time.
- Intraday lower bound on the high: L = round(max ASOS °F so far) − 1 (conservative).
- Participation reference volume = max(trailing-60-min volume, average hourly volume since open), at π = 5%. The ex-post fill check uses max(next-60-min prints, average hourly volume); the strict variant uses next-60-min prints only. The no-trade absolute threshold was lowered to $5, because participation-capped orders are small.
- EB fallback: when the market quote is unusable, the event distribution uses the model probability (weight on the model → 1). Trading still requires a valid quote.
- Fusion L2 = 1e-2 and edge thresholds at config defaults, with no tuning.
- ρ uses the 06:00 LST snapshot of the target day with date clusters. ρ is marked unidentified when clusters have no replication.
- Forced reduction enforces exposure hard caps only; CVaR is enforced ex ante. CVaR and caps cap *new* buying when existing holdings already exceed them, instead of making the program infeasible.
- Because λ = 0 makes the protocol's ablations trivial, they were re-run on a clearly labelled diagnostic base with λ = 0.5.
- Data bugs fixed:
  - archived markets missing strike fields (inferred from the ticker);
  - Parquet timestamps in µs vs ns (unit-safe conversion);
  - live vs archive candle schema (`close_dollars`/`volume_fp` vs `close`/`volume`), now covered by a quote-coverage-by-source integrity check.

### 0.3 Second inner bucket — NBA game winners (v1.2, 2026-12-06)

**Why NBA (`KXNBAGAME`).**
- It sits in a different macro bucket (Sports), so the cross-bucket machinery is exercised for the first time: HHI, macro caps, per-bucket λ/ρ and duration annualization across buckets.
- It is liquid, with tens of thousands of contracts per game.
- Its life cycle differs from weather. Markets open about 2–6 days before tip-off and resolve about 3 h after.
- Free public schedule and results data exist.

**Data.**
- **Kalshi:** 1,818 events and 3,636 markets (one YES market per team), target dates 2025-04-15 → 2026-11-30. 2,896 markets come from the historical archive and 740 from the live endpoints.
- **ESPN public scoreboard** (`site.api.espn.com`, one request per date, since range queries return 400): schedule, scheduled tip time and final scores for 10,575 games, 2018-09 → 2026-12. Only final regular-season, postseason and play-in games are kept.
- **Join:** Kalshi event ↔ ESPN game by ET date + team pair, with team codes mapped (GS→GSW, NO→NOP, NY→NYK, SA→SAS, UTAH→UTA, WSH→WAS).
  - 93.7% of events join. The 114 that don't are 110 preseason games (excluded by design) and 4 January-2026 games that were most likely postponed (excluded).
  - Kalshi result vs ESPN winner: 100% agreement.

**Private model (free data only).**
- A 538-style Elo: K = 20, home advantage 100 Elo points, 75% season carry-over toward 1505, margin-of-victory multiplier.
- Logistic model on Elo difference, season point-differential difference, rest-day difference, back-to-back flags for each side, and a playoff flag. Refit monthly, walk-forward, training from 2018-11.
- **Point-in-time:** a game's result counts as known 2.5 h after its scheduled tip. The state used at decision time t includes only games known by t.
- **Excluded inputs:**
  - injuries and lineups: no free point-in-time source;
  - sportsbook lines: not free, and ESPN's embedded odds carry no timestamp.
- **Out-of-sample** (2022-10 → 2026-11, 5,594 games): log loss 0.616 vs 0.687 for the home-win base rate; accuracy 65.9%.

**Decision window and timing.**
- Decisions run from market open to the ESPN scheduled tip.
- Trades are collected until Kalshi `expected_expiration_time` − 2 h, which is about 1 h after tip.
- **Look-ahead leak found and fixed:** for archived NBA markets `close_time` is the *actual* close, 2.2–5.1 h after tip depending on game length and overtime.
  - It previously fed τ, `z_logtau`, the calibration's horizon term and the payout time used for duration annualization.
  - All of these now use a **scheduled close = tip + 3 h**, matching Kalshi's `expected_expiration_time` convention.
  - Weather close times are on a fixed schedule and are unaffected.
  - Regression test: `test_features_ignore_actual_close_time`.

**Risk and temporal wiring.**
- The event distribution is ordered away = 0, home = 1.
- ρ uses the snapshot 2 h before the last in-window time, with clusters = game date.
- λ is set per bucket from the ERR lower confidence bound. There is no macro shrinkage, because each macro bucket holds one inner bucket.
- Payout lag is per bucket: the median of settlement minus scheduled close, over pre-validation data.
- The backtest horizon is extended to the test end + 8 days so late settlements resolve.

**Engineering fixes.**
- Parallel backtests run with one BLAS thread per process, cutting 25–29 min per run to minutes.
- The CVaR relaxation for an over-cap held book now uses the exact discrete CVaR, equal to the LP value. Before this, 9 of 169 solves were infeasible from an off-by-one tail count; the solve failure rate is now 0.

#### 0.3.1 Two-bucket results (rerun after the leak fix, 2026-12-07; full output in `reports/multi/SUMMARY.md`)

Same splits as the slice: validation 2025-07 → 2026-02, test 2026-03 → 2026-11, $100k, mark-to-bid NAV. Pre-fix outputs are archived in `reports/multi_prefix_leak/`. The leak fix moved every number only in the third or fourth decimal place. *These two-bucket numbers predate the end-of-data settlement fix (D-B11). In the three-bucket rerun that fix moved weather P&L by at most $0.5k; the current numbers are in §0.4.1.*

**Micro (RQ1) — NBA.** On its own the Elo model is good, but the market is better and no market-side layer beats the raw mid:

| NBA forecast | Validation log loss | Test log loss | Test Δ vs mid (t, date-clustered) |
|---|---|---|---|
| Market mid | 0.620 | 0.548 | — |
| Calibrated market (P1) | 0.623 | 0.552 | +0.0023 (2.2) |
| Elo model (P2) | 0.631 | 0.570 | +0.0099 (1.1) |
| Constant blend (P3) | 0.623 | 0.553 | +0.0015 (0.7) |
| EB fusion (P4) | 0.623 | 0.553 | +0.0017 (0.7) |

- **P1 hurts in NBA.** The calibration slope fitted on the short early history (2025 playoffs plus the first half of 2025-26) is 0.73–0.86, which shrinks a market that is essentially calibrated toward 50%. As history accumulates the slope approaches 1 (0.98 by 2026-10). This is small-sample noise, not a bug.
- **Fusion weight on the model** is about 0.2–0.4 (intercept −0.68). In training it partly undoes the P1 shrinkage; out of sample it adds nothing.
- **Fusion signs** match weather: wider spread → more model weight, more volume → less.

**Macro (RQ2).**
- ρ_NBA = 0.00 (SE 0.007; 894 events in 122 game-date clusters) and ρ_weather = 0.00 (SE 0.005). Neither bucket shows joint-tail dependence, so the ρ = 0 ablation (A4) is identical to the base by construction.
- In the diagnostic λ = 0.5 run the **risk constraints bind in NBA**: removing them (S5) almost doubles the NBA loss, from −$46k to −$89k. The binding limits are the per-market and per-event caps plus CVaR. Because NBA liquidity does not limit size, these caps are the effective limit there.
- HHI and the bucket/macro caps still do not bind: average exposure is 2.4% of NAV in weather and 0.7% in NBA, with peak NBA exposure at 6.7%. The true HHI when invested is about 0.80, because weather positions are held longer.

**Temporal (RQ3).**
- Validation ERR at λ = 1:

  | Bucket | ERR (SE) | Triggered trades | Realized vs predicted per $ | Hit rate | λ |
  |---|---|---|---|---|---|
  | NBA | −0.92 (0.53) | 5,626 | −10.9% vs +11.8% | 28.5% | 0 |
  | Weather | 0.09 (0.17) | 9,370 | +0.6% vs +7.0% | 76.1% | 0 |

  Both LCBs are ≤ 0, so **λ = 0 in both buckets** and the frozen system S\* again does not trade in test.
- Where NBA loses: buys at ≤ $0.10 (model ≈ 0.12) won 2.2% of the time, and buys at $0.10–0.20 won 10.5%. When Elo disagrees most with the market, the market usually knows about missing players. This is adverse selection, and the ERR gate exists to catch it.
- Payout lag after the scheduled close: NBA −0.02 h, weather 8.1 h.

**Test backtests** (annualized log growth / max drawdown / P&L by bucket):

| Run | Log growth | MDD | P&L weather | P&L NBA |
|---|---|---|---|---|
| S\* (frozen, λ = 0) | 0 | 0 | 0 | 0 |
| S1 Elo/EMOS + independent ½ Kelly | −14.26 | −100% | −$1.4k | −$98.6k |
| S2 calibrated market + ½ Kelly | −1.57 | −72% | −$4.9k | −$64.9k |
| S3 constant blend + ½ Kelly | −6.34 | −99.5% | −$5.0k | −$94.4k |
| D1 (CSK, λ forced to 0.5) | −0.97 | −61% | −$5.8k | −$46.4k |

**Diagnostic ablations on D1** (log growth; NBA P&L):

| Ablation | Log growth | NBA P&L |
|---|---|---|
| S5 no risk constraints | −3.99 | −$88.9k |
| A4 ρ = 0 | identical (ρ̂ = 0) | — |
| A5 no HHI | −0.97 | — |
| A6 no bucket caps | −0.97 | — |
| A7 no annualization | −0.94 | −$45.1k |
| Weather only (LOBO) | −0.08 | — |
| NBA only (LOBO) | −0.82 | −$46.3k |
| R1 strict fill | −0.91 | — |
| R2 π = 25% | −1.13 | weather −$18.4k |

- Annualization slightly *hurts*: it up-weights short-duration NBA bets, which carry the most negative edge.
- In the combined book the weather loss is a little smaller than in weather-only (−$5.8k vs −$6.3k), because NBA competes for capital.
- The solve failure rate is 0 in every run.

**Conclusion.**
- With a second, structurally different bucket the full pipeline still runs end to end.
- Free-data domain models do not beat Kalshi's prices in either bucket. In NBA, whose depth does not cap size, naive Kelly variants lose 65–99% of the bankroll.
- Two layers carry the protection:
  - the temporal ERR gate (λ = 0) keeps the system out;
  - the macro hard caps (u_mkt, u_evt, CVaR) halve the damage when the gate is forced open.
- Cross-bucket constraints (HHI, macro caps, ρ) remain slack at $100k with two buckets. Showing them bind needs more buckets, a larger bankroll, or a bucket with real edge.

### 0.4 Third inner bucket — BTC daily 17:00 ET above/below (v1.3, 2026-12-07)

**Why BTC (`KXBTCD`, daily 17:00 ET event only).**
- It belongs to a third macro bucket (Financials), so all three macro caps and the HHI surrogate are now active.
- The sample is large: 698 daily events, 2025-01-01 → 2026-11-30, seven days a week.
- It is very liquid: about 0.15M contracts per event in 2025 and 2–3M in 2026.
- It has a free, key-less, timestamped external source (Coinbase Exchange public candles).
- It introduces a **new event structure**, the cumulative ladder (every market is "BRTI at 17:00 ET > K").

**Alternatives rejected.**
- **CPI:** 65 events, too few to identify ρ or ERR.
- **S&P 500 ranges:** a few hundred trades per bucket, and free intraday index history exists only through unofficial `yfinance` from 2024-12.
- **BTC hourly events:** each lives 1 hour, finer than the hourly decision grid.
- **Deribit DVOL:** offshore derivatives venue; not used, to keep the sources free and US-accessible.

**Kalshi data.**
- Events whose ticker ends in `17`. Each has 40 strikes $500 apart, later 80 strikes $250 apart, and every strike opens at the same time.
- Friday events are weekly contracts that open seven days early.
- **Rate limit (measured):** the public API is a token bucket — 600 units, 50 per live or candlestick request, 10 per historical-trades page, refill ≈ 250 units/s.
  - The earlier collectors ran at 10 requests/s and were silently throttled about 40% of the time; they still completed, with exponential back-off.
  - The client now paces by request cost, syncs with `x-ratelimit-remaining` and logs 429s.
  - Collection was split by date between this Mac and the Lighthouse server, since the limit is per IP.
- **Markets with zero lifetime volume are not downloaded.** No fill is possible for them under the fill model, so their posterior is the model probability — exactly what an invalid quote produces. They are kept as quote-less rows so every ladder stays complete.

**External data.** Coinbase BTC-USD 5-minute candles, 2022-01 → 2026-12, with no gaps.
- Spot at t = close of the last candle ending ≤ t.
- Settlement proxy = close of the candle ending at 17:00 ET.
- Kalshi settles on CF Benchmarks BRTI (60-second average). Its basis to the proxy is measured in the build integrity report.

**Private model.**
- The predictive distribution of log(S_T/S_t) is Student-t with fitted ν.
- log σ = β·[1, log RV₁ₕ, log RV₂₄ₕ, log RV₇d, log h, (log h)², weekend], with realized variances from 5-minute returns ending at t.
- It is fit by maximum likelihood on every settlement day since 2022-01 at h = 1…24 h, refit monthly (walk-forward, 2-day embargo).
- P(YES) = 1 − F_ν(log(K/S_t)/σ).
- **Walk-forward out-of-sample results (2023–2026):**
  - 80% interval coverage 0.78–0.83 and 95% coverage 0.945–0.961 by year;
  - log score better than a Gaussian at trailing 24-h volatility in every year;
  - ν rises from 2.6 to 3.1 (heavy tails); weekends are less volatile.

**Decision window.** Settlement − 24 h → settlement − 1 h, the horizon range the model is trained on. For weekly Friday events, only the last 24 h are traded.

**Ladder generalization (code).**
- Each market pays on a category interval [cat, cat_hi]. Partition events (weather ranges, NBA teams) have cat = cat_hi.
- A ladder with ascending strikes K₁…Kₙ has categories O = #{j : S_T > K_j} ∈ {0…n}, and market j pays on [j, n].
- The event distribution comes from the market survival probabilities after an isotonic (non-increasing) projection. The same projection gives ladder coherence for every probability column.
- Tests: `test_ladder_event_distribution_and_payoffs`, `test_coherent_ladder_is_monotone`.

**Risk wiring.**
- Orientation = higher price.
- ρ snapshot 6 h before settlement; clusters = ISO week (one event per day, so date clusters would be singletons).
- Only one BTC event is open for decisions at any time.

#### 0.4.1 Three-bucket results (2026-12-07; full output in `reports/multi_three_bucket/SUMMARY.md`)

Same splits as before: validation 2025-07 → 2026-02, test 2026-03 → 2026-11, $100k, mark-to-bid NAV. The two-bucket outputs are archived in `reports/multi_two_bucket/`. The first three-bucket run, made before the end-of-data settlement fix (D-B11), is in `reports/multi_three_bucket_unsettled_end/`; the fix moved weather P&L by at most $0.5k and BTC-only P&L from −$2.0k to +$3.2k. In every run, final NAV now equals bankroll plus the sum of cash flows, with no open positions.

**Data integrity (BTC).**
- 698 events and 37,945 markets; every event closes at 17:00 ET, and every ladder's results are monotone in strike.
- Coinbase-implied outcomes agree with Kalshi's results for 99.9% of markets, and for 93.5% of the 632 markets within 0.2% of the strike.
- BRTI − Coinbase basis at 17:00 ET: median +0.28 bp, SD 3.6 bp.

**Micro (RQ1) — BTC: the first bucket where a market-side layer beats the mid.**

| BTC forecast | Validation log loss | Test log loss | Test Δ vs mid (t, date-clustered) |
|---|---|---|---|
| Market mid (P0) | 0.2822 | 0.1938 | — |
| Calibrated market (P1) | 0.2772 | 0.1884 | −0.0064 (−3.8) |
| Volatility model (P2) | 0.2799 | 0.1921 | −0.0000 (−0.0) |
| Constant blend (P3) | 0.2754 | 0.1874 | −0.0066 (−5.4) |
| EB fusion (P4) | 0.2754 | 0.1874 | −0.0067 (−5.3) |

- The free volatility model alone ties the mid.
- Almost all of the gain comes from recalibrating the market, i.e. correcting a **favorite–longshot bias**. In validation + test snapshots:
  - mids of 0.043 and 0.079 resolved YES 2.4% and 5.5% of the time;
  - mids near 0.98 resolved YES 98.8% of the time.
- The model also overstates the extreme tails (0.018 → 0.9%), but less than the market does.
- Weather and NBA predictive results are unchanged from §0.3.1.

**Macro (RQ2).**
- ρ_BTC = 0.00 (SE 0.011; 243 events in 35 ISO-week clusters), ρ_weather = 0.00 (SE 0.013), ρ_NBA = 0.013 (SE 0.015).
- The NBA estimate moved from 0.00 only because the randomized-PIT draws share one random stream across buckets, so adding BTC shifted them. Both values are within one SE of 0. *Reproducibility note: per-bucket PIT seeds would make each bucket's ρ̂ independent of the bucket set.*
- In the diagnostic λ = 0.5 run (D1):
  - the per-event cap binds in BTC: peak BTC exposure is 8.0% of NAV = 2 × u_evt, because the next day's event opens one hour before the current one settles;
  - removing all risk constraints (S5) raises peak BTC exposure to 97% and peak NBA exposure to 37%, and log growth falls from −0.96 to −3.30;
  - HHI (A5) and bucket caps (A6) still barely matter (log growth −0.94 and −0.92);
  - true HHI when invested is 0.53, down from 0.80 with two buckets.
- A4 (ρ = 0) differs from D1 (−0.88 vs −0.96), because ρ̂_NBA is no longer exactly 0. The $4k NBA difference comes from a ρ of 0.013, which shows how path-dependent the losing NBA book is. It is not evidence of a ρ effect.

**Temporal (RQ3).**
- Validation ERR at λ = 1:

  | Bucket | ERR (SE) | Triggered trades | Realized vs predicted per $ (unit stake) | Hit rate | λ |
  |---|---|---|---|---|---|
  | BTC | −0.03 (0.68) | 3,566 | −0.1% vs +2.6% | 84.0% | 0 |
  | NBA | −0.94 (0.52) | 5,623 | −11.2% vs +11.9% | 28.5% | 0 |
  | Weather | 0.11 (0.17) | 9,356 | +0.7% vs +7.0% | 76.2% | 0 |

  All three LCBs are ≤ 0, so **λ = 0 everywhere** and the frozen S\* does not trade in test.
- **Why BTC's predictive edge does not pass the gate.**
  - The optimizer mostly buys favorites at $0.70–0.95, i.e. it sells the overpriced longshots.
  - Dollar-weighted, the BTC book made money after fees: +$4.0k on $174k bought in validation (+2.3%), and +$4.1k on $704k in test D1 (+0.6%).
  - The pre-registered ERR is a per-trade unit-stake average. The few cheap longshot buys (≤ $0.10, where the posterior still overstated the tail) all lost (0/41 in validation, 0/100 in test), and each counts −100%.
  - The ERR ratio is also very noisy, because predicted per-dollar edges are only ~2.5%.
  - Changing the ERR weighting or the BTC price floor now would be fitted to results already seen in test. It is therefore **not** applied here; it is recorded as a candidate rule for a fresh holdout (live data after 2026-11).
- Payout lag after the scheduled close: BTC 0.06 h, NBA −0.02 h, weather 8.1 h.

**Test backtests** (annualized log growth / max drawdown / P&L by bucket):

| Run | Log growth | MDD | Weather | NBA | BTC |
|---|---|---|---|---|---|
| S\* (frozen, λ = 0) | 0 | 0 | 0 | 0 | 0 |
| S1 model only + independent ½ Kelly | −13.94 | −100% | −$1.9k | −$95.3k | −$2.8k |
| S2 calibrated market + ½ Kelly | −1.35 | −70% | −$4.3k | −$65.8k | +$6.1k |
| S3 constant blend + ½ Kelly | −7.30 | −99.8% | −$4.6k | −$97.0k | +$2.0k |
| D1 (CSK, λ forced to 0.5) | −0.96 | −62% | −$8.0k | −$47.6k | +$4.0k |

**Diagnostic ablations on D1:**

| Ablation | Log growth | MDD | Notes |
|---|---|---|---|
| S5 no risk constraints | −3.30 | −94% | NBA −$97.3k, BTC +$13.3k |
| A4 ρ = 0 | −0.88 | −60% | path effect, see above |
| A5 no HHI | −0.94 | −62% | — |
| A6 no bucket caps | −0.92 | −61% | — |
| A7 no annualization | −0.95 | −62% | — |
| Weather only (LOBO) | −0.08 | −11% | −$5.9k |
| NBA only (LOBO) | −0.80 | −52% | −$45.1k |
| **BTC only (LOBO)** | **+0.04** | −16% | +$3.2k after $15.1k fees; Sharpe 0.22 (not significant) |
| R1 strict fill | −0.88 | −59% | — |
| R2 π = 25% | −1.38 | −72% | BTC turns to −$4.5k, weather −$15.6k |

- BTC is the only bucket whose diagnostic book is profitable after costs. The profit is small and statistically indistinguishable from zero, and it flips negative (−$4.5k) when the participation cap is raised to 25% (R2); the cause of that sign flip has not been diagnosed.
- The solve failure rate is 0 in every run.

**Conclusion.**
- A third, structurally different event type (a cumulative ladder) now runs end to end, and all three macro caps are active.
- BTC shows that a **market-side calibration** can beat Kalshi's mid out of sample (t ≈ −5), even though the free domain model only ties it. The edge is a favorite–longshot correction. Dollar-weighted and net of fees and spread, it realized only +2.3% (validation) and +0.6% (test D1) per dollar, against about 2.5% predicted.
- The pre-registered unit-stake ERR gate keeps the system out of all three buckets. This is conservative and costs nothing here, since the BTC diagnostic profit is not significant. NBA remains the bucket where the gate and the hard caps prevent large losses.
- Cross-bucket constraints (HHI, bucket caps, ρ) are still slack at $100k. The binding protections are the per-market/per-event caps and CVaR.

### 0.5 Fourth inner bucket — FOMC rate decisions, the long-horizon bucket (v1.4, 2026-12-08)

**Why FOMC (`KXFEDDECISION`).**
- The owner asked for a long-horizon bucket and chose FOMC (O6). It is the fourth macro bucket (Economics).
- The other three buckets settle within a day. FOMC markets are listed 26–394 days before the meeting (median 49), so this is the first bucket where the duration annualization of §3.3.2 can matter.
- Each meeting is one **partition event** with five markets: cut > 25 bp (C26), cut 25 bp (C25), hold (H0), hike 25 bp (H25), hike > 25 bp (H26).

**Kalshi data.**
- 29 meetings, 2023-05-03 → 2026-10-28, and 135 markets. Every market closes about 5 minutes before the 2 pm ET statement.
- Only the last 91 days before close are downloaded. Decisions are made from close − 90 d to close − 1 h.
- Six 2023–2024 events have only 3–4 markets (no "> 25 bp" options yet). They are used to train calibration and fusion, but are never traded, because the event is not a full partition.
- Integrity: exactly one YES per event; every meeting is in the Fed calendar; Kalshi results agree with FRED-derived decisions for 29/29 meetings; in-window quote coverage 99.99%.
- Outcomes: 20 holds, 5 cuts of 25 bp, 3 hikes of 25 bp, 1 cut > 25 bp.
- Fees: `quadratic_with_maker_fees`, multiplier 1, no fee changes (checked 2026-12-08). The backtest only takes, so θ = 0.07 applies unchanged.

**External data (free, key-less).**
- FRED: 4-week, 3-month and 6-month T-bill yields (`DTB4WK`, `DTB3`, `DTB6`) and the target rate/range (`DFEDTAR`, `DFEDTARU`, `DFEDTARL`).
- Federal Reserve meeting calendars (current page and 1994–2020 historical pages). Only scheduled meetings are kept.
- A FRED value for day d counts as available at 21:00 UTC on the next business day.

**Private model.**
- An ordered logit over the five categories. Features at time t:
  - T-bill yields minus the current target midpoint (s4, s3, s6);
  - s4 again, only when no meeting lies between t and the target meeting (s4_next);
  - the number of meetings in between;
  - the sign of the last announced decision (prev);
  - log horizon.
- The label is the change in the target midpoint from the day before the meeting to two days after.
- Training: 202 scheduled meetings since 2001-08, one row per day within 90 days of each meeting, each meeting weighted equally. Walk-forward refit by month with a 2-day embargo.
- Out of sample (150 meetings, 2008 onward): log loss 0.70 vs 1.03 for the base rate (0.53 vs 0.78 excluding 2022); the most likely category is right 77% of the time.

**Look-ahead rule for long-lived markets.** Fits are indexed by the month of the decision time t, not by the meeting month. A market traded in March for a June meeting therefore uses a model, calibration and fusion trained only on meetings settled before March.

**Risk wiring.**
- Orientation = tighter policy (higher category).
- ρ snapshot 24 h before close; clusters = events. With only 7 validation-period events, ρ is not identified and falls back to 0.
- Payout lag after the scheduled close: 2.4 h.

#### 0.5.1 Four-bucket results (2026-12-08; full output in `reports/multi/SUMMARY.md`)

Same splits as before: validation 2025-07 → 2026-02 (5 FOMC meetings), test 2026-03 → 2026-11 (6 meetings). The three-bucket outputs are archived in `reports/multi_three_bucket/`. In every run, final NAV equals bankroll plus the sum of cash flows, and the solve failure rate is 0.

**Micro (RQ1) — FOMC.**

| FOMC forecast | Validation log loss | Test log loss | Test Δ vs mid (t, date-clustered) |
|---|---|---|---|
| Market mid (P0) | 0.1607 | 0.1454 | — |
| Calibrated market (P1) | 0.0903 | 0.1179 | −0.0299 (−1.3) |
| Rate model (P2) | 0.6450 | 0.2311 | +0.0798 (+1.7) |
| Constant blend (P3) | 0.1631 | 0.1184 | −0.0294 (−1.3) |
| EB fusion (P4) | 0.1541 | 0.1209 | −0.0271 (−1.1) |

- As in the other buckets, the free model alone is much worse than the mid. The gain comes from recalibrating the market.
- Only 5 and 6 independent meetings drive these numbers. The date-clustered t-statistics treat days as independent and so overstate significance; the test improvement is not significant.
- Weather, NBA and BTC predictive results are unchanged.

**Macro (RQ2).**
- In D1, FOMC exposure averages 4.1% of NAV and peaks at 9.6%. In the FOMC-only run, each event ends with a cost basis of $2.5k–4.8k, close to the per-event cap u_evt = 4% (hard limit 6%). The per-event cap is what limits FOMC; the 15% bucket cap and the 30% macro cap do not bind.
- A5 (no HHI) and A6 (no bucket caps) change log growth by less than 0.03. True HHI when invested falls to 0.39 (0.53 with three buckets).
- ρ̂ moved for the two buckets that come after FOMC in the processing order: weather 0.000 → 0.012 (SE 0.013 → 0.022) and NBA 0.013 → 0.005. The data for those buckets did not change. The randomized-PIT draws share one random stream, and inserting FOMC shifted the draws for NBA and weather (§0.4.1). The per-bucket seeds deferred in O5 were **not** added before this run. All values stay within one SE of 0, but the weather-only and NBA-only LOBO results move with them (below).

**Temporal (RQ3) — the long-horizon question.**
- Validation ERR at λ = 1:

  | Bucket | ERR (SE) | Triggered trades | Realized vs predicted per $ (unit stake) | Hit rate | λ |
  |---|---|---|---|---|---|
  | FOMC | −1.45 (0.89) | 137 | −13.4% vs +9.3% | 72.3% | 0 |
  | BTC | −0.01 (0.64) | 3,493 | −0.0% vs +2.6% | 84.1% | 0 |
  | NBA | −0.99 (0.53) | 5,590 | −11.7% vs +11.8% | 28.1% | 0 |
  | Weather | 0.11 (0.18) | 9,396 | +0.8% vs +7.1% | 76.1% | 0 |

  **λ = 0 in all four buckets**, so the frozen S\* still makes no trades in test.
- **Annualization (A7) barely matters** (log growth −0.97 vs −0.96; FOMC P&L −$0.8k vs −$1.0k). The per-event cap binds before the horizon-scaled Kelly fraction does, so removing the 1/τ scaling cannot raise FOMC positions much. Hypothesis H3a (annualization changes cross-horizon allocation) therefore cannot be tested at $100k with these caps.
- Positions are held to settlement: 45 days on average, cost-weighted.

**Test backtests** (annualized log growth / max drawdown / P&L by bucket):

| Run | Log growth | MDD | Weather | NBA | BTC | FOMC |
|---|---|---|---|---|---|---|
| S\* (frozen, λ = 0) | 0 | 0 | 0 | 0 | 0 | 0 |
| S1 model only + independent ½ Kelly | −13.38 | −100% | −$1.7k | −$92.8k | −$3.8k | −$1.7k |
| S2 calibrated market + ½ Kelly | −1.75 | −83% | −$4.5k | −$65.8k | +$5.2k | −$8.2k |
| S3 constant blend + ½ Kelly | −7.91 | −99.9% | −$1.5k | −$93.1k | −$1.4k | −$3.8k |
| D1 (CSK, λ forced to 0.5) | −0.96 | −62% | −$8.7k | −$47.0k | +$5.4k | −$1.0k |

Compared with §0.4.1, D1's weather, NBA and BTC P&L moved by −$0.7k, +$0.6k and +$1.4k. The causes are sharing the bankroll and risk budget with FOMC, plus the ρ̂ changes above.

**Diagnostic ablations on D1:**

| Ablation | Log growth | MDD | Notes |
|---|---|---|---|
| S5 no risk constraints | −6.75 | −99.7% | FOMC peak exposure 98%, FOMC −$4.9k |
| A4 ρ = 0 | −0.93 | −62% | — |
| A5 no HHI | −0.95 | −62% | — |
| A6 no bucket caps | −0.94 | −62% | — |
| A7 no annualization | −0.97 | −63% | FOMC −$0.8k |
| Weather only (LOBO) | −0.09 | −11% | −$6.3k (−$5.9k in §0.4.1; ρ̂ draw changed) |
| NBA only (LOBO) | −0.87 | −55% | −$48.0k (−$45.1k in §0.4.1; ρ̂ draw changed) |
| BTC only (LOBO) | +0.04 | −16% | +$3.2k (unchanged) |
| **FOMC only (LOBO)** | −0.01 | −5% | −$0.9k on $21.7k bought, fees $0.3k |
| R1 strict fill | −1.03 | −64% | — |
| R2 π = 25% | −1.19 | −67% | FOMC −$2.0k |

- **FOMC-only book, by meeting:** four meetings made +$0.2k to +$2.2k, mostly by buying YES on "hold" and NO on the neighbouring 25 bp moves (median buy price $0.91). Two lost:
  - March 2026: a NO on "hold" bought near $0.04 expired worthless (−$0.9k);
  - September 2026: the meeting resolved as a 25 bp hike, so the book lost both its "hold" YES and its "no hike" positions (−$3.2k).
- This is the favorite–longshot pattern again: many small gains on favorites, wiped out by one surprise. The sizes are too small and too few to call it an edge or a loss.
- Without risk constraints (S2, S5), FOMC exposure reaches 86–98% of NAV in a single meeting and the bucket loses $4.9k–8.2k. The per-event cap is what keeps that risk small.

**Assumption that matters more here.** Cash earns 0% (D-T11). At the test-period 3-month T-bill rate (3.8% on average), the FOMC-only book's $21.7k held for 45 days forgoes about $0.1k of interest. That is small next to its −$0.9k P&L, but it would grow with longer holds or larger positions.

**Conclusion.**
- A long-horizon partition bucket now runs end to end. It is free of look-ahead: walk-forward by month of t, a lagged FRED release time and a meeting-time rule for the last decision (test `test_fomc_features_are_point_in_time`).
- RQ1 repeats: recalibrating the market beats the mid, while the free rate model does not; with 6 test meetings, the gain is not significant.
- RQ3: the long horizon does not change the allocation at $100k, because the per-event cap binds first. The ERR gate again keeps the system out (FOMC ERR −1.45).

---

## Table of Contents

1. [Research Questions](#1-research-questions)
2. [Data Plan](#2-data-plan)
3. [Methodology: The Three Dimensions](#3-methodology-the-three-dimensions)
4. [Experimental Design](#4-experimental-design)
5. [Validation Protocol & Look-Ahead Prevention](#5-validation-protocol--look-ahead-prevention)
6. [Phased Implementation Plan](#6-phased-implementation-plan)
7. [Risks & Limitations](#7-risks--limitations)
- [Appendix A — Decision & Assumption Log](#appendix-a--decision--assumption-log)
- [Appendix B — Default Hyperparameters](#appendix-b--default-hyperparameters-tuned-on-validation-only)
- [Appendix C — Repository Layout](#appendix-c--repository-layout)
- [Appendix D — Sources Consulted](#appendix-d--sources-consulted)

---

## 1. Research Questions

The framework rests on one premise. On a venue whose contracts differ wildly in topic, settlement horizon and dependence structure, **pricing, risk budgeting and capital scheduling must be solved jointly, not sequentially**. All three dimensions therefore feed one Constrained Simultaneous Kelly program (§3.4):

| Dimension | Role in the optimizer |
|---|---|
| Micro (pricing) | Supplies the posterior probability $q$ and the net edge $\Delta$ |
| Macro (horizontal) | Supplies the feasible set: caps, concentration limit, joint-tail CVaR |
| Temporal (longitudinal) | Supplies the objective (duration-annualized log growth) and the execution rules |

**RQ1 — Micro pricing.** Does empirical-Bayes fusion of a domain model with the market-implied probability beat each input alone, out of sample? The fusion weight depends on liquidity (spread, volume, Amihud) and on adverse selection (trade-sign order-flow imbalance).
- *H1a:* Fused log loss < bias-corrected market log loss < raw market-mid log loss, paired by event and clustered by date.
- *H1b:* The estimated fusion weight $w$ on the private model rises with spread and Amihud illiquidity. It falls when order flow runs against the model's view (informed-flow signature).
- *H1c:* Predicted net edge is positively related to realized edge, but less than one-for-one (winner's curse): Edge Realization Ratio $<1$.

**RQ2 — Macro horizontal.** Does the hierarchical risk budget materially cut drawdowns and realized tail losses at a modest cost in log growth? The budget combines bucket caps, an HHI concentration limit and a one-factor joint-tail CVaR.
- *H2a:* Relative to unconstrained simultaneous Kelly, the full constraint set reduces max drawdown and realized CVaR$_{99}$ of daily returns by more than it reduces annualized log growth (Calmar ratio improves).
- *H2b:* The one-factor model's predicted tail losses are calibrated: VaR exceedances pass a Kupiec proportion-of-failures test.

**RQ3 — Temporal.** Do duration annualization and bucket-specific fractional Kelly coefficients (calibrated by Edge Realization Ratio) improve realized geometric growth and capital efficiency?
- *H3a:* Duration annualization raises capital turnover and annualized log growth versus a non-annualized simultaneous Kelly whenever the budget constraint binds.
- *H3b:* ERR-calibrated $\lambda_b$ beats a uniform half-Kelly on growth-per-unit-drawdown.

**RQ4 — Integration and realism.** How sensitive are the results to execution assumptions (latency, participation cap, fill price) and to bankroll size (capacity)?

**Null benchmark throughout.** H0: Kalshi prices are efficient net of fees and spread, so no strategy earns positive net log growth in the locked test period. Every claim must be judged against this null with the statistical controls in §4.4.

---

## 2. Data Plan

### 2.1 Primary source: Kalshi Trade API v2 (public, unauthenticated)

#### 2.1.1 Endpoints and facts (verified by live probes on 2026-12-06)

- **Base URL:** `https://external-api.kalshi.com/trade-api/v2`. The legacy host `api.elections.kalshi.com` also works. Market-data endpoints need no API key.

| Purpose | Live endpoint | Historical endpoint |
|---|---|---|
| Series (all, incl. legacy) | `GET /series` (17,445 series) | — (series and events are never archived) |
| Events | `GET /events?series_ticker=&status=settled` | (same) |
| Markets | `GET /markets` | `GET /historical/markets` |
| Minute/hour/day bars | `GET /series/{s}/markets/{t}/candlesticks?period_interval=1` | `GET /historical/markets/{t}/candlesticks` |
| Trade prints | `GET /markets/trades?ticker=` | `GET /historical/trades?ticker=` |
| Archive cutoff | `GET /historical/cutoff` | — |
| Fee history | `GET /series/fee_changes` (per series), event fee overrides | — |

- **Live/historical split.** Markets settled before `market_settled_ts` move to `/historical/*`; on 2026-12-06 that cutoff was 2026-10-07. Trades before `trades_created_ts` move the same way. The cutoff advances over time. The collector must read `/historical/cutoff` first, route each query to the right side, and deduplicate by `ticker` / `trade_id`.
- **Candlesticks.** `period_interval ∈ {1, 60, 1440}` minutes, **at most 5,000 candles per request**, so longer windows are chunked. Each bar carries:
  - `yes_bid` and `yes_ask` OHLC;
  - trade `price` OHLC and mean (null when nothing traded; `previous` carries the last trade price forward);
  - `volume` and `open_interest`.
- **Trades.** Each print carries `trade_id`, `created_time` (µs), `yes_price_dollars`, `count_fp` (fractional contracts), `taker_side`, `taker_outcome_side` and `is_block_trade`. **The taker side is recorded back to 2021** (verified on `CPI-21JUN-T0.6`), so trade-sign imbalance needs no Lee–Ready inference.
- **Prices and sizes** come as decimal-dollar strings, with sub-cent ticks in some markets (`price_level_structure`). Contract counts are fractional strings. Everything is parsed with `Decimal`, then stored as float64 cents.
- **Fees.**
  - Series-level `fee_type` is `quadratic` for 99% of series, with `fee_multiplier` $M_s$ mostly 1 (`KXMLBGAME` = 0.5).
  - Taker fee is $0.07\cdot M_s\cdot C\cdot P(1-P)$, rounded up. This is per Kalshi's fee schedule and is cross-checked in §3.0.
  - Historical multipliers are rebuilt point-in-time from the fee-change endpoints.

#### 2.1.2 Settled sample sizes (probed 2026-12-06)

| Inner bucket | Series tickers | Settled events | Coverage |
|---|---|---|---|
| NBA games | `KXNBAGAME` | 1,844 | 2025– |
| MLB games | `KXMLBGAME` | 4,684 | 2025– |
| US city daily highs | `KXHIGHNY`, `KXHIGHCHI`, `KXHIGHMIA`, `KXHIGHAUS` | 1,943 / 1,931 / 1,303 / 1,300 | 2022-12 / 2023-05– |
| Inflation prints | `KXCPI` (incl. legacy `CPI-*` events), `KXCPICORE` | 65 / 53 | 2021– |
| Labor prints | `KXPAYROLLS`, `KXU3`, `KXJOBLESSCLAIMS` | 45 / 65 / 67 | 2021–/2025– |
| FOMC decisions | `KXFEDDECISION` (`KXFED` as a cross-check) | 29 (42) | 2023– |
| Equity index daily ranges | `KXINX`, `KXNASDAQ100` | 1,173 / 1,188 | 2022-12– |
| BTC hourly above/below | `KXBTCD` | 12,000+ | 2025-04– |
| US House races | `KXHOUSERACE` | 356 | 2026 midterm (one night) |
| Presidential approval (RCP weekly) | `KXAPRPOTUS` | 267 | 2022– |

Representative liquidity, from full-life trade counts:

| Market | Trades | Contracts traded |
|---|---|---|
| One NBA game market | ~43,000 | 7.66M (incl. in-game) |
| One NYC high-temperature bucket | ~3,000 | 49k–91k |
| One CPI strike | ~2,000 | ~405k |
| One S&P range bucket | 97–689 | 7k–23k |

Excluded but available as a robustness check: the newer weather cities (LAX, DEN, PHIL; only since 2026-08). They serve as an out-of-sample "new city" test (§4.2).

#### 2.1.3 Hierarchical taxonomy (Level 1 → Level 2)

| Macro bucket $B$ | Inner bucket $b$ | Event structure | Natural orientation (§3.2.4) |
|---|---|---|---|
| Sports | NBA, MLB | Binary, mutually exclusive two-team event | Home team wins |
| Weather | City daily highs | Ordinal ladder (threshold + 2°F range buckets) | Warmer |
| Economics | Inflation; Labor; FOMC | Ordinal ladders / ordered categories | Higher print / tighter policy |
| Financials | Equity index ranges; BTC hourly | Ordinal ladder | Higher price |
| Politics | House races; Approval | Binary per district; ordinal ladder | Democratic win / higher approval |

The mapping table `configs/taxonomy.yaml` (series ticker → $b$ → $B$) covers legacy tickers too: the `KXCPI` series contains `CPI-21JUN` events. Kalshi's own `category` field (e.g., "Crypto") is overridden where the project taxonomy differs (BTC → Financials).

#### 2.1.4 Decision windows (when the strategy may open positions)

To keep features point-in-time-valid and the data volume manageable:

| Inner bucket | Decision window | Rationale |
|---|---|---|
| NBA, MLB | Market open → scheduled start time | In-game trading needs live game-state data, which is out of scope |
| City highs | Market open → market close | Intraday ASOS observations are point-in-time available |
| Inflation, Labor, FOMC | Market open → close (release time) | Markets close at release |
| Equity ranges | Market open → close; decisions only at completed hourly index bars | Free intraday index data is hourly (§2.3) |
| BTC hourly | Market open → close | Free 1-minute spot data exists |
| House, Approval | Market open → close | — |

Trades are collected for each market from open to (end of decision window + 60 min); the extra hour is needed for fill simulation. One-minute bars are collected over the same span, and hourly bars over the full life (for MTM and diagnostics).

#### 2.1.5 Volume control and storage

- **BTC hourly.** Each event lists many strikes. Keep only strikes within ±2.5% of spot at listing (≈ the 10 nearest the money), which keeps the market count near 1.2×10⁵.
- **Equity ranges.** Keep all buckets (~30 per event).
- **Estimated load.** ~0.5–1.0M requests in total. At a self-imposed ~8 req/s with exponential backoff on 429, that is about 1–2 days of background collection. The probes hit no 429s at about this rate. Kalshi states that unauthenticated limits exist but does not publish them.
- **Storage layout.**
  - `data/raw/` holds immutable gzipped JSON pages with fetch timestamps and the cutoff in force.
  - `data/clean/` holds partitioned Parquet: `markets`, `events`, `bars_1m`, `bars_1h`, `trades`, `fees`.
  - DuckDB serves queries.
  - A manifest records row counts and hashes.
- **Integrity checks.**
  - Σ trade `count_fp` = market `volume_fp`, per market and within tolerance.
  - Bars vs trades: bar volume = Σ trades in the minute.
  - Each event's strikes are monotone and its range buckets partition the outcome space.
  - Every settled market has a `result`. Voided and 50/50 settlements are flagged.
  - No duplicates across the live/historical split.

### 2.2 Third-party depth: Predexon (validation only, never a model feature)

- **Endpoint.** `GET /v2/kalshi/orderbooks-subcent`: historical Kalshi book snapshots at sub-cent precision.
- **Coverage.** Starts 2026-01-07 or 2026-01-08 (Predexon's own docs disagree). Known outage: 2026-03-12 08:00 → 03-14 18:10 UTC. The legacy whole-cent endpoint rounds prices, widens spreads and is being deprecated, so it is not used.
- **Budget.** Free tier: 1 req/s, **1,000 requests/month**. The plan uses two monthly quotas: December 2026 for the pilot and January 2027 for the main validation.
- **Firewall.** Depth data lives in a separate module (`validation/depth/`). A CI test asserts that no model or feature module imports it (§5.6).

**Pilot (December quota, ≤ 900 requests).**
- Stratified sample: 10 inner buckets × ~9 markets in the Jan–Feb 2026 calibration window, several snapshots per market.
- Go/No-go criteria:
  - (G1) ≥ 80% of sampled markets return snapshots.
  - (G2) Predexon best bid/ask matches Kalshi minute-bar bid/ask to within one tick in ≥ 90% of matched minutes.
  - (G3) Snapshot density is ≥ 1 per 5 minutes in active periods.
- Pass → run the main validation in January. Fail → fall back per §7 (conservative fixed participation cap; proxies validated only internally).

**Main uses (January quota).**
1. *Proxy validation.* Spearman / partial correlations between the best-quote proxies (relative spread, log volume, Amihud, trade intensity) and true depth measures: displayed size at best, cumulative depth within 2¢, and the simulated price impact of a $1k/$5k market order walked through the book. Report per macro bucket.
2. *Participation-cap calibration.* For each macro bucket, find the largest participation rate $\pi_B$ such that an order of size $\pi_B \cdot V^{(60)}$ (trailing 60-min volume) would have filled with ≤ 0.5¢ average slippage beyond the best ask in ≥ 95% of sampled snapshots.
3. *Sanity check of fusion-weight signs.* Do markets the fusion model treats as noisy (high $\sigma^2_{\text{mkt}}$) actually show thin books?

### 2.3 External domain data (free only), by inner bucket

Each source is stored with an **availability timestamp** `avail_ts` (when the value could have been known), not merely the reference date. All joins are as-of joins on `avail_ts ≤ t` (§5.3).

| Inner bucket | Sources (free) | Key fields | Point-in-time handling | Availability risk |
|---|---|---|---|---|
| **NBA** | NBA Stats via `nba_api` (schedule, box scores); Basketball-Reference (backup); official NBA injury reports via `nbainjuries` (PDF parsing, needs Java) or `nba-injury-report` (2021-22+) | Results → in-house Elo; rolling net rating; rest days, back-to-backs, travel; injury-adjusted lost minutes | Elo uses only games final before $t$; injury report stamped with its scheduled publication time | Unofficial endpoints and ToS (low request rate); PDF format changes |
| **MLB** | MLB Stats API (`statsapi.mlb.com`, `MLB-StatsAPI` package): schedule and probable pitchers; `pybaseball` (Statcast/FanGraphs game logs); static park factors; Open-Meteo for ballpark weather | Elo; starting-pitcher season-to-date metrics (FIP, K–BB%) up to $t-1$; bullpen fatigue; park; temperature/wind | Season-to-date stats rebuilt from game logs before $t$. **Probable-pitcher leakage risk:** the historical schedule shows the actual starter. Mitigation: use it only if it matches the announced probable (from archived daily schedule pulls, where retrievable), and run a pitcher-free ablation | Point-in-time probable pitchers are hard to verify historically |
| **City highs** | IEM MOS archive (`/cgi-bin/request/mos.py`: GFS MOS, NAM MOS, NBM text "NBS"); Open-Meteo Historical Forecast API (2021/22+) and Previous Runs API (likely 2024+); IEM ASOS archive (KNYC, KMDW, KMIA, KAUS); NWS CLI via IEM `/json/cli.py` | Run-time-stamped forecast highs from several models; intraday observed max-so-far; climatology | Forecast available at model run time + dissemination lag (MOS ≈ +4 h); observations at report time | **Settlement source changed** from NWS CLI (seen in the 2026-05 rules) to The Weather Company (seen in the 2026-10 rules); the exact date is detected from `rules_primary`. Station mapping to be verified from the rules text |
| **Inflation** | ALFRED/FRED API (free key): CPI vintages, EIA retail gasoline (`GASREGW`), used-vehicle proxies; Cleveland Fed inflation nowcasts (historical vintages: availability to be verified in Phase 2); BLS release calendar | Nowcast of m/m and y/y; gasoline Δ; lagged core trend | `realtime_start ≤ t` for every vintage | If Cleveland Fed vintages are not downloadable, replicate its documented method (gasoline + core moving-average regression) |
| **Labor** | ALFRED: `PAYEMS`, `UNRATE`, `ICSA`, `CCSA`, ADP (`ADPMNUSNERSA`), Indeed postings (`IHLIDXUS`); Chicago Fed real-time labor indicators (availability to be verified) | Claims trend; ADP (released ~2 days before NFP); revisions; postings | Vintage dates | Small samples (≤ 67 events per series) |
| **FOMC** | FRED daily: `DGS1MO`, `DGS3MO`, `DGS6MO`, `DGS2`, `SOFR`, `EFFR`; FOMC calendar, SEP dates | Bill-implied expected change (Treasury bills as a free stand-in for fed funds futures); prior decision | Daily close available at end of day | Fed funds futures (CME FedWatch) are not free and are excluded; only 29 events |
| **Equity ranges** | `yfinance` hourly bars for ^GSPC/^NDX (~730 days back, i.e., from ~2024-12) and daily bars; FRED `SP500`, `NASDAQ100`, `VIXCLS` | Distance of current level to bucket edges; HAR realized vol; VIX-scaled σ; time to close | Last *completed* hourly bar | `yfinance` is unofficial; pre-2025 intraday history is missing, so the vol model trains on daily data |
| **BTC hourly** | Coinbase Exchange public candles (1-min, US-accessible); Binance public data (`data.binance.vision`, 1-min klines) as cross-check; Deribit DVOL via `public/get_volatility_index_data` | Spot at $t$; realized vol (HAR, 1-min); DVOL-implied σ; jump indicators | Candle close time | **Settlement uses CF Benchmarks BRTI** (not free); Coinbase/Binance are proxies with basis risk |
| **House races** | MIT Election Data + Science Lab (MEDSL) House returns 1976–2024; district presidential results (The Downballot, incl. **redrawn 2026 districts**); FEC API (free key: receipts with filing dates); generic-ballot polls (FiveThirtyEight archive mirror to 2025-03; Wikipedia poll tables with release dates) | Partisan lean; incumbency/open seat; fundraising share as of filing date; generic-ballot average | Polls by release date; FEC by filing date | **Mid-decade redistricting** in several states; only one cycle of Kalshi data (one night) |
| **Approval** | Wikipedia "Opinion polling on the second Trump presidency" tables (release dates, pollsters); RealClearPolling (settlement source, used only for verification; ToS caution) | Reconstructed RCP-style average (latest poll per pollster in window); polls entering/leaving; house effects | Release timestamps | Exact RCP inclusion rules are opaque; reconstruction error is modeled |

**Account and key actions only the project owner can do** (free): FRED/ALFRED API key, FEC API key, Predexon free API key. Optional: install a Java runtime for `nbainjuries`. A Kalshi account is **not** needed.

---

## 3. Methodology: The Three Dimensions

### 3.0 Notation and contract economics

- Decision grid $t \in \mathcal{T}$ (15-minute grid in the main run). Market $i$ belongs to event $e(i)$, inner bucket $b(i)$ and macro bucket $B(i)$.
- YES best bid/ask: $\text{bid}_{i,t}$, $\text{ask}_{i,t}$. The NO ask is $1-\text{bid}_{i,t}$. Mid: $m_{i,t}=(\text{bid}+\text{ask})/2$. Outcome $Y_i\in\{0,1\}$.
- Direction $d\in\{\mathrm{Y},\mathrm{N}\}$: buying YES or buying NO; no naked shorting.
- Taker fee per contract at price $P$ for series $s$, with multiplier $M_s(t)$ taken from the point-in-time fee history:

$$\phi_s(P)=\theta\,M_s(t)\,P(1-P),\qquad \theta=0.07.$$

- The simulator charges the order-level fee rounded **up to the cent**: $\lceil 100\cdot n\,\phi_s(P)\rceil/100$ for $n$ contracts. This conservative choice follows Kalshi's fee-rounding doc for non-direct members.
- Effective per-contract cost and direction-specific probability:

$$c^{\mathrm{Y}}_{i,t}=\text{ask}_{i,t}+\phi_s(\text{ask}_{i,t}),\qquad c^{\mathrm{N}}_{i,t}=(1-\text{bid}_{i,t})+\phi_s(1-\text{bid}_{i,t}),$$
$$q^{\mathrm{Y}}=q,\qquad q^{\mathrm{N}}=1-q.$$

- **Net edge** (after fee and spread, because we pay the ask rather than the mid):

$$\Delta^{d}_{i,t}=q^{d}_{i,t}-c^{d}_{i,t}.$$

- **Gross return per dollar** staked in direction $d$, with $Y^{\mathrm{Y}}=Y$ and $Y^{\mathrm{N}}=1-Y$:

$$r^{d}_{i}=Y^{d}_{i}/c^{d}_{i}-1.$$

- **Single-bet Kelly** maximizes $q\log(1+f\tfrac{1-c}{c})+(1-q)\log(1-f)$, which gives

$$f^{*,d}_{i,t}=\frac{q^{d}_{i,t}-c^{d}_{i,t}}{1-c^{d}_{i,t}}\quad(\text{positive iff }\Delta^d>0).$$

### 3.1 Micro pricing dimension: feature-driven prediction and empirical-Bayes signal input

#### 3.1.1 Market-implied probability and systematic-bias correction

The raw market signal is $x^{\text{mkt}}_{i,t}=\operatorname{logit}(m_{i,t})$. It is undefined when quotes are one-sided or the spread exceeds $s_{\max}$; such rows are excluded.

A per-bucket recalibration absorbs favorite–longshot and horizon effects:

$$\tilde{x}^{\text{mkt}}_{i,t}=a_b+\beta_b\,x^{\text{mkt}}_{i,t}+\gamma_b\log(1+\tau_{i,t}).$$

- $\tau$ is the time to resolution in hours.
- The parameters are fitted on training folds by penalized logistic regression, with hierarchical shrinkage of $(a_b,\beta_b,\gamma_b)$ toward the macro-bucket means.

#### 3.1.2 Private domain models (bottom-up, per inner bucket)

Each model outputs an **event-level predictive distribution** $F_e$. Market probabilities are read off it, so they are coherent by construction: ladders are monotone and ranges sum to one.

| Inner bucket | Model | Output |
|---|---|---|
| NBA, MLB | In-house Elo (margin-of-victory adjusted) as a prior, plus a gradient-boosted classifier (LightGBM, monotone constraints on Elo diff/rest) and an L2-logistic baseline | $P(\text{home wins})$ |
| City highs | EMOS / non-homogeneous Gaussian regression (Gneiting et al. 2005) on multi-model forecast highs: $T^{\max}\sim\mathcal N(\mu,\sigma^2)$ with $\mu=\alpha+\sum_k\beta_k\hat T_k$ and $\log\sigma=\eta_0+\eta_1\,\mathrm{spread}_k$; intraday update by truncation $T^{\max}\ge$ observed max so far; integer °F discretization | Bucket probabilities |
| Inflation, Labor | Nowcast mean plus Student-$t$ errors (scale from historical nowcast errors, by vintage); rounding to the published precision (e.g., 0.1 pp) | Threshold/bucket probabilities |
| FOMC | Heavily regularized ordinal logit on bill-implied change, previous move and SEP timing | P(cut/hold/hike sizes) |
| Equity ranges | Log-return to close ~ Student-$t$; $\sigma$ from HAR-RV (daily + hourly) scaled by VIX and by remaining time | Bucket probabilities |
| BTC hourly | Same, with 1-min realized vol, DVOL and a jump-robust estimator | $P(S_T>K)$ per strike |
| House races | Bayesian structural model: $\text{margin}_d=\text{lean}_d+\text{swing}+\text{inc}_d+\text{money}_d+\epsilon_d$ with a national swing; Monte Carlo | $P(\text{Dem win})$ per district |
| Approval | RCP-style average reconstruction plus a poll-arrival simulation until the settlement timestamp | Threshold probabilities |

All private-model predictions used downstream are **out-of-fold**, from walk-forward refits (§5.2).

#### 3.1.3 Liquidity and adverse-selection features (best quote + trades only)

For market $i$ at time $t$, with window $W\in\{60\text{ min},\ \text{since open}\}$ and trade set $\mathcal K_i(t-W,t]$:

- **Spread:** $s_{i,t}=\text{ask}-\text{bid}$; relative spread $s/m$.
- **Volume:** $V^{(W)}=\sum_k n_k$ and dollar volume $DV^{(W)}=\sum_k n_k p_k$.
- **Amihud illiquidity (logit scale):**

$$\text{ILLIQ}^{(W)}_{i,t}=\frac{1}{|\mathcal M|}\sum_{u\in\mathcal M}\frac{|\Delta\operatorname{logit}\bar p_u|}{DV_u}.$$

  $\mathcal M$ is the set of minutes with trades, and $\bar p_u$ is the minute VWAP. The logit scale keeps prices near 0 or 1 from looking artificially "liquid". The raw-price version is kept for robustness.
- **Trade-sign order-flow imbalance (OFI):**

$$\text{OFI}^{(W)}_{i,t}=\frac{\sum_{k}\sigma_k n_k}{\sum_k n_k},\qquad \sigma_k=\begin{cases}+1&\text{taker bought YES}\\-1&\text{taker bought NO}\end{cases}.$$

- **Disagreement-aligned OFI.** $\text{OFI}^{\perp}_{i,t}=\text{OFI}^{(60)}_{i,t}\cdot\operatorname{sign}(x^{\text{mod}}_{i,t}-\tilde x^{\text{mkt}}_{i,t})$. Negative values mean aggressive flow is pushing the price **away from our model's view**, the adverse-selection signature.
- **Others:** trade count, minutes since last trade (staleness), Δ mid over $W$ (momentum), Δ open interest, $\log(1+\tau)$, extremeness $|m-0.5|$.

These are collected into the standardized vector $\mathbf z_{i,t}$.

#### 3.1.4 Empirical-Bayes fusion (model vs. market)

**Measurement model in logit space.** Two conditionally independent noisy signals of the latent $\vartheta_{i}=\operatorname{logit}P(Y_i=1)$:

$$\tilde x^{\text{mkt}}=\vartheta+\varepsilon^{\text{mkt}},\ \varepsilon^{\text{mkt}}\sim\mathcal N\!\big(0,\sigma^2_{\text{mkt}}(\mathbf z)\big);\qquad x^{\text{mod}}=\vartheta+\varepsilon^{\text{mod}},\ \varepsilon^{\text{mod}}\sim\mathcal N(0,\sigma^2_{\text{mod},b}).$$

**Precision-weighted posterior mean:**

$$\operatorname{logit}q_{i,t}=w_{i,t}\,x^{\text{mod}}_{i,t}+(1-w_{i,t})\,\tilde x^{\text{mkt}}_{i,t},\qquad w=\frac{\sigma^2_{\text{mkt}}}{\sigma^2_{\text{mkt}}+\sigma^2_{\text{mod},b}}.$$

**Parameterization** (market noise driven by liquidity and order flow; model noise driven by bucket-level historical accuracy):

$$\log\sigma^2_{\text{mkt}}(\mathbf z)=\gamma_0+\boldsymbol\gamma^{\top}\mathbf z,\qquad \log\sigma^2_{\text{mod},b}=\delta_b,\quad \delta_b\sim\mathcal N(\delta_{B(b)},\omega^2)$$
$$\Longrightarrow\quad w_{i,t}=\operatorname{sigmoid}\!\big(\gamma_0+\boldsymbol\gamma^\top\mathbf z_{i,t}-\delta_{b}\big).$$

Only the variance *ratio* is identified from outcome likelihood. The EB derivation motivates the functional form; it does not claim calibrated absolute variances.

**Estimation (from out-of-sample performance).** Maximize the penalized Bernoulli log-likelihood over out-of-fold $(x^{\text{mod}},\tilde x^{\text{mkt}},\mathbf z,Y)$ tuples:

$$\min_{\gamma_0,\boldsymbol\gamma,\{\delta_b\}}\ -\sum_{(i,t)\in\mathcal D^{\text{oof}}}\omega_{i,t}\big[Y_i\log q_{i,t}+(1-Y_i)\log(1-q_{i,t})\big]+\lambda_\gamma\|\boldsymbol\gamma\|_2^2+\sum_b\frac{(\delta_b-\delta_{B(b)})^2}{2\omega^2}.$$

- Weights $\omega_{i,t}=1/\#\{\text{snapshots of event }e(i)\}$, so long-lived markets are not over-counted.
- Snapshots are sampled hourly within each decision window.

**Expected signs (H1b):** $\gamma_{\text{spread}}>0$, $\gamma_{\text{ILLIQ}}>0$, $\gamma_{\text{vol}}<0$, $\gamma_{\text{OFI}^\perp}>0$. The last one means that flow against the model (OFI⊥ < 0) lowers market noise, so trust shifts to the market. Predexon depth gives an independent check of the liquidity signs (§2.2).

**Coherence projection.** Fusion runs per market, then each event is projected back onto its constraint set:
- threshold ladders: isotonic regression (pool-adjacent-violators) in strike;
- mutually exclusive buckets: renormalization;
- two-team events: symmetric averaging of the YES/NO-side posteriors.

The projected probabilities define the event distribution $F_e$ used by the scenario engine.

#### 3.1.5 Trade candidates

$(i,d)$ is a candidate at $t$ if all of the following hold:
- $\Delta^{d}_{i,t}>\Delta_{\min,b}$;
- $s_{i,t}\le s_{\max,b}$;
- $c^{d}_{i,t}\in[0.03,0.97]$;
- the market is inside its decision window and the event has no existing position in the opposite direction (no self-hedging churn).

$\Delta_{\min,b}$ and $s_{\max,b}$ are tuned on validation only.

### 3.2 Macro horizontal dimension: hierarchical risk budget and feasible set (top-down)

#### 3.2.1 Exposure accounting (point-in-time stock exposure)

- Held position $j$ has current liquidation value $h_j$ = contracts × best bid of its side ÷ NAV$_t$. This equals its maximum loss from now.
- A new purchase $f_i$ (fraction of NAV spent, fees included) adds exposure $f_i$.
- Inner-bucket exposure: $x_b=\sum_{i\in b}(h_i+f_i)$. Macro-bucket exposure: $x_B=\sum_{b\in B}x_b$.

#### 3.2.2 Hard constraints (all linear or second-order cone)

| ID | Constraint | Default (tuned on validation) |
|---|---|---|
| C1 | Per-market $h_i+f_i\le u^{\text{mkt}}$; per-event $\sum_{i\in e}(h_i+f_i)\le u^{\text{evt}}$ | 2% / 4% NAV |
| C2 | Inner-bucket $x_b\le u_b$; macro-bucket $x_B\le U_B$ | 15% / 30% NAV |
| C3 | Concentration (convex HHI surrogate): $\sum_B x_B^2\le \text{HHI}_{\max}\cdot G^2$ | $\text{HHI}_{\max}=0.35$ (≥ 2.9 effective buckets at full deployment) |
| C4 | Gross exposure $\sum_i(h_i+f_i)\le G$; cash $\sum_i f_i\le \text{cash}_t/\text{NAV}_t-\kappa_{\text{cash}}$ | $G=0.8$, $\kappa_{\text{cash}}=0.02$ |
| C5 | Joint-tail CVaR per inner bucket and for the portfolio (§3.2.5) | CVaR$_{0.975}(L_b)\le 3\%$; CVaR$_{0.99}(L)\le 8\%$ NAV |
| C6 | Participation: $f_i\,\text{NAV}_t/c_i\le \pi_{B}\cdot V^{(60)}_{i,t}$ | $\pi_B$ from the Predexon calibration; fallback 5% |
| C7 | Fractional-Kelly cap (temporal dimension, §3.3.3): $f_i\le\max(0,\lambda_b f^{*}_{i,t}-h_i)$ | — |
| C8 | Non-negativity $f_i\ge0$; one direction per market | — |

*Why a surrogate for HHI.* The textbook $\text{HHI}=\sum_B (x_B/\sum x)^2$ is scale-invariant and **non-convex** in the decision variables. The NAV-normalized form $\sum_B x_B^2\le \text{HHI}_{\max}G^2$ is a convex quadratic (SOC) constraint. It binds when exposure is both large and concentrated, which is when concentration matters. True HHI and the effective number of buckets $1/\text{HHI}$ are still reported ex post.

#### 3.2.3 One-factor joint scenario model (credit-risk analogy)

Within inner bucket $b$, a latent common factor $Z_b\sim\mathcal N(0,1)$ drives all events. Factors are independent across inner buckets; that assumption is tested in §3.2.6. Each event $e$ gets a latent

$$U_e=\sqrt{\rho_b}\,Z_b+\sqrt{1-\rho_b}\,\varepsilon_e,\qquad \varepsilon_e\overset{iid}{\sim}\mathcal N(0,1),$$

and its outcome is drawn by inverse-CDF from our **posterior** event distribution, with outcomes ordered by the bucket's natural orientation (§2.1.3):

$$o_e=F_e^{-1}\big(\Phi(U_e)\big).$$

- For binary events this is exactly the Vasicek / Gaussian-copula default model, with "default" = the oriented outcome.
- Every market in the same event is evaluated against the **same** draw $o_e$. This captures intra-event dependence exactly: ladders, mutually exclusive buckets and the two sides of a game.

#### 3.2.4 Estimating $\rho_b$ from residuals of outcomes against our posterior

1. **Randomized PIT for event $e$ in natural orientation**, with $V\sim U(0,1)$:

$$u_e=F_e(o_e^-)+V\,[F_e(o_e)-F_e(o_e^-)],\qquad \eta_e=\Phi^{-1}(u_e).$$

   Under the model, $\eta_e=\sqrt{\rho_b}Z_{c(e)}+\sqrt{1-\rho_b}\varepsilon_e$, so $\rho_b$ is the **intraclass correlation** of $\eta$ within clusters $c$ that share a factor draw.
2. **Clusters** = (inner bucket, resolution date): all NBA games on a date; all four cities' highs on a date; all BTC hourly events in a UTC day; all prints released on the same day (CPI and core CPI share a cluster); election night.
3. **Estimation** by REML of the one-way random-effects model $\eta_e=\mu_b+\nu_{c}+\epsilon_e$, giving $\hat\rho_b=\hat\sigma^2_\nu/(\hat\sigma^2_\nu+\hat\sigma^2_\epsilon)$. $\mu_b\neq0$ flags directional miscalibration. A Gauss–Hermite marginal-likelihood estimator on binary losses serves as a cross-check.
4. **Shrinkage.** $\hat\rho_b$ is shrunk toward the macro-bucket pooled ICC, with precision set by the number of clusters.
5. **House races** form a single cluster, so $\rho$ is **not identifiable** from Kalshi data. Use a structural prior: $\rho_{\text{House}}=\sigma^2_{\text{national}}/(\sigma^2_{\text{national}}+\sigma^2_{\text{district}})$, estimated from historical national-environment forecast errors vs. district residuals (MEDSL 2010–2024 plus archived generic-ballot averages).

Because $F_e$ is **our posterior**, the estimated $\rho_b$ captures both genuine event co-movement (a heat wave, a national swing, an inflation surprise) and **common model error**, as the design requires.

*Orientation choice.* Natural orientation (e.g., "warmer", "Democratic") is preferred over orienting by trade direction. It lets genuinely hedged books (long some districts D, others R) get scenario credit, and it reflects how real common shocks act. An edge-oriented variant, which treats every position as loading positively on the adverse factor, is kept as a conservative stress test (ablation A13b).

#### 3.2.5 Joint-tail risk constraint (CVaR via Rockafellar–Uryasev)

At each re-optimization, generate $S$ scenarios. Defaults: $S=2{,}000$ with antithetic pairs and common random numbers within the solve; held and candidate events only. Portfolio loss in bucket $b$ under scenario $s$ is linear in $\mathbf f$:

$$L^{s}_b(\mathbf f)=-\sum_{i\in b}\big(h_i\,r^{s}_{i,\text{fwd}}+f_i\,r^{s}_i\big),$$

where $r_{i,\text{fwd}}$ is the forward return of a held position relative to its current mark. The CVaR constraint is an LP with auxiliary variables $\xi_b$ and $v^s_b\ge0$:

$$\xi_b+\frac{1}{(1-\alpha)S}\sum_{s}v^{s}_b\le\kappa_b,\qquad v^{s}_b\ge L^{s}_b(\mathbf f)-\xi_b.$$

The portfolio-level version uses $L^s=\sum_b L^s_b$.

#### 3.2.6 Cross-bucket dependence check

Compute the correlation of cluster means $\bar\eta_{c}$ across inner buckets on shared dates. Example: CPI release days vs. equity-range days. If a pair is significant at 5% after Holm correction, add a shared macro factor ($Z_b=\sqrt{\psi}Z_{\text{macro}}+\sqrt{1-\psi}Z'_b$) in a robustness run.

### 3.3 Temporal (longitudinal) dimension: duration-annualized Kelly and central treasury

#### 3.3.1 Grouping by inner bucket × resolution window

- Each candidate or held position has time-to-cash $\tau_i$, i.e., to the expected **settlement payout**, not the close. $\tau_i$ = expected expiration − $t$ + median historical settlement lag of its series (from `settlement_ts` − `expected_expiration_time`).
- Resolution windows: $w\in\{\le1\text{h},1\text{–}6\text{h},6\text{–}24\text{h},1\text{–}3\text{d},3\text{–}14\text{d},14\text{–}60\text{d},>60\text{d}\}$.
- Groups $g=(b,w)$ with representative horizon $\tau_g$ = the exposure-weighted mean $\tau_i$ within the group, floored at $\tau_{\min}=1$ h (Appendix A, D-T3).

#### 3.3.2 Duration-annualized simultaneous Kelly objective

Expected log growth is computed per group on the **same** one-factor scenario set used by C5, then annualized and summed:

$$\mathcal G(\mathbf f)=\sum_{g}\frac{T_{\text{yr}}}{\tau_g}\cdot\frac1S\sum_{s=1}^{S}\log\!\Big(1+\sum_{i\in g}\big(h_i r^{s}_{i,\text{fwd}}+f_i r^{s}_i\big)\Big),\qquad T_{\text{yr}}=365\text{ d}.$$

**Proposition (why annualization only matters when capital binds).** Write $\mathcal G=\sum_g \omega_g G_g(\mathbf f_g)$ with $\omega_g=T_{\text{yr}}/\tau_g>0$ and each $G_g$ concave.
- If no constraint couples groups, $\arg\max\mathcal G=\{\arg\max G_g\}_g$, so positive scaling leaves each group's own Kelly solution unchanged.
- If the shared budget (C4) binds with multiplier $\mu$, KKT gives $\omega_g\,\partial G_g/\partial f_i=\mu$ on active coordinates. Capital then goes first to groups with the highest **annualized** marginal growth, so short-duration groups win ties.

The objective also has an economic reading: a strategy that recycles group-$g$ capital every $\tau_g$ grows at $(T_{\text{yr}}/\tau_g)\,\mathbb E\log(1+R_g)$ per year.

**Approximation note.** The separable sum ignores cross-group interaction terms of the true joint objective $\mathbb E\log(1+\sum_g R_g)$. At each solve we record the gap

$$\Gamma_t=\tfrac1S\sum_s\log(1+\textstyle\sum_g R^s_g)-\sum_g\tfrac1S\sum_s\log(1+R^s_g)$$

(unannualized) and report its distribution. A large gap triggers a sensitivity run with the joint objective.

#### 3.3.3 Bucket-specific fractional Kelly via Edge Realization Ratio

**ERR definition.** On the validation period, run the full pipeline. Its triggered-trade set $\mathcal T_b$ uses the same thresholds as in test and provisional $\lambda=1$; triggering depends on thresholds, not on $\lambda$. Then

$$\widehat{\text{ERR}}_b=\frac{\frac{1}{|\mathcal T_b|}\sum_{j\in\mathcal T_b}\big(Y^{d}_j/c_j-1\big)}{\frac{1}{|\mathcal T_b|}\sum_{j\in\mathcal T_b}\big(q^{d}_j/c_j-1\big)},$$

the realized vs. predicted return per dollar, conditional on trading. Per-dollar (unit-stake) weighting avoids circularity with position size.

**Shrinkage and safety margin.** Shrink toward the macro bucket, then take an 80% one-sided lower bound from a day-block bootstrap:

$$\widehat{\text{ERR}}^{\text{EB}}_b=\tfrac{n_b}{n_b+n_0}\widehat{\text{ERR}}_b+\tfrac{n_0}{n_b+n_0}\widehat{\text{ERR}}_{B(b)},\qquad \lambda_b=\operatorname{clip}\!\big(\widehat{\text{ERR}}^{\text{EB}}_b-z_{0.8}\,\widehat{\mathrm{se}}_b,\ 0,\ 1\big).$$

**Rationale.** For small edges, the Kelly fraction scales with edge. If realized edge is ERR × predicted edge, the growth-optimal stake is ≈ ERR × the naive Kelly stake. $\lambda_b$ enters as cap C7; it is not a multiplier on the objective. With $\lambda_b=0$ a bucket is effectively switched off.

#### 3.3.4 Central treasury and rolling execution (V1: hold to settlement)

**State.** Cash $C_t$, holdings $\{n_j\}$. NAV for sizing and limits is **mark-to-bid** (liquidation value):

$$\text{NAV}_t=C_t+\sum_j n_j\,\text{bid}^{d_j}_{j,t}.$$

Mid-marked NAV is also reported.

**Loop** (every $\Delta t=15$ min, plus at settlement events):

```
for t in grid:
    settle(): for markets with settlement_ts <= t → credit payouts to C_t
    NAV_t   ← mark_to_bid(holdings) + C_t
    U_t     ← markets inside their decision windows with valid quotes
    q, z    ← fused posteriors and features at t (as-of joins only)
    K_t     ← candidates(U_t)                         # §3.1.5
    scen    ← one_factor_scenarios(held ∪ K_t)        # §3.2.3
    f*      ← solve_CSK(q, c, scen, constraints)      # §3.4
    orders  ← no_trade_band(f*, holdings)             # buys only
    if hard_limit_breached(holdings): orders += forced_reduction()   # sells at bid
    fills   ← simulate_execution(orders, t+1)         # §3.3.5
    update holdings, C_t; log everything
```

**Rules.**
- **No-trade band.** Buy $i$ only if $f^*_i>\max(\beta_{\text{abs}},\beta_{\text{rel}}\cdot(h_i+f^*_i))$ and the order is worth ≥ $1. Defaults: $\beta_{\text{abs}}=0.1\%$ NAV, $\beta_{\text{rel}}=25\%$. Because V1 never sells voluntarily, new cash from settlements naturally flows to the best current opportunities.
- **Excess capital** stays in the treasury as cash. There is no minimum allocation, so low-frequency buckets are never "filled up" for lack of opportunities.
- **Forced reduction** happens only when a **hard** limit is breached after a NAV drop or a price move. Hard limits = 1.5 × soft caps C1–C2, or CVaR > 1.25 κ. Positions are sold at the best bid, fee charged and participation capped, down to the soft cap. The ordering is: largest CVaR contribution first.
- **Hold to settlement.** In V1 there are no discretionary exits. Edge-reversal exits are a listed extension (ablation A15).

#### 3.3.5 Execution simulator

- **Information timing.** The decision at $t$ uses bars with `end_period_ts ≤ t` and trades with `created_time ≤ t`.
- **Latency.** One minute. The fill price is the **worse** of the next bar's open and close:
  - YES: $\max(\text{ask}^{\text{open}}_{t+1},\text{ask}^{\text{close}}_{t+1})$;
  - NO: $1-\min(\text{bid}^{\text{open}}_{t+1},\text{bid}^{\text{close}}_{t+1})$.
- **Size.**
  - Ex ante cap C6 uses trailing volume, which is known at $t$.
  - Ex post, a fill is accepted only up to $\pi_B\times$ (contracts actually traded at or below the fill price in $[t+1,t+5]$ min). The remainder is cancelled; partial fills are allowed.
  - The volume in $[t+1,t+5]$ is used only to *simulate fills*, never to inform the decision.
- **Fees.** Order-level, rounded up to the cent, with the point-in-time series multiplier.
- **Settlement.** Payout of \$1 (or `settlement_value` for 50/50 or voided markets) at `settlement_ts`. Capital is locked until then.

### 3.4 The unified program: Constrained Simultaneous Kelly (CSK)

At each $t$, the three dimensions meet in a single convex program:

$$\max_{\mathbf f\ge 0}\ \underbrace{\sum_g\frac{T_{\text{yr}}}{\tau_g}\frac1S\sum_s\log\Big(1+\sum_{i\in g}(h_ir^s_{i,\text{fwd}}+f_ir^s_i)\Big)}_{\text{temporal objective; }r^s\text{ built from micro }q,\ c}\quad\text{s.t.}\quad \underbrace{\text{C1–C6}}_{\text{macro feasible set}},\ \underbrace{\text{C7}}_{\text{temporal }\lambda_b\text{ caps}},\ \text{C8}.$$

- **Micro** supplies $q$ (hence the scenario distribution $F_e$ and the costs $c$, net of fee and spread).
- **Macro** supplies the feasible set, including the CVaR constraints evaluated on the same scenarios.
- **Temporal** supplies the annualized objective, the $\lambda_b$ caps and the rolling treasury loop.

**Solver.**
- CVXPY with Clarabel (exponential-cone support); SCS as fallback.
- Only groups with candidates enter the objective, and solves are warm-started.
- Target: < 1 s per solve. The main test run has ≈ 26k grid points, of which many have no candidates; ablations run on a 60-min grid.
- Infeasible solve → skip trading at $t$ and log it.
- Compute: local CPU (no accelerator needed).

---

## 4. Experimental Design

### 4.1 Baselines

**Probabilistic** (event-level, evaluated on the same snapshots):

| ID | Forecast |
|---|---|
| P0 | Raw market mid |
| P1 | Bias-corrected market (§3.1.1) |
| P2 | Private model only |
| P3 | Constant-weight blend (one $w$ per bucket, fitted on validation) |
| P4 | **Full EB fusion** with $w(\mathbf z)$ |

**Strategy** (same data, execution simulator, fees and test window):

| ID | Strategy |
|---|---|
| S0 | Cash (null) |
| S1 | P2 + independent single-bet Kelly (full and ½), no portfolio constraints except cash |
| S2 | P1 + independent ½ Kelly (pure "market-bias" strategy) |
| S3 | P3 + independent ½ Kelly |
| S4 | P4 + flat \$ stake per candidate (no Kelly) |
| S5 | P4 + simultaneous Kelly, no risk constraints (C1–C6 off, cash only) |
| S6 | P4 + mean–variance (Markowitz) with the same caps |
| **S\*** | **Full system** (P4 + CSK + treasury) |

### 4.2 Ablations (one component removed from S\* at a time; pre-registered)

| ID | Ablation |
|---|---|
| A1 | No liquidity terms in $w(\mathbf z)$ |
| A2 | No OFI terms in $w(\mathbf z)$ |
| A3 | No market bias correction |
| A4 | Independence: $\rho_b=0$ (C5 still on, but scenarios independent) |
| A5 | No HHI constraint (C3) |
| A6 | No bucket caps (C2) |
| A7 | No annualization ($\tau_g\equiv1$) |
| A8 | Uniform $\lambda=0.5$ instead of ERR-calibrated $\lambda_b$ |
| A9 | No no-trade band |
| A10 | Fill at mid; latency 0 / 1 / 5 min |
| A11 | Participation cap $\pi\in\{1\%,5\%,10\%,25\%\}$ |
| A12 | Re-optimization every 15 / 60 / 240 min |
| A13 | $\rho_b\times\{0,1,2\}$; A13b edge-oriented factor (stress) |
| A14 | Edge thresholds $\Delta_{\min}\times\{0.5,1,2\}$ |
| A15 | Extension: discretionary exit when the edge reverses beyond the cost of crossing |
| LOBO | Leave-one-bucket-out portfolio (bucket contribution) |
| NC | Weather "new cities" (LAX/DEN/PHIL) traded with parameters frozen from the four core cities |

### 4.3 Metrics

**Predictive (RQ1):**
- Log loss and Brier score, with Murphy decomposition (reliability / resolution / uncertainty).
- Reliability diagrams and ECE.
- Ranked probability score (RPS) for ordinal ladders.
- Event-level paired loss differentials, tested with date-clustered Diebold–Mariano-type t-tests.

**Edge (RQ1c, RQ3):**
- Predicted vs. realized net edge per dollar; ERR by bucket and by τ.
- Hit rate, edge decay vs. time-to-resolution, average fee and spread paid.

**Portfolio (RQ2–4):**
- Annualized log growth (primary), total return, daily-NAV Sharpe and Sortino.
- Max drawdown and its duration, Calmar ratio.
- Realized CVaR$_{95/99}$ of daily returns; VaR backtest (Kupiec POF, Christoffersen independence).
- Time series of true HHI and effective number of buckets; capital utilization; turnover.
- Fill rate and slippage; fees as a % of gross P&L.
- Capacity curve (log growth vs. bankroll from \$10k to \$1M).
- Distribution of the separability gap $\Gamma_t$.

**Primary endpoints** (fixed before the test is unlocked):
- (i) Δ log loss of P4 vs. P0 on test events;
- (ii) annualized log growth of S\* vs. S0 (and vs. S5);
- (iii) max drawdown of S\* vs. S5.

### 4.4 Statistical controls

- **Uncertainty.** Stationary block bootstrap by trading day (mean block 5 d) for CIs on growth, Sharpe and drawdown.
- **Multiple testing.** Count all configurations tried (logged automatically). Report the **Deflated Sharpe Ratio** (Bailey & López de Prado) and Hansen's SPA test for "best ablation beats S\*".
- **Power caveat.** A 9-month test with heavy clustering (sports nights) gives wide intervals; reported as such (§7).

---

## 5. Validation Protocol & Look-Ahead Prevention

### 5.1 Time splits (by resolution time, per inner bucket)

| Split | Window | Used for |
|---|---|---|
| Train (expanding) | Series start → 2025-06-30 | Private models, market bias correction |
| Validation | 2025-07-01 → 2026-02-28 | Fusion $w(\mathbf z)$ (on out-of-fold predictions), ERR → $\lambda_b$, $\rho_b$, thresholds, caps, κ, solver settings |
| Depth calibration | 2026-01-08 → 2026-02-28 (inside validation) | Predexon proxy validation, $\pi_B$ |
| **Test (locked)** | **2026-03-01 → 2026-11-30** | One final run of S\*, baselines and pre-registered ablations |

Buckets whose history starts late (BTC 2025-04, sports 2025) train on what exists. Buckets with no validation events (House races) use pre-registered priors: fusion weight from the Politics/hierarchical prior and $\rho$ from the structural prior. They are reported as a **case study**, not a statistically powered result.

### 5.2 Walk-forward refits

- Private models and market calibration are refit **monthly** on an expanding window. Hyperparameters are frozen after validation; refits in test only update parameters.
- **Purging:** a training sample is admissible at refit time $R$ only if its `settlement_ts` < $R$.
- **Embargo:** an additional 24 h, or the series' settlement lag if larger.
- **Grouped folds:** events in the same date-cluster never straddle a fold boundary.

### 5.3 Point-in-time rules by source

| Data | Admissible at decision time $t$ iff | Forbidden fields |
|---|---|---|
| Kalshi bars | `end_period_ts ≤ t` | — |
| Kalshi trades | `created_time ≤ t` | — |
| Kalshi market metadata | Field known at listing (strike, rules) | `result`, `settlement_value`, `expiration_value`, final `volume`/`open_interest`, `settlement_ts`; `close_time` if `can_close_early` |
| Fees | Fee-change effective time ≤ $t$ | Today's fee applied to past trades |
| FRED/ALFRED | Vintage `realtime_start ≤ t` | Latest revised series |
| Weather forecasts | Model run time + dissemination lag ≤ $t$ | Analysis / reanalysis values |
| Observations | Report time ≤ $t$ | — |
| Injury reports | Scheduled publication time ≤ $t$ | — |
| Polls | Public release date ≤ $t$ | Field dates |
| FEC | Filing receipt date ≤ $t$ | Coverage-period end date |
| Elo / ratings | Games final before $t$ | — |

**Survivorship.** The universe at $t$ is every market whose `open_time ≤ t`, including those later voided or settled 50/50. Markets created after $t$ do not exist at $t$.

### 5.4 Leakage tests (automated, in CI)

1. **Time-travel invariance.** For random $(i,t)$, recompute features after deleting all raw rows with timestamp $>t$. Features must be bit-identical.
2. **Shuffle-future test.** Permute all post-$t$ data. Decisions at $t$ must not change.
3. **Label-permutation placebo.** Permute outcomes within buckets. The strategy's expected net growth must be ≤ 0 (fees make it negative).
4. **Future-field lint.** A static check that feature code never references the forbidden fields in §5.3.

### 5.5 Pre-registration and freeze

Before test is unlocked:
- run `git init` (the project is not yet under version control);
- commit `configs/frozen_test.yaml` (all hyperparameters, metrics, ablation list, seeds);
- record the commit hash in the report.

The test runs exactly once per pre-registered configuration. Any later change is reported as post-hoc.

### 5.6 Design-constraint enforcement

- An import-linter rule: modules under `features/`, `models/` and `fusion/` may not import `validation/depth/`.
- A unit test asserts that the feature schema contains only fields derivable from `bars_1m` (best bid/ask OHLC, trade price/volume/OI) and `trades`.

### 5.7 Regime changes handled explicitly

- **Weather settlement source** changed from NWS CLI to The Weather Company in 2026; the exact date comes from the rules text. Handled with a regime indicator and a separate PIT/ERR check before and after the change.
- **Series fee changes:** point-in-time multipliers.
- **Sub-cent ticks and fractional contracts:** both are parsed and handled.
- **Kalshi archive cutoff moves:** live/historical routing.

---

## 6. Phased Implementation Plan

Week 1 starts Mon 2026-12-07. The core plan is **6 weeks**, followed by buffer weeks 7–8. If the deadline turns out to be 5 weeks, apply the descoping ladder at the end of this section.

| Phase / Week | Work | Deliverables | Gate |
|---|---|---|---|
| **P0** (Dec 7–8) | Repo scaffold, `git init`, env (Python 3.11, `uv`), configs, taxonomy YAML; ToS notes; **owner obtains FRED, FEC and Predexon free keys** | Running skeleton; `taxonomy.yaml` | Keys available |
| **P1** (W1: Dec 7–13) | Kalshi collector: series/events/markets (live + historical), 1-min bars (chunked ≤ 5k), trades within decision windows, fee history; integrity checks; **Predexon pilot** (December quota) | `data/clean/*` Parquet; data report (counts, coverage, gaps); pilot Go/No-go memo | Integrity checks pass; Σtrades = volume within 0.5% |
| **P2** (W2: Dec 14–20) | External pipelines in priority order: Weather → BTC/Equity → Econ → NBA/MLB → Politics; as-of store; liquidity/OFI feature library; leakage tests 1–4 | Feature store keyed by (ticker, t); CI leakage tests green | Time-travel test passes |
| **P3** (W3: Dec 21–27) | Private models per bucket; walk-forward out-of-fold predictions; market bias calibration; predictive evaluation on validation (P0–P3) | Model cards per bucket; validation scorecard | Each bucket has OOF predictions (a bucket may still be "market-only") |
| **P4** (W4: Dec 28–Jan 3) | EB fusion $w(\mathbf z)$; coherence projection; ρ estimation (PIT-ICC); cross-bucket dependence check; ERR → $\lambda_b$; **Predexon main validation** (January quota) → $\pi_B$, proxy correlations | Fusion report (sign tests H1b); ρ table; λ table; depth-validation memo | P4 ≥ P1 in validation log loss, otherwise reported |
| **P5** (W5: Jan 4–10) | Scenario engine; CSK in CVXPY; treasury/execution simulator with fees, latency, partial fills, settlement; unit and property tests (e.g., Kelly single-bet recovery, CVaR LP vs. Monte Carlo); tune caps, κ, α and thresholds on validation | End-to-end validation backtests; tuning log (trial count) | Smoke tests pass; solve time < 1 s median |
| **P6** (W6: Jan 11–17) | Freeze config → single **test** run of S\*; baselines S0–S6, ablations A1–A15, LOBO, NC; capacity curve; DSR/SPA/bootstrap | Results tables and figures | — |
| **P7** (W7–8: Jan 18–31, buffer) | Write-up, reproducibility package (one-command rebuild from raw), slides | Final report, code, slides | — |

**Descoping ladder** (applied in order if behind schedule):
1. Re-optimize every 60 min.
2. Drop MLB (keep NBA).
3. Drop Approval.
4. Restrict ablations to A1, A2, A4, A7, A8, A10 and A11.
5. Replace 1-min bars with 15-min aggregates for non-sports buckets.
6. Treat House races as a qualitative case study only.

---

## 7. Risks & Limitations

**Data**
- **Free-source fragility:** `nba_api`, `yfinance` and scraping-based sources (RCP, injury PDFs) are unofficial, rate-limited and subject to ToS. Mitigation: low request rates, caching, backup sources, and documented fallbacks per bucket.
- **Predexon:** history begins in 2026-01, with an outage on 2026-03-12/14. The free tier (1,000 req/month) supports only a small stratified sample, so proxy validation is indicative. Failing G1–G3 → fixed $\pi=5\%$ and internal-only proxy checks.
- **Basis risk:**
  - BTC settles on CF Benchmarks BRTI; features use Coinbase/Binance.
  - Weather switched settlement source in 2026.
  - Approval settles on RCP, whose inclusion rules are only approximated.
- **Point-in-time gaps:**
  - MLB probable pitchers.
  - Possibly Cleveland Fed nowcast vintages.
  - Open-Meteo Previous Runs (probably 2024+; MOS archive used before that).
- **Small samples:** Economics (≤ 67 events per series, 29 FOMC), House races (one night), Approval (267 weeks). These buckets will often carry λ_b ≈ 0 or w ≈ 0; that outcome is an honest result, not a failure.
- **Redistricting:** mid-decade redistricting in 2025–26 weakens the House model's historical priors.

**Methodology**
- **Separable annualized objective** is an approximation of joint log wealth. It is monitored by $\Gamma_t$.
- **Single Gaussian factor per bucket:** thin tails, no cross-bucket factor in the main run, and ρ estimates are noisy (especially with few clusters). Mitigations: ρ×2 stress (A13), a t-copula robustness run if time permits, the cross-bucket check (§3.2.6).
- **EB fusion** assumes conditionally independent Gaussian logit errors and identifies only the variance ratio.
- **Trade-sign OFI is not order-book OFI** (Cont–Kukanov–Stoikov needs depth updates, which the design constraint forbids). Logit-Amihud is a nonstandard adaptation for bounded prices.
- **Winner's curse** is only partly addressed by ERR. Thresholds and ERR are estimated on the same validation set, which leaves residual optimism; the λ lower confidence bound mitigates this.

**Execution realism**
- Minute bars have no ask **size**, so fills at the best ask for large orders can be optimistic. Mitigations: the participation cap (Predexon-calibrated where possible), the worse-of-open/close fill price, and partial fills.
- There is no queue position, no market impact on the observed price path (our trades are assumed not to move the market), and no live API latency or outages.
- The \$100k bankroll will bind in thin buckets (index ranges, approval); the capacity curve makes this explicit.

**Statistical**
- The test window (9 months) is short and dominated by sports volume, so CIs will be wide.
- Many design choices increase overfitting risk; addressed by DSR, the pre-registration freeze and SPA.

**Scope and compliance**
- Ten inner buckets in ≤ 8 weeks is ambitious; the descoping ladder in §6 applies.
- This is a **research backtest only**: no live trading, no investment advice. No credentials are committed (keys live in `.env`, which is gitignored). API terms and rate limits are respected.

---

## Appendix A — Decision & Assumption Log

Items marked **[Owner]** were confirmed by the project owner. Everything else is a planning decision or assumption made while completing the concept note, and each can be changed.

### Confirmed by owner
- **[Owner] O1** All five macro buckets in scope (Sports: NBA+MLB; Weather; Economics; Financials: equity ranges + BTC hourly; Politics: House 2026 + approval).
- **[Owner] O2** Timeline 5–8 weeks (6-week core plus buffer).
- **[Owner] O3** Simulated bankroll \$100k, plus a capacity curve.
- **[Owner] O4** Free external data only. No sportsbook odds; Predexon free tier only.
- **[Owner] O5** (2026-12-08) The bucket build-out stops at three inner buckets for now: weather city highs, NBA game winners and BTC daily 17:00 ET. Each sits in its own macro bucket (Weather, Sports, Financials). This narrows O1 for the current phase. Economics and Politics are not built. Deferred to the next rerun that is needed anyway: per-bucket seeds for the randomized PIT used in ρ estimation (§0.4.1). *Superseded by O6.*
- **[Owner] O6** (2026-12-08) Add a fourth, long-horizon inner bucket: FOMC rate decisions (`KXFEDDECISION`) in the Economics macro bucket (§0.5). Politics is still not built. The per-bucket PIT seeds from O5 were not added in the four-bucket run.

### Data decisions
- **D-D1** The inner-bucket list and series tickers in §2.1.2 (selected for recurring structure and sample size). BTC is placed in Financials even though Kalshi labels it Crypto.
- **D-D2** Decision windows (§2.1.4); notably **sports are pre-game only** (no in-game trading).
- **D-D3** Trades collected only from open to (end of decision window + 60 min); BTC strikes limited to ±2.5% of spot at listing.
- **D-D4** Self-imposed ~8 req/s collection rate (Kalshi does not publish unauthenticated limits).
- **D-D5** LAX/DEN/PHIL weather excluded from the core universe and used as an out-of-sample robustness test.
- **D-D6** Equity-range decisions only at completed hourly bars, because free intraday index data is hourly and only about 2 years deep.
- **D-D7** Free proxies chosen where the settlement source is paid or unavailable (Coinbase/Binance for BRTI, Treasury bills for fed funds futures, reconstructed RCP average).
- **D-D8** Predexon: sub-cent endpoint only; pilot Go/No-go thresholds G1–G3 (80% coverage, 90% quote match, ≥ 1 snapshot per 5 min); January quota for the main validation; fallback $\pi=5\%$.

### Micro decisions
- **D-M1** Fusion in logit space; the logistic form of $w(\mathbf z)$ is derived from Gaussian EB; only the ratio is identified (no absolute-variance claims).
- **D-M2** The "bias correction" in the concept note is implemented as per-bucket Platt-style recalibration of the market (slope, intercept, horizon term) with hierarchical shrinkage.
- **D-M3** "Model historical accuracy" is implemented as bucket-level model-noise parameters $\delta_b$ with a hierarchical prior. Fitting uses out-of-fold likelihood with per-event weighting and hourly snapshot sampling.
- **D-M4** OFI is defined from Kalshi's recorded `taker_side` (trade-sign imbalance). A **disagreement-aligned** version is added to target adverse selection.
- **D-M5** Amihud is computed on the logit scale (raw version kept for robustness).
- **D-M6** Coherence projection after fusion (isotonic for ladders, renormalization for exclusive buckets).
- **D-M7** Candidate filters: price band [0.03, 0.97], spread cap, edge threshold, one direction per market. Thresholds are tuned on validation.
- **D-M8** Fees: θ = 0.07 taker coefficient with point-in-time series multipliers; order-level rounding up to the cent (conservative). We never act as maker, so maker fees are irrelevant.

### Macro decisions
- **D-R1** Exposure is measured as liquidation value (mark-to-bid) for held positions plus cost for new purchases, normalized by NAV.
- **D-R2** A **convex HHI surrogate** ($\sum_B x_B^2\le\text{HHI}_{\max}G^2$) replaces the non-convex textbook HHI inside the optimizer. True HHI is reported ex post.
- **D-R3** The one-factor model works at the **event** level (Gaussian copula plus inverse CDF of our posterior event distribution). Intra-event dependence is handled exactly.
- **D-R4** **Natural orientation** of the factor (warmer / higher / Democratic / home), not trade-direction orientation. The edge-oriented version is kept as a stress test (A13b).
- **D-R5** ρ is estimated as the intraclass correlation of probit-PIT residuals within (bucket, date) clusters by REML, with shrinkage. **House ρ comes from a structural prior** (single cluster).
- **D-R6** Inner-bucket factors are independent in the main run; a cross-bucket check triggers a shared macro factor in a robustness run.
- **D-R7** CVaR (Rockafellar–Uryasev LP) at α = 0.975 per bucket and 0.99 for the portfolio. Default caps in Appendix B.

### Temporal decisions
- **D-T1** τ is measured to the expected **settlement payout** (expiration + historical settlement lag), not market close.
- **D-T2** Resolution windows {≤1h, 1–6h, 6–24h, 1–3d, 3–14d, 14–60d, >60d}; $T_{\text{yr}}$ = 365 days.
- **D-T3** τ floored at 1 hour to avoid exploding annualization weights for 15-minute/hourly contracts.
- **D-T4** Held positions enter the objective and the constraints at their current mark (forward returns), so new purchases account for existing exposure.
- **D-T5** ERR is per-dollar (unit-stake) and conditional on triggered trades, shrunk toward the macro bucket, with an 80% lower confidence bound from a day-block bootstrap. $\lambda_b\in[0,1]$ enters only as a position cap; no extra global half-Kelly cap (tested in A8).
- **D-T6** "首期持有至结算" is interpreted as "V1 holds to settlement" (no discretionary exits; exits are an extension, A15).
- **D-T7** NAV for sizing is mark-to-bid (conservative); mid-marked NAV is also reported.
- **D-T8** Re-optimization every 15 minutes (60 min for ablations). No-trade band: 0.1% NAV absolute or 25% relative; \$1 minimum order.
- **D-T9** Hard limits = 1.5 × soft caps or CVaR > 1.25 κ; forced sells at the bid, largest CVaR contributor first.
- **D-T10** Execution: 1-minute latency; fill at the worse of next-bar open/close; ex ante participation cap on trailing 60-min volume; ex post fill check on the next 5 minutes of prints; partial fills allowed.
- **D-T11** Cash earns 0% (any interest Kalshi pays on balances is ignored; this is neutral to relative comparisons).
- **D-T12** Solver: CVXPY + Clarabel; S = 2,000 antithetic scenarios; the separability gap Γ is monitored.

### Validation and experiment decisions
- **D-V1** Split dates: train ≤ 2025-06-30; validation 2025-07-01 → 2026-02-28; **test 2026-03-01 → 2026-11-30**. The Predexon window sits inside validation, so depth data never touches test calibration.
- **D-V2** Monthly walk-forward refits with purging (settled before refit) and a 24-hour (or settlement-lag) embargo; date-cluster-grouped folds.
- **D-V3** House races and new weather cities are reported as pre-registered case studies or robustness checks, not as powered tests.
- **D-V4** Primary endpoints, baselines S0–S6 / P0–P4 and ablations A1–A15 are pre-registered in a frozen config before the test is unlocked.
- **D-V5** Statistical controls: day-block bootstrap, Deflated Sharpe Ratio, Hansen SPA, Kupiec/Christoffersen tests.

### Environment assumptions
- **D-E1** Compute is the local Mac CPU. No accelerator is needed. The separate ECE 661 TPU workspace belongs to another course allocation and is **not** used for this project.
- **D-E2** Python 3.11 stack: `polars`/`duckdb`/`pyarrow`, `lightgbm`, `scikit-learn`, `statsmodels`, `cvxpy`+`clarabel`, `scipy`, `matplotlib`, `httpx`+`tenacity`, `pytest`, `import-linter`.
- **D-E3** The research backtest only; no Kalshi account, no live orders.

### Added during the two-bucket extension (v1.2; details in §0.3)
- **D-N1** Second inner bucket = NBA game winners (`KXNBAGAME`), in the Sports macro bucket.
- **D-N2** Schedule and results come from the ESPN public scoreboard, fetched per date. Not used: ESPN embedded odds (no timestamp, and they amount to sportsbook data); injury and lineup feeds (no free point-in-time source).
- **D-N3** Private model: 538-style Elo (K 20, home advantage 100, carry-over 0.75 → 1505, MOV multiplier) plus rest and back-to-back features, in a monthly walk-forward logistic regression. A game's result counts as known 2.5 h after scheduled tip.
- **D-N4** Decision window = market open → scheduled tip. Trades are collected until expected expiration − 2 h. Preseason games and the 4 unjoinable (likely postponed) January 2026 games are excluded.
- **D-N5** Scheduled close = tip + 3 h, used for every duration, τ feature and payout estimate. The archived `close_time` of settled sports markets is the actual close and must never feed decisions.
- **D-N6** Event orientation away = 0, home = 1. The ρ snapshot is 2 h before the last decision time, with game-date clusters.
- **D-N7** λ and payout lag are set per bucket. No macro shrinkage of ERR while each macro bucket holds a single inner bucket.
- **D-N8** Whenever any λ = 0, the ablations run on a clearly labelled diagnostic base with λ = 0.5. The pre-registered S\* is still reported as is.
- **D-N9** Runtime: one BLAS thread per worker process, with backtests run in parallel. The CVaR relaxation uses the exact discrete tail mean.

### Added during the three-bucket extension (v1.3; details in §0.4)
- **D-B1** Third inner bucket = BTC daily 17:00 ET above/below (`KXBTCD`, tickers ending `17`), in the Financials macro bucket. Rejected: CPI (65 events), S&P 500 ranges (thin trading, no official free intraday index), BTC hourly (each event lives 1 h), Deribit DVOL (offshore venue).
- **D-B2** External data = Coinbase Exchange public BTC-USD 5-minute candles, key-less. This replaces the Coinbase/Binance pair in D-D7. Kalshi settles on CF Benchmarks BRTI; Coinbase is a proxy, and its basis and result agreement are measured in `btc_integrity.json`.
- **D-B3** Private model = Student-t on log(S_T/S_t) with a HAR-style log-scale (1 h / 24 h / 7 d realized variance, log horizon and its square, weekend flag). Fitted by MLE on every 17:00 ET settlement since 2022-01-10 at h = 1…24 h, refit monthly with a 2-day embargo.
- **D-B4** Decision window = settlement − 24 h → settlement − 1 h, matching the model's training horizons. Friday weekly events (listed 7 days early) are traded only in their last 24 h. This replaces the BTC row of §2.1.4.
- **D-B5** Markets with zero lifetime volume are not downloaded. They enter as quote-less rows (posterior = model fallback, never a trade candidate), so every ladder stays complete. This replaces D-D3's ±2.5% strike filter.
- **D-B6** Ladder events are generalized in the code: each market pays on a category interval [cat, cat_hi]. A ladder's event distribution is the isotonic-projected survival function, and the same projection gives ladder coherence. Partition events are unchanged.
- **D-B7** Risk wiring: orientation = higher price; ρ snapshot 6 h before settlement; ρ clusters = ISO week, because daily clusters would be singletons with one event per day.
- **D-B8** Kalshi rate limit, measured: a token bucket of 600 units, 50 per live or candlestick request, 10 per historical-trades page, refill ≈ 250 units/s. The client paces by request cost and syncs to `x-ratelimit-remaining`. This replaces D-D4.
- **D-B9** Fees: `KXBTCD` is `quadratic` with multiplier 1 and has no fee changes (checked 2026-12-07), so θ = 0.07 applies unchanged.
- **D-B10** Compute: with the owner's approval, heavy collection and the three-bucket calibrate/test stages run on the Duke Lighthouse server. It uses a CPython 3.12.4 venv with the same package versions as the Mac and 16 worker processes. This amends D-E1. Only code and derived Parquet files are transferred; no credentials.
- **D-B11** End-of-data settlement (bug fix): positions still open after the last snapshot are paid out at their own settlement times, with no new decisions. Before the fix, the final day's positions stayed marked at the bid, so final NAV and cash-flow P&L disagreed. This mattered most for BTC-only, where $5.1k was left open. Test: `test_positions_open_at_end_of_data_are_settled`.

### Added during the four-bucket extension (v1.4; details in §0.5)
- **D-F1** Fourth inner bucket = FOMC rate decisions (`KXFEDDECISION`), in the Economics macro bucket, chosen by the owner as the long-horizon bucket (O6). Each meeting is a five-category partition C26/C25/H0/H25/H26.
- **D-F2** Data window: meetings 2023-01 → 2026-11; only the last 91 days before close are downloaded. Decision window = close − 90 d → close − 1 h. This replaces the Economics row of §2.1.4 for this series.
- **D-F3** Events with fewer than five markets (six in 2023–2024) train calibration and fusion but are never traded, because they are not full partitions.
- **D-F4** External data = FRED `DTB4WK`, `DTB3`, `DTB6`, `DFEDTAR`, `DFEDTARU`, `DFEDTARL` (fredgraph CSV, key-less) and the Federal Reserve meeting calendars (scheduled meetings only). A FRED value for day d is available at 21:00 UTC on the next business day.
- **D-F5** A decision counts as known at 20:00 UTC on the meeting day (after the 2 pm ET statement in both summer and winter time). The label is the change in the target midpoint (range midpoint from 2008-12-16, else the target) from the day before to two days after the meeting, bucketed at ±12.5 bp and ±37.5 bp.
- **D-F6** Private model = ordered logit on T-bill-minus-target spreads (4-week, 3-month, 6-month), the 4-week spread only when no meeting is in between, the number of meetings in between, the sign of the last decision and log horizon. Fitted on scheduled meetings since 2001-08, one row per day within 90 days, each meeting weighted equally, L2 penalty 0.01; walk-forward by month with a 2-day embargo.
- **D-F7** Look-ahead rule for long-lived markets: all walk-forward fits (model, calibration, fusion) are indexed by the month of the decision time t, not by the meeting month. Test: `test_fomc_features_are_point_in_time`.
- **D-F8** Risk wiring: orientation = tighter policy; ρ snapshot 24 h before close; ρ clusters = events (singletons). With 7 events ρ is not identified and falls back to 0.
- **D-F9** Fees: `quadratic_with_maker_fees`, multiplier 1, no fee changes (checked 2026-12-08). The backtest only takes liquidity, so θ = 0.07 applies.
- **D-F10** `expiration_value` is text for this series ("Hike 0bps"); non-numeric values are stored as missing. Results come from the `result` field as for every bucket.
- **D-F11** D-T11 (cash earns 0%) is kept. It matters more for long holds; for the test FOMC-only book it understates foregone interest by about $0.1k (§0.5.1).

---

## Appendix B — Default Hyperparameters (tuned on validation only)

| Parameter | Default | Tuning grid |
|---|---|---|
| Re-opt interval Δt | 15 min | {15, 60, 240} (ablation) |
| Scenarios S | 2,000 (antithetic) | {1k, 2k, 5k} for convergence check |
| $u^{\text{mkt}}, u^{\text{evt}}$ | 2%, 4% NAV | ×{0.5, 1, 2} |
| $u_b, U_B$ | 15%, 30% NAV | ×{0.67, 1, 1.5} |
| $G$, $\kappa_{\text{cash}}$ | 0.8, 0.02 | {0.6, 0.8, 0.95} |
| HHI$_{\max}$ | 0.35 | {0.25, 0.35, 0.5} |
| CVaR α (bucket / portfolio), κ | 0.975 / 0.99; 3% / 8% NAV | κ×{0.5, 1, 2} |
| $\Delta_{\min,b}$ | 1.0¢ | {0.5, 1, 2, 3}¢ |
| $s_{\max,b}$ | 6¢ | {3, 6, 10}¢ |
| Price band | [0.03, 0.97] | fixed |
| $\pi_B$ | Predexon-calibrated; fallback 5% | {1, 5, 10, 25}% (ablation) |
| No-trade band | 0.1% NAV abs / 25% rel | {0, default, 2×} |
| ERR shrinkage $n_0$; LCB level | 200 trades; 80% | {50, 200, 500}; {50, 80, 90}% |
| τ floor | 1 h | {0.25, 1, 4} h |

---

## Appendix C — Repository Layout

```
Prediction Market/
├── PLAN.md
├── configs/            taxonomy.yaml, buckets/*.yaml, frozen_test.yaml
├── src/pm/
│   ├── ingest/         kalshi.py (live/historical routing), external/<bucket>.py
│   ├── store/          parquet/duckdb schemas, manifest, as-of joins
│   ├── features/       liquidity.py, ofi.py, domain/<bucket>.py
│   ├── models/         <bucket>.py (private models), market_calib.py
│   ├── fusion/         eb_fusion.py, coherence.py
│   ├── risk/           taxonomy.py, factor.py (PIT-ICC, scenarios), cvar.py
│   ├── optimizer/      csk.py (CVXPY program)
│   ├── backtest/       treasury.py, execution.py, settlement.py
│   ├── eval/           metrics.py, stats.py (bootstrap, DSR, SPA, Kupiec)
│   └── validation/depth/  predexon.py   (firewalled; not importable by models)
├── tests/              leakage/, unit/, property/
├── notebooks/          exploration only (no results generated here)
├── data/               raw/ clean/ features/   (gitignored)
└── reports/            figures/, tables/, final_report.md
```

---

## Appendix D — Sources Consulted

- Kalshi API docs: [index](https://docs.kalshi.com/llms.txt), [Historical Data](https://docs.kalshi.com/getting_started/historical_data.md), [API Environments](https://docs.kalshi.com/getting_started/api_environments.md), [Rate Limits](https://docs.kalshi.com/getting_started/rate_limits.md), [Fee Rounding](https://docs.kalshi.com/getting_started/fee_rounding.md), [Get Series (fee types)](https://docs.kalshi.com/api-reference/market/get-series.md); [Kalshi fee schedule (PDF)](https://kalshi.com/docs/kalshi-fee-schedule.pdf); live endpoint probes on 2026-12-06.
- Predexon: [Orderbook History (Sub-Cent)](https://docs.predexon.com/api-reference/kalshi/orderbooks-subcent), [Orderbook History](https://docs.predexon.com/api-reference/kalshi/orderbooks), [Changelog](https://docs.predexon.com/changelog), [Rate limits / plans](https://docs.predexon.com/rate-limits), [Historical orderbook guide](https://predexon.com/blog/kalshi-historical-orderbook-data-guide).
- Weather: [IEM API](https://mesonet.agron.iastate.edu/api), [IEM MOS archive](https://mesonet.agron.iastate.edu/mos/), [IEM CLI JSON](https://www.mesonet.agron.iastate.edu/json/cli.py?help), [Open-Meteo Historical Forecast API](https://open-meteo.com/en/docs/historical-forecast-api), [Open-Meteo Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api).
- Economics: [Cleveland Fed inflation nowcasting](https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting); FRED/ALFRED API.
- Crypto and volatility: [Deribit `get_volatility_index_data`](https://docs.deribit.com/api-reference/market-data/public-get_volatility_index_data), [Binance public data](https://github.com/binance/binance-public-data/), [Cboe VIX historical data](https://www.cboe.com/tradable_products/vix/vix_historical_data).
- Sports: [`nbainjuries`](https://pypi.org/project/nbainjuries/), [`nba-injury-report`](https://pypi.org/project/nba-injury-report/); The Odds API reviewed but **excluded** (paid historical access; free-data decision O4): [historical odds](https://the-odds-api.com/historical-odds-data/).
- Politics: [Kalshi approval contract terms](https://kalshi-public-docs.s3.amazonaws.com/contract_terms/APPROVE.pdf), [FiveThirtyEight generic-ballot archive mirror](https://datahub.io/fivethirtyeight/congress-generic-ballot), [Silver Bulletin generic ballot](https://www.natesilver.net/p/generic-ballot-average-2026-nate-silver-bulletin-congress-polls).
- Methods: Gneiting et al. (2005) EMOS; Vasicek (2002) one-factor credit model; Rockafellar & Uryasev (2000) CVaR; Kelly (1956), Thorp (2006); Amihud (2002); Cont, Kukanov & Stoikov (2014) OFI; Bailey & López de Prado (2014) Deflated Sharpe; Hansen (2005) SPA; Kupiec (1995), Christoffersen (1998).
