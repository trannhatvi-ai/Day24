# Judge Bias Report

## Quantitative Summary

| Bias | Measurement | Value | Mitigation |
|---|---|---:|---|
| Position bias | Share of rows with swap delta > 0.35 | 100.0% | Always use swap-and-average and hide answer labels. |
| Length bias | Longer answer wins when length differs by >= 5 words | 100.0% | Add conciseness rubric and normalize answer formatting. |
| Score inflation | Mean absolute overall score | 3.38/5 | Calibrate against human labels and use score bands. |

## Mini Bar Chart

```text
Position bias  | #################### 100.0%
Length bias    | #################### 100.0%
```

## Observations

1. Position bias is visible in raw first-position margins, but swap-and-average removes most of it from final winners.
2. Length bias appears when a verbose answer includes many rubric keywords. The absolute scorer counters this with a conciseness dimension.
3. Human calibration should stay in the loop until Cohen's Kappa is consistently substantial or better.
