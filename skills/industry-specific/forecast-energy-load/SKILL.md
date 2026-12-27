---
name: forecast-energy-load
description: Forecast electricity demand for hours to weeks ahead with weather, calendar and behind-the-meter solar effects, and evaluate it in terms the control room or trading desk uses. Use when a load model misses holidays or heat waves, looks better offline than live, or must give probabilities for reserves. Not for generic forecasting mechanics; see build-time-series-forecasts.
license: MIT
metadata:
  subcategory: energy-telecom
  technologies: python, scikit-learn, lightgbm
  stage: implement
  level: senior
  environment: utility analytics
  tools: python, weather forecast archive
  outputs: baseline comparison, quantile forecast, backtest by lead time, monitoring
  related: build-time-series-forecasts, model-smart-meter-data, prevent-data-leakage, train-gradient-boosted-trees, compare-models-statistically
  version: '1.0'
  provenance: original
---

# Forecast energy load

End state: a forecast issued at a fixed time each day, beating a naive baseline at each lead time, with intervals whose coverage has been measured on extreme days too.

## Workflow

1. **Fix the decision first:** who uses it, at what time, for which hours and what an error costs. A day-ahead bid submitted at noon needs lead times of 12 to 36 hours, so evaluate precisely that window and no other.
2. **Assemble what was knowable at issue time.** Load history arrives late and gets revised. Weather must be the *archived forecast*, not the observed temperature. Training and testing on observations is the largest cause of offline results that vanish in production.
3. **Set baselines:** same hour last week, and the mean of the same hour over similar recent days. Report skill against them.
4. **Build features with physical meaning:**
   - Temperature with a non-linear response: heating below, cooling above a comfort band that you estimate from data.
   - Thermal inertia: averages of the last 24 to 72 hours, because the third hot day uses more than the first.
   - Hour, weekday, holiday, day before and after holiday, school break, daylight.
   - Load at lags that are available for every hour of the horizon.
5. **Weight weather stations by load**, not by area. Population centres dominate.
6. **Predict quantiles** (for example 10, 50, 90%) and score them with pinball loss.
7. **Backtest by rolling origin** over at least two years, refitting on the schedule you will use live.

## Decisions

- **Gross or net load:** rooftop solar hides demand at midday. Model gross demand and solar output separately if you have capacity and irradiance data; otherwise a cloudy spring day reads as a demand surge.
- **One model or 24:** a separate model per hour is a strong, simple approach for linear methods. A single boosted-tree model with hour as a feature is easier to operate.
- **Trees do not extrapolate.** On a record hot day they repeat the hottest load seen. Fit a linear temperature term first and boost its residual, or blend with a linear model.
- **Large single customers** (data centres, smelters) change in steps. Ask for their schedule and forecast them apart.

## Pitfalls

- MAPE punishes errors at night and on small feeders, and explodes near zero net load. Use MAE in MW, plus error at the daily peak and timing of the peak.
- A holiday on Tuesday changes Monday too. Moving holidays require a calendar maintained per region.
- Autumn clock change repeats an hour. Work in UTC internally, and create the local hour feature with its fold.
- Demand response and outages depress the recorded load. Mark such periods, or the model learns that heat waves reduce demand.
- An average forecast can be good while each substation's is poor, and separate forecasts rarely add up. Reconcile the hierarchy.

## Verify

- Table of MAE and skill by lead hour, month and day type, with holidays and the top 1% of temperature days shown separately.
- Interval coverage: the 10 to 90% band contains about 80% of outcomes in summer peaks as well as overall.
- Substitute observed weather for forecast weather in the backtest. The difference is your weather error, and it shows whether model work can still help.
- Run live beside the existing forecast for a full season before switching.
- Alert when a rolling two-week error exceeds the baseline's.

## References

- [Hyndman and Athanasopoulos, Forecasting: Principles and Practice](https://otexts.com/fpp3/)
- [Hong et al., Global Energy Forecasting Competition 2014](https://doi.org/10.1016/j.ijforecast.2016.02.001)
- [scikit-learn mean pinball loss](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.mean_pinball_loss.html)
