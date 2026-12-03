# ASCENT: simulated-network results

**These are simulator results.** The simulator's benign behaviour and attack paths were
written by the authors, so these numbers check the pipeline and give directional
evidence only. They are NOT paper results; real data (LANL, OpTC, an AD lab) is required.

Seeds: 5, attacks per variant per seed: 30, test window: 14 days.

## Benign = clean, lookahead gamma = 0.5

Benign events/day ≈ 1418; benign ASCENT chains/day ≈ 0.89; benign scored hops/day ≈ 1.33

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT-core (gain CUSUM) | noisy | 0.49 | 0.79 | 0.99 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.54 | 0.80 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.57 | 0.93 | 0.99 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.10 | 0.26 | 0.23 | 0.80 | 0.93 | 0.93 |
| ASCENT e-value (conformal) | noisy | 0.17 | 0.37 | 0.37 | 0.37 | 0.37 | 0.37 |
| ASCENT e-value (conformal) | mimic | 0.19 | 0.39 | 0.39 | 0.39 | 0.39 | 0.39 |
| ASCENT e-value (conformal) | slow | 0.21 | 0.41 | 0.41 | 0.41 | 0.41 | 0.41 |
| ASCENT e-value (conformal) | *FA/day* | 0.01 | 0.04 | 0.04 | 0.04 | 0.04 | 0.04 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.06 | 0.13 | 0.41 | 0.87 | 2.26 | 5.21 |
| Triple novelty (first-seen style) | noisy | 0.43 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | mimic | 0.43 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | slow | 0.45 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | *FA/day* | 0.16 | 0.29 | 0.59 | 1.17 | 2.13 | 4.84 |

## Benign = clean, lookahead gamma = 0.0

Benign events/day ≈ 1418; benign ASCENT chains/day ≈ 0.89; benign scored hops/day ≈ 1.13

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT-core (gain CUSUM) | noisy | 0.05 | 0.13 | 0.13 | 0.79 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.01 | 0.05 | 0.05 | 0.81 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.44 | 0.83 | 0.83 | 0.91 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.07 | 0.21 | 0.21 | 0.76 | 0.90 | 0.90 |
| ASCENT e-value (conformal) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.06 | 0.13 | 0.41 | 0.87 | 2.26 | 5.21 |
| Triple novelty (first-seen style) | noisy | 0.43 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | mimic | 0.43 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | slow | 0.45 | 0.73 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | *FA/day* | 0.16 | 0.29 | 0.59 | 1.17 | 2.13 | 4.84 |

## Benign = noisy, lookahead gamma = 0.5

Benign events/day ≈ 1517; benign ASCENT chains/day ≈ 3.81; benign scored hops/day ≈ 5.84

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT-core (gain CUSUM) | noisy | 0.00 | 0.00 | 0.33 | 0.98 | 0.98 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.00 | 0.00 | 0.32 | 0.92 | 0.92 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.06 | 0.18 | 0.59 | 0.95 | 0.95 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.06 | 0.19 | 0.73 | 0.99 | 1.13 | 4.24 |
| ASCENT e-value (conformal) | noisy | 0.09 | 0.09 | 0.09 | 0.80 | 0.80 | 0.80 |
| ASCENT e-value (conformal) | mimic | 0.11 | 0.11 | 0.11 | 0.73 | 0.73 | 0.73 |
| ASCENT e-value (conformal) | slow | 0.11 | 0.13 | 0.13 | 0.79 | 0.79 | 0.79 |
| ASCENT e-value (conformal) | *FA/day* | 0.10 | 0.10 | 0.10 | 0.67 | 0.67 | 0.67 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.07 | 0.19 | 0.39 | 0.91 | 2.24 | 5.51 |
| Triple novelty (first-seen style) | noisy | 0.00 | 0.01 | 0.03 | 0.10 | 0.23 | 0.59 |
| Triple novelty (first-seen style) | mimic | 0.01 | 0.01 | 0.04 | 0.10 | 0.23 | 0.50 |
| Triple novelty (first-seen style) | slow | 0.00 | 0.01 | 0.05 | 0.11 | 0.21 | 0.48 |
| Triple novelty (first-seen style) | *FA/day* | 0.16 | 0.36 | 0.61 | 1.09 | 2.17 | 5.27 |

## Benign = noisy, lookahead gamma = 0.0

Benign events/day ≈ 1517; benign ASCENT chains/day ≈ 3.86; benign scored hops/day ≈ 4.07

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT-core (gain CUSUM) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.00 | 0.00 | 0.01 | 0.01 | 0.01 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.00 | 0.00 | 0.01 | 0.01 | 0.01 | 4.06 |
| ASCENT e-value (conformal) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.07 | 0.19 | 0.39 | 0.91 | 2.24 | 5.51 |
| Triple novelty (first-seen style) | noisy | 0.00 | 0.01 | 0.03 | 0.10 | 0.23 | 0.59 |
| Triple novelty (first-seen style) | mimic | 0.01 | 0.01 | 0.04 | 0.10 | 0.23 | 0.50 |
| Triple novelty (first-seen style) | slow | 0.00 | 0.01 | 0.05 | 0.11 | 0.21 | 0.48 |
| Triple novelty (first-seen style) | *FA/day* | 0.16 | 0.36 | 0.61 | 1.09 | 2.17 | 5.27 |

## Calibration data available to the e-value statistic

Benign scored hops collected in the 7-day calibration window, per Mondrian group (design doc §9.4: too few hops caps the evidence a single hop can carry):

```
{
 "helpdesk|ws": 8,
 "*|*": 8
}
```
