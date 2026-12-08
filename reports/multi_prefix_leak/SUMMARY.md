# Two-bucket run — Weather (city highs) + Sports (NBA)

Generated 2026-12-06 20:21. Validation 2025-07-01→2026-02-28, test 2026-03-01→2026-11-30. $100k, mark-to-bid NAV.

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
| P1_market_calibrated | 0.6233 | 0.2169 | 94701 | 1788 | 0.0033 | 1.7088 |
| P2_model | 0.6309 | 0.2202 | 94701 | 1788 | 0.0134 | 2.3761 |
| P3_constant_blend | 0.6231 | 0.2168 | 94701 | 1788 | 0.0035 | 1.5427 |
| P4_EB_fusion | 0.6225 | 0.2165 | 94701 | 1788 | 0.0030 | 1.3434 |

## Predictive accuracy — nba, test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.5481 | 0.1851 | 129781 | 1448 | nan | nan |
| P1_market_calibrated | 0.5516 | 0.1861 | 129781 | 1448 | 0.0023 | 2.1832 |
| P2_model | 0.5702 | 0.1931 | 129781 | 1448 | 0.0099 | 1.1424 |
| P3_constant_blend | 0.5525 | 0.1863 | 129781 | 1448 | 0.0015 | 0.7027 |
| P4_EB_fusion | 0.5526 | 0.1864 | 129781 | 1448 | 0.0017 | 0.7245 |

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
  "intercept": -0.6756,
  "z_spread": 0.089,
  "z_rel_spread": 0.0898,
  "z_logv60": -0.0224,
  "z_logv_open": -0.0355,
  "z_log_illiq": 0.0288,
  "z_ntr60": -0.0177,
  "z_stale_trade": 0.0243,
  "z_stale_quote": -0.0016,
  "z_ofi60": -0.0051,
  "z_absofi60": -0.0077,
  "z_logtau": 0.0137,
  "z_extreme": 0.056,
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
   "rho_se": 0.0070237563598787404,
   "identified": true,
   "mean_eta": -0.005867982109555058,
   "sd_eta": 1.006656533501086,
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
  "nba": 0.1388888888888889,
  "weather": 8.102777777777778
 },
 "err_validation": {
  "nba": {
   "n": 5593,
   "mean_realized": -0.11441158340650916,
   "mean_predicted": 0.11765165306996708,
   "err": -0.9724604833088825,
   "err_se": 0.5260609353260366,
   "hit_rate": 0.28392633649204363,
   "n_days": 128
  },
  "weather": {
   "n": 9400,
   "mean_realized": 0.005872993500405555,
   "mean_predicted": 0.06998355587340452,
   "err": 0.08391962121829591,
   "err_se": 0.17373968725279046,
   "hit_rate": 0.7607446808510638,
   "n_days": 243
  }
 },
 "lambda": {
  "nba": 0.0,
  "weather": 0.0
 },
 "validation_lambda1": {
  "final_nav": 57827.44000000035,
  "total_return": -0.4217255999999965,
  "ann_log_growth": -0.7996519024192458,
  "sharpe_daily_ann": -1.8203714483723459,
  "max_drawdown": -0.4758734430886499,
  "cvar95_daily": 0.046317536461783874,
  "n_buys": 14993,
  "contracts": 1334893.0,
  "fees": 16202.89,
  "gross_bought": 477000.93000000005,
  "avg_exposure_frac": 0.022292010709119008,
  "days": 250.0
 }
}
```

## Test backtests
| run | ann_log_growth | max_drawdown | sharpe | fees | pnl_weather | pnl_nba | avg_expo_weather | avg_expo_nba | max_expo_nba | true_HHI |
|---|---|---|---|---|---|---|---|---|---|---|
| S*_full | 0.0000 | 0.0000 | nan | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | nan |
| S1_model_only_indep_halfKelly | -14.2621 | -1.0000 | -3.3644 | 12454.0700 | -1437.0400 | -98560.8300 | 0.2309 | 0.0742 | 0.8025 | 0.7802 |
| S2_mktcal_indep_halfKelly | -1.5693 | -0.7180 | -2.5739 | 13112.0800 | -4938.3100 | -64935.0200 | 0.0453 | 0.0038 | 0.1651 | 0.9460 |
| S3_constblend_indep_halfKelly | -6.3421 | -0.9950 | -3.3484 | 14487.8600 | -5069.3400 | -94334.4200 | 0.3323 | 0.0387 | 0.4382 | 0.8477 |
| D1 | -0.9680 | -0.6097 | -2.1662 | 13964.5900 | -5813.2000 | -46199.1700 | 0.0242 | 0.0074 | 0.0678 | 0.8031 |
| D1+S5_no_risk_constraints | -3.8974 | -0.9712 | -2.8557 | 15675.8300 | -6378.5700 | -88549.2600 | 0.1271 | 0.0261 | 0.3723 | 0.8218 |
| D1+A4_rho0 | -0.9680 | -0.6097 | -2.1662 | 13964.5900 | -5813.2000 | -46199.1700 | 0.0242 | 0.0074 | 0.0678 | 0.8031 |
| D1+A5_no_HHI | -0.9687 | -0.6101 | -2.1736 | 13956.3400 | -5808.7300 | -46231.0400 | 0.0242 | 0.0074 | 0.0677 | 0.8030 |
| D1+A6_no_bucket_caps | -0.9601 | -0.6069 | -2.1516 | 13978.1100 | -5870.2100 | -45855.7700 | 0.0241 | 0.0074 | 0.0669 | 0.8030 |
| D1+A7_no_annualization | -0.9328 | -0.5946 | -2.2086 | 13748.6000 | -5780.2500 | -44935.0100 | 0.0235 | 0.0073 | 0.0671 | 0.8030 |
| D1+LOBO_weather_only | -0.0804 | -0.1093 | -1.1993 | 5476.9700 | -6266.0400 | 0.0000 | 0.0136 | 0.0000 | 0.0000 | 1.0000 |
| D1+LOBO_nba_only | -0.8024 | -0.5336 | -2.2192 | 8671.2700 | 0.0000 | -45392.8500 | 0.0000 | 0.0095 | 0.0625 | 1.0000 |
| D1+R1_strict_fill | -0.9355 | -0.6008 | -2.0528 | 13713.0700 | -6242.4500 | -44558.3700 | 0.0218 | 0.0071 | 0.0683 | 0.8085 |
| D1+R2_participation_25pct | -1.1306 | -0.6655 | -2.0418 | 28034.5100 | -17432.3100 | -41066.2700 | 0.0881 | 0.0126 | 0.0728 | 0.8213 |

![summary](multi_summary.png)