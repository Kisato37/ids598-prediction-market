# Four-bucket run — Weather (city highs) + Sports (NBA) + Financials (BTC 17:00 ET ladder) + Economics (FOMC decisions, long horizon)

Generated 2026-12-08 07:06. Validation 2025-07-01→2026-02-28, test 2026-03-01→2026-11-30. $100k, mark-to-bid NAV.

## Predictive accuracy — weather, validation
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.3420 | 0.1084 | 126514 | 5607 | nan | nan |
| P1_market_calibrated | 0.3380 | 0.1079 | 126514 | 5607 | -0.0039 | -4.9948 |
| P2_model | 0.3892 | 0.1219 | 126514 | 5607 | 0.0466 | 9.1178 |
| P3_constant_blend | 0.3376 | 0.1079 | 126514 | 5607 | -0.0044 | -7.0283 |
| P4_EB_fusion | 0.3375 | 0.1079 | 126514 | 5607 | -0.0045 | -7.2617 |

## Predictive accuracy — weather, test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.3195 | 0.1017 | 147672 | 6366 | nan | nan |
| P1_market_calibrated | 0.3167 | 0.1016 | 147672 | 6366 | -0.0029 | -3.4357 |
| P2_model | 0.3907 | 0.1227 | 147672 | 6366 | 0.0720 | 17.0961 |
| P3_constant_blend | 0.3167 | 0.1015 | 147672 | 6366 | -0.0029 | -5.0605 |
| P4_EB_fusion | 0.3167 | 0.1015 | 147672 | 6366 | -0.0028 | -5.0251 |

## Predictive accuracy — nba, validation
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.6199 | 0.2156 | 94701 | 1788 | nan | nan |
| P1_market_calibrated | 0.6233 | 0.2169 | 94701 | 1788 | 0.0033 | 1.7086 |
| P2_model | 0.6309 | 0.2202 | 94701 | 1788 | 0.0134 | 2.3761 |
| P3_constant_blend | 0.6231 | 0.2168 | 94701 | 1788 | 0.0035 | 1.5426 |
| P4_EB_fusion | 0.6225 | 0.2165 | 94701 | 1788 | 0.0030 | 1.3431 |

## Predictive accuracy — nba, test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.5481 | 0.1851 | 129781 | 1448 | nan | nan |
| P1_market_calibrated | 0.5516 | 0.1861 | 129781 | 1448 | 0.0023 | 2.1837 |
| P2_model | 0.5702 | 0.1931 | 129781 | 1448 | 0.0099 | 1.1424 |
| P3_constant_blend | 0.5525 | 0.1863 | 129781 | 1448 | 0.0015 | 0.7028 |
| P4_EB_fusion | 0.5526 | 0.1864 | 129781 | 1448 | 0.0017 | 0.7251 |

## Predictive accuracy — btc, validation
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.2822 | 0.0844 | 72581 | 4766 | nan | nan |
| P1_market_calibrated | 0.2772 | 0.0838 | 72581 | 4766 | -0.0073 | -4.0316 |
| P2_model | 0.2799 | 0.0843 | 72581 | 4766 | 0.0007 | 0.2927 |
| P3_constant_blend | 0.2754 | 0.0834 | 72581 | 4766 | -0.0072 | -4.3745 |
| P4_EB_fusion | 0.2754 | 0.0834 | 72581 | 4766 | -0.0073 | -4.4158 |

## Predictive accuracy — btc, test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.1938 | 0.0560 | 142031 | 9489 | nan | nan |
| P1_market_calibrated | 0.1884 | 0.0556 | 142031 | 9489 | -0.0064 | -3.8066 |
| P2_model | 0.1921 | 0.0560 | 142031 | 9489 | -0.0000 | -0.0384 |
| P3_constant_blend | 0.1874 | 0.0554 | 142031 | 9489 | -0.0066 | -5.3782 |
| P4_EB_fusion | 0.1874 | 0.0554 | 142031 | 9489 | -0.0067 | -5.3408 |

## Predictive accuracy — fomc, validation
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.1607 | 0.0367 | 24542 | 17 | nan | nan |
| P1_market_calibrated | 0.0903 | 0.0211 | 24542 | 17 | -0.0712 | -9.8281 |
| P2_model | 0.6450 | 0.2243 | 24542 | 17 | 0.5031 | 2.2464 |
| P3_constant_blend | 0.1631 | 0.0478 | 24542 | 17 | 0.0030 | 0.0971 |
| P4_EB_fusion | 0.1541 | 0.0446 | 24542 | 17 | -0.0078 | -0.3352 |

## Predictive accuracy — fomc, test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.1454 | 0.0404 | 39166 | 27 | nan | nan |
| P1_market_calibrated | 0.1179 | 0.0399 | 39166 | 27 | -0.0299 | -1.3288 |
| P2_model | 0.2311 | 0.0718 | 39166 | 27 | 0.0798 | 1.7445 |
| P3_constant_blend | 0.1184 | 0.0401 | 39166 | 27 | -0.0294 | -1.2785 |
| P4_EB_fusion | 0.1209 | 0.0408 | 39166 | 27 | -0.0271 | -1.1240 |

## nba_integrity.json
```
{
 "n_events": 1818,
 "n_markets": 3636,
 "events_joined_to_espn": 0.9372937293729373,
 "unjoined_examples": [
  "KXNBAGAME-25OCT10BOSTOR",
  "KXNBAGAME-25OCT10ORLPHI",
  "KXNBAGAME-25OCT10PHXBKN",
  "KXNBAGAME-25OCT10SACPOR",
  "KXNBAGAME-25OCT10UTASAS"
 ],
 "result_agrees_with_espn": 1.0,
 "markets_per_event": {
  "2": 1818
 },
 "espn_games": 10575,
 "espn_seasons": [
  2019,
  2020,
  2021,
  2022,
  2023,
  2024,
  2025,
  2026,
  2027
 ],
 "api_source_counts": {
  "historical": 2896,
  "live": 740
 },
 "actual_close_minus_tip_h": {
  "count": 3408.0,
  "mean": 2.75,
  "std": 0.25,
  "min": 2.17,
  "25%": 2.58,
  "50%": 2.74,
  "75%": 2.87,
  "max": 5.12
 },
 "expected_exp_minus_tip_h": {
  "count": 3408.0,
  "mean": 2.95,
  "std": 0.73,
  "min": -5.5,
  "25%": 3.0,
  "50%": 3.0,
  "75%": 3.0,
  "max": 9.0
 }
}
```

## nba_model_skill.json
```
{
 "n_games_oos": 5594,
 "logloss_model": 0.6161092270891305,
 "logloss_home_rate": 0.6870718823238875,
 "accuracy": 0.6585627457990705,
 "last_params": {
  "const": -0.1726,
  "elo_diff": 0.4286,
  "pd_diff": 0.2072,
  "rest_diff": 0.0933,
  "b2b_h": -0.2002,
  "b2b_a": 0.1315,
  "playoff": -0.0019
 }
}
```

## nba_fusion_coefficients.json
```
{
 "fusion_model_month": "2026-02",
 "coef": {
  "intercept": -0.6757,
  "z_spread": 0.089,
  "z_rel_spread": 0.0898,
  "z_logv60": -0.0224,
  "z_logv_open": -0.0356,
  "z_log_illiq": 0.0288,
  "z_ntr60": -0.0178,
  "z_stale_trade": 0.0243,
  "z_stale_quote": -0.0016,
  "z_ofi60": -0.0051,
  "z_absofi60": -0.0077,
  "z_logtau": 0.013,
  "z_extreme": 0.0561,
  "z_ofi_perp": 0.0071
 }
}
```

## btc_integrity.json
```
{
 "n_events": 698,
 "n_markets": 37945,
 "markets_per_event": {
  "40": 378,
  "49": 1,
  "50": 91,
  "59": 1,
  "60": 2,
  "70": 3,
  "80": 219,
  "87": 1,
  "100": 1,
  "130": 1
 },
 "strike_types": {
  "greater": 37945
 },
 "strikes_inferred": 24,
 "events_ladder": 1.0,
 "close_is_17_ET": 1.0,
 "results_monotone_in_strike": 1.0,
 "coinbase_vs_kalshi_result_agreement": 0.9989194887336935,
 "agreement_within_0.2pct_of_strike": 0.935126582278481,
 "n_markets_within_0.2pct": 632,
 "brti_minus_coinbase_bp": {
  "count": 694.0,
  "mean": 0.14,
  "std": 3.61,
  "min": -47.23,
  "25%": -1.2,
  "50%": 0.28,
  "75%": 1.71,
  "max": 13.91
 },
 "api_source_counts": {
  "historical": 33235,
  "live": 4710
 },
 "snapshot_rows": 952281,
 "in_window_rows": 909040,
 "target_dates": [
  "2025-01-01",
  "2026-11-30"
 ]
}
```

## btc_model_skill.json
```
{
 "n_oos": 34320,
 "nll_model": -2.8700194527783003,
 "nll_naive_gauss_rv24h": -2.683728752440872,
 "pit_cover_80": 0.7987762237762238,
 "pit_cover_95": 0.9553613053613054,
 "pit_cover_80_h<=3": 0.8261072261072261,
 "last_params": {
  "const": -0.1452,
  "log_rv1h": 0.1501,
  "log_rv24h": 0.0906,
  "log_rv7d": 0.1841,
  "log_h": 0.6671,
  "log_h2": -0.0237,
  "weekend": -0.3777,
  "theta_nu": 0.1055
 },
 "last_nu": 3.111255514735365
}
```

## btc_fusion_coefficients.json
```
{
 "fusion_model_month": "2026-02",
 "coef": {
  "intercept": -0.4835,
  "z_spread": 0.0277,
  "z_rel_spread": -0.027,
  "z_logv60": -0.0098,
  "z_logv_open": -0.0016,
  "z_log_illiq": -0.0052,
  "z_ntr60": -0.0092,
  "z_stale_trade": 0.0075,
  "z_stale_quote": 0.0316,
  "z_ofi60": -0.0041,
  "z_absofi60": -0.0104,
  "z_logtau": -0.0578,
  "z_extreme": -0.0343,
  "z_ofi_perp": -0.0061
 }
}
```

## fomc_integrity.json
```
{
 "n_events": 29,
 "n_markets": 135,
 "markets_per_event": {
  "5": 23,
  "3": 4,
  "4": 2
 },
 "events_partition_complete": 0.7931034482758621,
 "exactly_one_yes": 1.0,
 "close_before_2pm_ET_on_meeting_day": 1.0,
 "meeting_in_fed_calendar": 1.0,
 "kalshi_result_vs_fred_decision_agreement": 1.0,
 "disagreements": [],
 "listed_days_before_close": {
  "count": 29.0,
  "mean": 101.1,
  "std": 103.0,
  "min": 26.2,
  "25%": 42.2,
  "50%": 49.2,
  "75%": 121.2,
  "max": 394.2
 },
 "meetings": [
  "2023-05-03",
  "2023-06-14",
  "2023-07-26",
  "2023-09-20",
  "2023-11-01",
  "2023-12-13",
  "2024-01-31",
  "2024-03-20",
  "2024-05-01",
  "2024-06-12",
  "2024-07-31",
  "2024-09-18",
  "2024-11-07",
  "2024-12-18",
  "2025-01-29",
  "2025-03-19",
  "2025-05-07",
  "2025-06-18",
  "2025-07-30",
  "2025-09-17",
  "2025-10-29",
  "2025-12-10",
  "2026-01-28",
  "2026-03-18",
  "2026-04-29",
  "2026-06-17",
  "2026-07-29",
  "2026-09-16",
  "2026-10-28"
 ],
 "result_counts": {
  "H0": 20,
  "C25": 5,
  "H25": 3,
  "C26": 1
 },
 "api_source_counts": {
  "historical": 130,
  "live": 5
 },
 "snapshot_rows": 196079,
 "in_window_rows": 194984,
 "in_window_quote_coverage": 0.9999076847331063
}
```

## fomc_model_skill.json
```
{
 "n_meetings_oos": 150,
 "logloss_model": 0.7028989099882716,
 "logloss_base_rate": 1.027543482058607,
 "top_category_hit": 0.7739999999999999,
 "logloss_model_ex2022": 0.534966544903569,
 "logloss_base_ex2022": 0.7776625150327412,
 "training_meetings": 202,
 "last_params": {
  "s4": 0.0791,
  "s3": 0.9868,
  "s6": 1.9496,
  "s4_next": 0.0708,
  "n_between": -0.0552,
  "prev": 1.8366,
  "log_h": 0.0345
 }
}
```

## fomc_fusion_coefficients.json
```
{
 "fusion_model_month": "2026-02",
 "coef": {
  "intercept": -1.8483,
  "z_spread": 0.28,
  "z_rel_spread": -0.0452,
  "z_logv60": -0.1215,
  "z_logv_open": 0.099,
  "z_log_illiq": -0.0116,
  "z_ntr60": -0.1451,
  "z_stale_trade": 0.0704,
  "z_stale_quote": 0.1025,
  "z_ofi60": -0.0443,
  "z_absofi60": -0.0723,
  "z_logtau": -0.2027,
  "z_extreme": 0.1588,
  "z_ofi_perp": -0.019
 }
}
```

## tuned.json
```
{
 "rho": {
  "btc": {
   "rho": 0.0,
   "rho_se": 0.010890462951291707,
   "identified": true,
   "mean_eta": -0.06401082480333901,
   "sd_eta": 0.9288256937101467,
   "n_events": 243,
   "n_clusters": 35
  },
  "fomc": {
   "rho": 0.0,
   "rho_se": NaN,
   "identified": false,
   "mean_eta": -0.22780498030902904,
   "sd_eta": 0.7105195732192394,
   "n_events": 7,
   "n_clusters": 7
  },
  "nba": {
   "rho": 0.0048953592204627775,
   "rho_se": 0.011874693580447166,
   "identified": true,
   "mean_eta": 0.0134040575237243,
   "sd_eta": 1.021398184613578,
   "n_events": 894,
   "n_clusters": 122
  },
  "weather": {
   "rho": 0.012065645799625555,
   "rho_se": 0.021849451760259084,
   "identified": true,
   "mean_eta": 0.01235794392070717,
   "sd_eta": 0.9373275628114308,
   "n_events": 972,
   "n_clusters": 243
  }
 },
 "rho_used": {
  "btc": 0.0,
  "fomc": 0.0,
  "nba": 0.0048953592204627775,
  "weather": 0.012065645799625555
 },
 "payout_lag_h": {
  "btc": 0.060833333333333336,
  "fomc": 2.4169444444444443,
  "nba": -0.019166666666666665,
  "weather": 8.102777777777778
 },
 "err_validation": {
  "btc": {
   "n": 3493,
   "mean_realized": -0.00037581546361218466,
   "mean_predicted": 0.026197768044593384,
   "err": -0.014345323730345201,
   "err_se": 0.6396243793144751,
   "hit_rate": 0.8413970798740338,
   "n_days": 200
  },
  "fomc": {
   "n": 137,
   "mean_realized": -0.13393374658349214,
   "mean_predicted": 0.09255337851376166,
   "err": -1.4470973262588969,
   "err_se": 0.8916583662317634,
   "hit_rate": 0.7226277372262774,
   "n_days": 51
  },
  "nba": {
   "n": 5590,
   "mean_realized": -0.11734300615786877,
   "mean_predicted": 0.11840335492535482,
   "err": -0.9910446053817096,
   "err_se": 0.5316663722262834,
   "hit_rate": 0.2813953488372093,
   "n_days": 128
  },
  "weather": {
   "n": 9396,
   "mean_realized": 0.00791145275266314,
   "mean_predicted": 0.07138796571832016,
   "err": 0.11082333938299684,
   "err_se": 0.17718270883935586,
   "hit_rate": 0.7612813963388676,
   "n_days": 243
  }
 },
 "lambda": {
  "btc": 0.0,
  "fomc": 0.0,
  "nba": 0.0,
  "weather": 0.0
 },
 "validation_lambda1": {
  "final_nav": 58421.500000000444,
  "total_return": -0.4157849999999955,
  "ann_log_growth": -0.7847298713009173,
  "sharpe_daily_ann": -1.723785477848939,
  "max_drawdown": -0.49012727769485087,
  "cvar95_daily": 0.04686485624146341,
  "n_buys": 18616,
  "contracts": 1507964.0,
  "fees": 17873.04,
  "gross_bought": 645566.9299999999,
  "avg_exposure_frac": 0.05557814490664672,
  "days": 250.0
 }
}
```

## Test backtests
| run | ann_log_growth | max_drawdown | sharpe | fees | pnl_weather | pnl_nba | pnl_btc | pnl_fomc | avg_expo_weather | max_expo_weather | avg_expo_nba | max_expo_nba | avg_expo_btc | max_expo_btc | avg_expo_fomc | max_expo_fomc | true_HHI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S*_full | 0.0000 | 0.0000 | nan | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | nan |
| S1_model_only_indep_halfKelly | -13.3782 | -1.0000 | -3.2171 | 14168.8000 | -1719.1700 | -92791.6900 | -3781.6400 | -1703.3900 | 0.1817 | 0.8075 | 0.0780 | 0.7771 | 0.0792 | 0.7067 | 0.4992 | 0.9745 | 0.6449 |
| S2_mktcal_indep_halfKelly | -1.7482 | -0.8312 | -1.7637 | 19769.7700 | -4471.1500 | -65845.5600 | 5205.9300 | -8168.9700 | 0.0446 | 0.1279 | 0.0037 | 0.1639 | 0.0270 | 0.9677 | 0.3251 | 0.8641 | 0.7629 |
| S3_constblend_indep_halfKelly | -7.9120 | -0.9985 | -3.3645 | 19432.6800 | -1457.2200 | -93112.1100 | -1353.6200 | -3822.3700 | 0.0697 | 0.7265 | 0.0186 | 0.3621 | 0.2137 | 0.9578 | 0.5606 | 0.9795 | 0.6612 |
| D1 | -0.9560 | -0.6230 | -1.9658 | 22596.6900 | -8714.4200 | -47025.6900 | 5356.9300 | -1024.8500 | 0.0233 | 0.0765 | 0.0072 | 0.0693 | 0.0346 | 0.0800 | 0.0408 | 0.0964 | 0.3864 |
| D1+S5_no_risk_constraints | -6.7538 | -0.9966 | -2.9994 | 25418.4000 | -4478.9900 | -88930.2400 | -1102.5400 | -4877.6900 | 0.0678 | 0.5884 | 0.0175 | 0.3241 | 0.2630 | 0.9417 | 0.4488 | 0.9803 | 0.5965 |
| D1+A4_rho0 | -0.9325 | -0.6196 | -1.9486 | 22677.3500 | -8977.8100 | -46091.6800 | 5356.3700 | -823.4300 | 0.0229 | 0.0750 | 0.0072 | 0.0696 | 0.0345 | 0.0794 | 0.0415 | 0.0962 | 0.3894 |
| D1+A5_no_HHI | -0.9514 | -0.6244 | -1.9601 | 22562.0600 | -8690.5000 | -47072.7800 | 5366.5000 | -842.3600 | 0.0234 | 0.0771 | 0.0072 | 0.0694 | 0.0346 | 0.0800 | 0.0407 | 0.0968 | 0.3863 |
| D1+A6_no_bucket_caps | -0.9359 | -0.6169 | -1.9229 | 22722.3400 | -8721.4700 | -46373.0100 | 5431.6600 | -1002.3400 | 0.0231 | 0.0768 | 0.0072 | 0.0694 | 0.0345 | 0.0794 | 0.0407 | 0.0961 | 0.3872 |
| D1+A7_no_annualization | -0.9698 | -0.6269 | -2.1019 | 22258.7900 | -8668.2900 | -48110.5600 | 5692.3400 | -825.9600 | 0.0234 | 0.0764 | 0.0072 | 0.0688 | 0.0346 | 0.0802 | 0.0422 | 0.0967 | 0.3879 |
| D1+LOBO_weather_only | -0.0861 | -0.1140 | -1.2881 | 5475.3100 | -6295.5700 | 0.0000 | 0.0000 | 0.0000 | 0.0136 | 0.0642 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_nba_only | -0.8672 | -0.5479 | -2.4247 | 8597.2800 | 0.0000 | -47996.5600 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0095 | 0.0626 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_btc_only | 0.0415 | -0.1570 | 0.2189 | 15124.6300 | 0.0000 | 0.0000 | 3174.9500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0302 | 0.0644 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_fomc_only | -0.0130 | -0.0531 | -0.3082 | 314.4300 | 0.0000 | 0.0000 | 0.0000 | -860.3700 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0409 | 0.0781 | 1.0000 |
| D1+R1_strict_fill | -1.0300 | -0.6384 | -2.1472 | 21933.9700 | -8659.0100 | -48928.5700 | 4495.7400 | -956.7600 | 0.0221 | 0.0718 | 0.0070 | 0.0698 | 0.0316 | 0.0763 | 0.0390 | 0.0894 | 0.3935 |
| D1+R2_participation_25pct | -1.1910 | -0.6663 | -1.9748 | 37008.2800 | -17618.6000 | -43037.0300 | 3345.6200 | -1998.2100 | 0.0882 | 0.1548 | 0.0124 | 0.0716 | 0.0393 | 0.0959 | 0.0566 | 0.1170 | 0.3673 |

![summary](multi_summary.png)