# Project plan

**Goal:** from glider flight logs, detect thermalling circles, estimate the wind with several independent methods, and detect sensor anomalies, with measured accuracy and robustness.

| Step | Content | Status |
|---|---|---|
| 0 | Literature review (`docs/literature_review/`) | done |
| 1 | Data: 14 IGC files, parser for all extension channels, data-quality table | done |
| 2 | Cleaning, uniform time grid, kinematics (Savitzky-Golay), sync of flight-computer wind, EDA | done |
| 3 | Circling detection: threshold, window rule, PELT, consensus; tuned on synthetic flights | done |
| 4 | Wind estimation: ground-speed fit, circle drift, airspeed-variance minimisation, airspeed-aided fit | done |
| 5 | Anomaly detection: rules, rolling median + MAD (global and per phase), Isolation Forest, slow-fault detector, ensemble; injected faults | done |
| 6 | Validation and robustness: synthetic sweeps, fault-size sweeps, ECMWF model wind (instead of ERA5, see what_i_tried.md) | done |
| 7 | Report (`docs/report/`), slides (`docs/slides/`), README | done |
