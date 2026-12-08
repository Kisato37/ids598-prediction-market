# Three-bucket run — Weather (city highs) + Sports (NBA) + Financials (BTC 17:00 ET ladder)

Generated 2026-12-07 07:01. Validation 2025-07-01→2026-02-28, test 2026-03-01→2026-11-30. $100k, mark-to-bid NAV.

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
  "nba": {
   "rho": 0.012888951094165584,
   "rho_se": 0.015058835539943933,
   "identified": true,
   "mean_eta": 0.006515129268395799,
   "sd_eta": 1.0134893364328428,
   "n_events": 894,
   "n_clusters": 122
  },
  "weather": {
   "rho": 0.0,
   "rho_se": 0.013034669761403246,
   "identified": true,
   "mean_eta": 0.024374411801393207,
   "sd_eta": 0.89413781184856,
   "n_events": 972,
   "n_clusters": 243
  }
 },
 "rho_used": {
  "btc": 0.0,
  "nba": 0.012888951094165584,
  "weather": 0.0
 },
 "payout_lag_h": {
  "btc": 0.060833333333333336,
  "nba": -0.019166666666666665,
  "weather": 8.102777777777778
 },
 "err_validation": {
  "btc": {
   "n": 3566,
   "mean_realized": -0.0008541338220406002,
   "mean_predicted": 0.025757444069672942,
   "err": -0.03316065909840275,
   "err_se": 0.6758691909671767,
   "hit_rate": 0.840437464946719,
   "n_days": 199
  },
  "nba": {
   "n": 5623,
   "mean_realized": -0.11158623335246148,
   "mean_predicted": 0.11868256754860279,
   "err": -0.9402074429065985,
   "err_se": 0.5242034758773555,
   "hit_rate": 0.28454561621910013,
   "n_days": 128
  },
  "weather": {
   "n": 9356,
   "mean_realized": 0.0073613225160287,
   "mean_predicted": 0.07008459797290609,
   "err": 0.1050348111988101,
   "err_se": 0.1740218025286726,
   "hit_rate": 0.7618640444634459,
   "n_days": 243
  }
 },
 "lambda": {
  "btc": 0.0,
  "nba": 0.0,
  "weather": 0.0
 },
 "validation_lambda1": {
  "final_nav": 61604.88999999989,
  "total_return": -0.3839511000000011,
  "ann_log_growth": -0.7072662458043169,
  "sharpe_daily_ann": -1.5484870427051323,
  "max_drawdown": -0.5019539235149572,
  "cvar95_daily": 0.046530183713298465,
  "n_buys": 18545,
  "contracts": 1562930.0,
  "fees": 18543.54,
  "gross_bought": 654278.39,
  "avg_exposure_frac": 0.02763622112840103,
  "days": 250.0
 }
}
```

## Test backtests
| run | ann_log_growth | max_drawdown | sharpe | fees | pnl_weather | pnl_nba | pnl_btc | avg_expo_weather | max_expo_weather | avg_expo_nba | max_expo_nba | avg_expo_btc | max_expo_btc | true_HHI |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S*_full | 0.0000 | 0.0000 | nan | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | nan |
| S1_model_only_indep_halfKelly | -13.9428 | -1.0000 | -3.4309 | 13013.8300 | -1899.8200 | -95294.0200 | -2803.4500 | 0.1888 | 0.9219 | 0.0799 | 0.8179 | 0.0385 | 0.7046 | 0.6238 |
| S2_mktcal_indep_halfKelly | -1.3552 | -0.6980 | -1.6809 | 19886.9500 | -4757.6000 | -65812.2500 | 6061.7100 | 0.0410 | 0.1137 | 0.0037 | 0.1640 | 0.0280 | 0.8745 | 0.9103 |
| S3_constblend_indep_halfKelly | -7.3072 | -0.9977 | -2.3077 | 30953.6500 | -4679.3200 | -96958.6700 | 2032.1900 | 0.1342 | 0.6920 | 0.0289 | 0.4368 | 0.4448 | 0.9640 | 0.6451 |
| D1 | -0.9618 | -0.6208 | -2.0341 | 22725.8800 | -8217.6800 | -47562.1200 | 3974.9400 | 0.0228 | 0.0700 | 0.0072 | 0.0657 | 0.0345 | 0.0800 | 0.5287 |
| D1+S5_no_risk_constraints | -3.3042 | -0.9428 | -1.5968 | 47290.1000 | -7806.4500 | -97271.8300 | 13266.6400 | 0.0553 | 0.2539 | 0.0192 | 0.3712 | 0.2187 | 0.9657 | 0.6500 |
| D1+A4_rho0 | -0.8819 | -0.6026 | -1.8696 | 23262.7700 | -8396.7200 | -43416.7200 | 3012.5900 | 0.0219 | 0.0686 | 0.0071 | 0.0669 | 0.0343 | 0.0788 | 0.5321 |
| D1+A5_no_HHI | -0.9441 | -0.6156 | -1.9925 | 22835.5000 | -8249.4500 | -46791.9300 | 3885.4500 | 0.0226 | 0.0694 | 0.0071 | 0.0665 | 0.0344 | 0.0799 | 0.5297 |
| D1+A6_no_bucket_caps | -0.9183 | -0.6074 | -1.9306 | 23079.5600 | -8374.7400 | -45685.3800 | 3866.7200 | 0.0222 | 0.0694 | 0.0071 | 0.0666 | 0.0343 | 0.0792 | 0.5316 |
| D1+A7_no_annualization | -0.9526 | -0.6172 | -2.0744 | 22685.7400 | -8460.0100 | -46759.7800 | 3749.0000 | 0.0225 | 0.0696 | 0.0072 | 0.0648 | 0.0344 | 0.0803 | 0.5294 |
| D1+LOBO_weather_only | -0.0803 | -0.1093 | -1.1983 | 5476.9400 | -6261.2600 | 0.0000 | 0.0000 | 0.0136 | 0.0515 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_nba_only | -0.7965 | -0.5228 | -2.1981 | 8632.5000 | 0.0000 | -45148.5500 | 0.0000 | 0.0000 | 0.0000 | 0.0095 | 0.0672 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_btc_only | 0.0408 | -0.1570 | 0.2151 | 15124.6300 | 0.0000 | 0.0000 | -1997.0500 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0302 | 0.0644 | 1.0000 |
| D1+R1_strict_fill | -0.8835 | -0.5949 | -1.8305 | 22952.8600 | -8085.5400 | -44412.2200 | 3654.6000 | 0.0200 | 0.0642 | 0.0068 | 0.0680 | 0.0310 | 0.0732 | 0.5435 |
| D1+R2_participation_25pct | -1.3801 | -0.7174 | -2.3233 | 35105.6100 | -16794.0600 | -44583.6500 | -4472.6100 | 0.0930 | 0.1571 | 0.0131 | 0.0742 | 0.0394 | 0.0979 | 0.5185 |

![summary](multi_summary.png)