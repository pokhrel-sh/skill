---
name: build-time-series-forecasts
description: Build and backtest forecasts with rolling origins, seasonal-naive reference, quantile outputs and correct handling of known-future inputs. Use when forecasting demand, load, revenue or capacity, when MAPE explodes on low-volume series, when a random split was used on dated data, or when offline error is far lower than live error. Not for infrastructure headroom planning; see forecast-service-capacity.
license: MIT
metadata:
  subcategory: modeling
  technologies: python, statsmodels, lightgbm
  stage: implement
  level: mid
  environment: any
  tools: python
  outputs: rolling-origin backtest, forecast with quantiles, error by horizon
  related: forecast-service-capacity, forecast-energy-load, split-data-for-honest-evaluation, establish-ml-baselines, train-gradient-boosted-trees
  version: '1.0'
  provenance: original
---

# Build time series forecasts

End state: a forecast that beats seasonal naive at each horizon you act on, measured from several past origins with only the data that had arrived by then.

## Workflow

1. **Write down the decision horizon.** Stock ordered on Monday for the week after next needs days 8 to 14, so days 1 to 7 are irrelevant to the score.
2. **Regularise the index.** Fill absent dates explicitly, and separate "zero sold" from "closed" and "out of stock". A stock-out records sales, not demand.
3. **Split the inputs** into known-future (calendar, planned promotions, prices already set) and past-only (weather observed, traffic). A past-only input needs its own forecast, or a lag at least as long as the horizon.
4. **Score seasonal naive** (same weekday last week). Use it as the denominator of MASE or relative MAE.
5. **Backtest from rolling origins.** At least 6-10 cut-offs, spaced to include month end and a holiday, refitting as production will.
6. **Compare a statistical and a global model.** One booster over all series, with lags, rolling statistics and series attributes, usually pays off with hundreds of related series; for a few long ones, exponential smoothing or ARIMA is hard to beat.
7. **Emit quantiles** (pinball loss), and choose the operating quantile from cost: `under / (under + over)`. If a lost sale costs three times a leftover, order the 0.75 quantile.

## Decisions

| Data | Metric |
|---|---|
| Many series, different scales | MASE, or total absolute error over total actuals (WAPE) |
| Intermittent demand, many zeros | Pinball loss; avoid MAPE and median forecasts |
| Decision uses totals | Error after aggregation, at that level |
| Asymmetric cost | Pinball at the cost quantile |

## Pitfalls

- **MAPE rewards under-forecasting** and is undefined at zero. A model tuned on it drifts low.
- **Minimising absolute error predicts the median.** With more than half the days at zero, the best answer is zero for ever.
- **Direct lag features must respect the horizon.** For a 28-day direct forecast the shortest usable lag is 28. A `lag_1` feature gives excellent offline results that cannot be reproduced.
- **Revised history.** Backtests on today's corrected table see figures that were different at the time. Snapshot the source, or model the revision.
- **Boosters flatten a trend.** They cannot predict beyond the training range; difference the target or divide by a recent mean.
- **Log-transforming, then exponentiating,** returns a median, so totals come out low. Apply a bias correction or forecast the mean directly.
- **Item forecasts that do not add up to the store forecast** cause arguments. Reconcile them, and check that the lowest level did not get worse.

## Verify

- Error is tabulated by horizon and by weekday; the model wins against seasonal naive on most origins, not on one average.
- The 10-90% interval contains about 80% of actuals over the backtest, checked per horizon.
- Residuals have no significant autocorrelation at the seasonal lag (Ljung-Box).
- Truncate every input table at one origin, regenerate, and obtain the same forecast that the backtest recorded.

## References

- [Hyndman and Athanasopoulos: time series cross-validation](https://otexts.com/fpp3/tscv.html)
- [Hyndman and Athanasopoulos: evaluating point forecast accuracy](https://otexts.com/fpp3/accuracy.html)
- [scikit-learn: lagged features for time series forecasting](https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html)
