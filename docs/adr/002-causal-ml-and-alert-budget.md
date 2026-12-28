# ADR-002: Causal ML Evaluation & Alert-Budget Thresholding

- **Status:** Accepted
- **Context:** Random train/test splits leak future behavioral patterns into training data, and optimizing raw `F1` produced `10.74 false alarms/day`—which causes alert fatigue and app uninstalls.
- **Decision:**
  1. Forecast **`next_event_risk_window`** using strictly causal lag features (`lag3` switches, `lag5` drift ratio, `hour_sin`/`hour_cos`).
  2. Use chronological `70% / 15% / 15%` splits with automated overlap assertions.
  3. Tune alert thresholds on the **validation set** under an explicit alert budget (`≤ 2.0 false alarms/day`).
- **Results (held-out chronological test set):**
  - `rule_baseline`: ROC-AUC `0.5913`, PR-AUC `0.2169`, prec@budget `0.1250` (`1.63` FP/day)
  - `logistic_regression_l2`: ROC-AUC `0.6528`, PR-AUC `0.2246`, prec@budget `0.1667` (`1.17` FP/day)
  - `adaboost_stumps_pure_python`: ROC-AUC `0.6558`, PR-AUC `0.2362`, prec@budget `0.3333` (`0.93` FP/day)
