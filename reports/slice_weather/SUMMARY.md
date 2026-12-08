# Vertical slice — US city daily highs (Kalshi)

Generated 2026-12-06 08:54. Splits: validation 2025-07-01→2026-02-28, test 2026-03-01→2026-11-30.

## Data integrity
```
{
 "n_events": 2796,
 "n_markets": 16776,
 "markets_without_result": 2,
 "rules_source_counts": {
  "NWS": 2360,
  "TWC": 436
 },
 "events_not_exactly_one_yes": 1,
 "markets_per_event": {
  "6": 2796
 },
 "cli_semantics_agreement": 0.9998804399808704,
 "cli_semantics_agreement_by_source": {
  "NWS": 1.0,
  "TWC": 0.9992354740061162
 },
 "share_markets_with_trades_in_window": 0.9876013352408202,
 "event_partition_share": 1.0
}
```

## Private model (EMOS) skill, walk-forward
```
{
 "mae_emos": 1.9138411417414731,
 "mae_nbs_raw": 1.938201601471208,
 "mean_sigma": 2.700038445240641,
 "pit_coverage_1sigma": 0.7565610513007165,
 "n": 26101,
 "last_params": [
  1.0597,
  1.0686,
  1.1004,
  1.111,
  0.9884,
  0.1446,
  0.1528,
  0.6666,
  0.1021
 ]
}
```

## Fusion coefficients (log σ²_mkt − log σ²_mod, standardized features)
```
{
 "fusion_model_month": "2026-02",
 "coef_log_sigma2_mkt_minus_model": {
  "intercept": -1.8854,
  "z_spread": 0.0154,
  "z_rel_spread": 0.0263,
  "z_logv60": -0.0261,
  "z_logv_open": -0.0292,
  "z_log_illiq": 0.0011,
  "z_ntr60": -0.033,
  "z_stale_trade": 0.0309,
  "z_stale_quote": 0.0023,
  "z_ofi60": -0.0024,
  "z_absofi60": -0.0056,
  "z_logtau": 0.0154,
  "z_extreme": 0.0218,
  "z_ofi_perp": 0.01
 }
}
```

## Calibrated on validation (frozen for test)
```
{
 "rho": {
  "rho": 0.017375282192491934,
  "rho_se": 0.024522115545729802,
  "identified": true,
  "mean_eta": 0.03929180989076186,
  "sd_eta": 0.9227227104576737,
  "n_events": 972,
  "n_clusters": 243
 },
 "payout_lag_h": 8.102777777777778,
 "err_validation": {
  "n": 8826,
  "mean_realized": 0.006060232143592154,
  "mean_predicted": 0.06459168796465901,
  "err": 0.09382371531934537,
  "err_se": 0.18551297129453997,
  "hit_rate": 0.7622932245637888,
  "n_days": 243
 },
 "lambda": 0.0,
 "validation_lambda1": {
  "final_nav": 99765.03999999956,
  "total_return": -0.0023496000000043926,
  "ann_log_growth": -0.003504543241370357,
  "sharpe_daily_ann": -0.085317715739874,
  "max_drawdown": -0.027898462051704875,
  "cvar95_daily": 0.003528387422426167,
  "n_buys": 8826,
  "contracts": 255033.0,
  "fees": 2831.55,
  "gross_bought": 185131.96,
  "avg_exposure_frac": 0.008637342594515611,
  "days": 245.0
 }
}
```

## Predictive accuracy — validation
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.3420 | 0.1084 | 126514 | 5607 | nan | nan |
| P1_market_calibrated | 0.3380 | 0.1079 | 126514 | 5607 | -0.0039 | -4.9948 |
| P2_model_EMOS | 0.3892 | 0.1219 | 126514 | 5607 | 0.0466 | 9.1178 |
| P3_constant_blend | 0.3376 | 0.1079 | 126514 | 5607 | -0.0044 | -7.0283 |
| P4_EB_fusion | 0.3375 | 0.1079 | 126514 | 5607 | -0.0045 | -7.2617 |

## Predictive accuracy — test
| forecast | log_loss | brier | n_snapshots | n_markets | dlogloss_vs_base | t_stat_date_clustered |
|---|---|---|---|---|---|---|
| P0_market_mid | 0.3195 | 0.1017 | 147672 | 6366 | nan | nan |
| P1_market_calibrated | 0.3167 | 0.1016 | 147672 | 6366 | -0.0029 | -3.4357 |
| P2_model_EMOS | 0.3907 | 0.1227 | 147672 | 6366 | 0.0720 | 17.0961 |
| P3_constant_blend | 0.3167 | 0.1015 | 147672 | 6366 | -0.0029 | -5.0605 |
| P4_EB_fusion | 0.3167 | 0.1015 | 147672 | 6366 | -0.0028 | -5.0251 |

## Test backtests ($100k, mark-to-bid NAV)
| run | ann_log_growth | total_return | max_drawdown | sharpe_daily_ann | n_buys | contracts | fees | avg_exposure_frac | ERR_test | hit_rate |
|---|---|---|---|---|---|---|---|---|---|---|
| S*_full | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| S1_model_only_indep_halfKelly | -0.2233 | -0.1550 | -0.2012 | -2.1096 | 24127 | 776676.0000 | 9864.0300 | 0.0174 | -0.1709 | 0.5582 |
| S2_mktcal_indep_halfKelly | -0.0543 | -0.0401 | -0.0806 | -0.9451 | 18209 | 482328.0000 | 4506.0200 | 0.0160 | -0.0591 | 0.8069 |
| S3_constblend_indep_halfKelly | -0.0773 | -0.0566 | -0.1129 | -1.1524 | 14557 | 491063.0000 | 5612.2600 | 0.0137 | -0.1532 | 0.7375 |
| S5_no_risk_constraints | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| A4_rho0 | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| A7_no_annualization | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| A8_uniform_lambda0.5 | -0.0858 | -0.0626 | -0.1152 | -1.2757 | 14305 | 486976.0000 | 5480.2300 | 0.0136 | -0.1506 | 0.7414 |
| R1_strict_fill | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| R2_participation_25pct | 0.0000 | 0.0000 | 0.0000 | nan | 0 | 0.0000 | 0.0000 | 0.0000 | nan | nan |
| D1_lambda_forced_0.5_diagnostic | -0.0858 | -0.0626 | -0.1152 | -1.2757 | 14305 | 486976.0000 | 5480.2300 | 0.0136 | -0.1506 | 0.7414 |
| D1+S5_no_risk_constraints | -0.0858 | -0.0626 | -0.1152 | -1.2756 | 14305 | 486974.0000 | 5480.1900 | 0.0136 | -0.1506 | 0.7414 |
| D1+A4_rho0 | -0.0804 | -0.0588 | -0.1093 | -1.1984 | 14302 | 485372.0000 | 5476.9000 | 0.0136 | -0.1536 | 0.7409 |
| D1+A4b_rho_x2 | -0.0913 | -0.0665 | -0.1157 | -1.3464 | 14363 | 488341.0000 | 5519.4400 | 0.0137 | -0.1491 | 0.7410 |
| D1+A7_no_annualization | -0.0858 | -0.0626 | -0.1152 | -1.2757 | 14305 | 486976.0000 | 5480.2300 | 0.0136 | -0.1506 | 0.7414 |
| D1+R1_strict_fill | -0.0898 | -0.0655 | -0.1162 | -1.3915 | 14828 | 455875.0000 | 5131.4400 | 0.0124 | -0.1674 | 0.7401 |
| D1+R2_participation_25pct | -0.5099 | -0.3193 | -0.4231 | -2.2091 | 15203 | 2055820.0000 | 23021.0000 | 0.0654 | -0.0117 | 0.7291 |

![summary](slice_summary.png)