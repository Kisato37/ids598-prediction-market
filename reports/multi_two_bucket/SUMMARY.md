# Two-bucket run — Weather (city highs) + Sports (NBA)

Generated 2026-12-07 01:13. Validation 2025-07-01→2026-02-28, test 2026-03-01→2026-11-30. $100k, mark-to-bid NAV.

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

## tuned.json
```
{
 "rho": {
  "nba": {
   "rho": 0.0,
   "rho_se": 0.007026247857509614,
   "identified": true,
   "mean_eta": -0.0058661648188999445,
   "sd_eta": 1.006655995264881,
   "n_events": 894,
   "n_clusters": 122
  },
  "weather": {
   "rho": 0.0,
   "rho_se": 0.004930169510008395,
   "identified": true,
   "mean_eta": 0.04148810419262036,
   "sd_eta": 0.9319026623029216,
   "n_events": 972,
   "n_clusters": 243
  }
 },
 "rho_used": {
  "nba": 0.0,
  "weather": 0.0
 },
 "payout_lag_h": {
  "nba": -0.019166666666666665,
  "weather": 8.102777777777778
 },
 "err_validation": {
  "nba": {
   "n": 5626,
   "mean_realized": -0.10901383804651996,
   "mean_predicted": 0.11821690254671834,
   "err": -0.9221510266134625,
   "err_se": 0.5349149056615895,
   "hit_rate": 0.2852826164237469,
   "n_days": 128
  },
  "weather": {
   "n": 9370,
   "mean_realized": 0.00624756029696526,
   "mean_predicted": 0.07008265589284063,
   "err": 0.08914559839909672,
   "err_se": 0.17480224103140996,
   "hit_rate": 0.7612593383137674,
   "n_days": 243
  }
 },
 "lambda": {
  "nba": 0.0,
  "weather": 0.0
 },
 "validation_lambda1": {
  "final_nav": 59604.77000000043,
  "total_return": -0.4039522999999957,
  "ann_log_growth": -0.7554544890808812,
  "sharpe_daily_ann": -1.7023032600331731,
  "max_drawdown": -0.4668402025318106,
  "cvar95_daily": 0.04613301512871018,
  "n_buys": 14996,
  "contracts": 1355677.0,
  "fees": 16474.32,
  "gross_bought": 482954.33999999997,
  "avg_exposure_frac": 0.021988030607827315,
  "days": 250.0
 }
}
```

## Test backtests
| run | ann_log_growth | max_drawdown | sharpe | fees | pnl_weather | pnl_nba | avg_expo_weather | avg_expo_nba | max_expo_nba | true_HHI |
|---|---|---|---|---|---|---|---|---|---|---|
| S*_full | 0.0000 | 0.0000 | nan | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | nan |
| S1_model_only_indep_halfKelly | -14.2621 | -1.0000 | -3.3644 | 12454.0700 | -1437.0400 | -98560.8300 | 0.2309 | 0.0742 | 0.8025 | 0.7802 |
| S2_mktcal_indep_halfKelly | -1.5688 | -0.7179 | -2.5694 | 13119.9400 | -4938.4000 | -64923.8900 | 0.0453 | 0.0038 | 0.1653 | 0.9460 |
| S3_constblend_indep_halfKelly | -6.3395 | -0.9950 | -3.3426 | 14477.7700 | -5005.6400 | -94396.5100 | 0.3328 | 0.0387 | 0.4433 | 0.8477 |
| D1 | -0.9742 | -0.6109 | -2.1847 | 13956.2000 | -5808.7400 | -46428.1200 | 0.0242 | 0.0074 | 0.0671 | 0.8033 |
| D1+S5_no_risk_constraints | -3.9886 | -0.9735 | -2.9033 | 15647.8400 | -6370.9900 | -88908.2600 | 0.1321 | 0.0265 | 0.3748 | 0.8225 |
| D1+A4_rho0 | -0.9742 | -0.6109 | -2.1847 | 13956.2000 | -5808.7400 | -46428.1200 | 0.0242 | 0.0074 | 0.0671 | 0.8033 |
| D1+A5_no_HHI | -0.9729 | -0.6097 | -2.1968 | 13958.8800 | -5871.0700 | -46319.7200 | 0.0241 | 0.0074 | 0.0677 | 0.8033 |
| D1+A6_no_bucket_caps | -0.9662 | -0.6081 | -2.1651 | 13964.5200 | -5881.5800 | -46064.9900 | 0.0241 | 0.0074 | 0.0670 | 0.8033 |
| D1+A7_no_annualization | -0.9366 | -0.5968 | -2.2155 | 13746.5500 | -5787.3900 | -45072.8800 | 0.0236 | 0.0073 | 0.0667 | 0.8032 |
| D1+LOBO_weather_only | -0.0804 | -0.1093 | -1.1993 | 5476.9700 | -6266.0400 | 0.0000 | 0.0136 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_nba_only | -0.8236 | -0.5423 | -2.3135 | 8560.5400 | 0.0000 | -46259.1200 | 0.0000 | 0.0096 | 0.0615 | 1.0000 |
| D1+R1_strict_fill | -0.9093 | -0.5902 | -1.9992 | 13693.9000 | -6242.3600 | -43572.0300 | 0.0214 | 0.0070 | 0.0681 | 0.8090 |
| D1+R2_participation_25pct | -1.1292 | -0.6654 | -2.0121 | 28094.1200 | -18418.0200 | -40035.8000 | 0.0877 | 0.0126 | 0.0725 | 0.8212 |

![summary](multi_summary.png)