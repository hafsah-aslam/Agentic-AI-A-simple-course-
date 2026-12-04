# ASCENT: simulated-network results

**These are simulator results.** The simulator's benign behaviour and attack paths were
written by the authors, so these numbers check the pipeline and give directional
evidence only. They are NOT paper results; real data (LANL, OpTC, an AD lab) is required.

Seeds: 3, attacks per variant per seed: 30, test window: 14 days.

## Benign = clean, lookahead gamma = 0.5

Benign events/day ≈ 1419; benign ASCENT chains/day ≈ 0.98; benign scored hops/day ≈ 39.14

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT + Session-Seeking (combined) | noisy | 0.96 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | mimic | 0.94 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | slow | 0.99 | 0.99 | 0.99 | 0.99 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | ambush | 0.48 | 0.92 | 0.92 | 0.93 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | *FA/day* | 0.14 | 0.29 | 0.31 | 0.81 | 1.02 | 1.02 |
| Session-Seeking Test only (NEW) | noisy | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | mimic | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Session-Seeking Test only (NEW) | slow | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Session-Seeking Test only (NEW) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT-core (gain CUSUM) | noisy | 0.50 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.57 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.63 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | ambush | 0.54 | 0.96 | 0.96 | 0.96 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.12 | 0.26 | 0.26 | 0.81 | 1.02 | 1.02 |
| ASCENT e-value (conformal) | noisy | 0.01 | 0.34 | 0.34 | 0.34 | 0.34 | 0.34 |
| ASCENT e-value (conformal) | mimic | 0.03 | 0.37 | 0.37 | 0.37 | 0.37 | 0.37 |
| ASCENT e-value (conformal) | slow | 0.03 | 0.37 | 0.37 | 0.37 | 0.37 | 0.37 |
| ASCENT e-value (conformal) | ambush | 0.03 | 0.37 | 0.37 | 0.37 | 0.37 | 0.37 |
| ASCENT e-value (conformal) | *FA/day* | 0.00 | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.10 | 0.19 | 0.48 | 0.83 | 2.24 | 5.24 |
| Triple novelty (first-seen style) | noisy | 0.36 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | mimic | 0.33 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | slow | 0.36 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | ambush | 0.36 | 0.78 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | *FA/day* | 0.14 | 0.26 | 0.43 | 1.10 | 2.00 | 4.95 |

## Benign = clean, lookahead gamma = 0.0

Benign events/day ≈ 1419; benign ASCENT chains/day ≈ 0.98; benign scored hops/day ≈ 38.98

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT + Session-Seeking (combined) | noisy | 0.96 | 0.98 | 0.98 | 0.98 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | mimic | 0.94 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | slow | 0.97 | 0.99 | 0.99 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | ambush | 0.24 | 0.74 | 0.74 | 0.90 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | *FA/day* | 0.12 | 0.24 | 0.26 | 0.90 | 0.98 | 0.98 |
| Session-Seeking Test only (NEW) | noisy | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | mimic | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| Session-Seeking Test only (NEW) | slow | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Session-Seeking Test only (NEW) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT-core (gain CUSUM) | noisy | 0.01 | 0.13 | 0.13 | 0.66 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.00 | 0.06 | 0.06 | 0.69 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.50 | 0.89 | 0.89 | 0.89 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | ambush | 0.03 | 0.12 | 0.12 | 0.67 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.07 | 0.19 | 0.19 | 0.74 | 0.98 | 0.98 |
| ASCENT e-value (conformal) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.10 | 0.19 | 0.48 | 0.83 | 2.24 | 5.24 |
| Triple novelty (first-seen style) | noisy | 0.36 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | mimic | 0.33 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | slow | 0.36 | 0.74 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | ambush | 0.36 | 0.78 | 1.00 | 1.00 | 1.00 | 1.00 |
| Triple novelty (first-seen style) | *FA/day* | 0.14 | 0.26 | 0.43 | 1.10 | 2.00 | 4.95 |

## Benign = noisy, lookahead gamma = 0.5

Benign events/day ≈ 1516; benign ASCENT chains/day ≈ 4.02; benign scored hops/day ≈ 771.00

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT + Session-Seeking (combined) | noisy | 0.90 | 0.90 | 0.96 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | mimic | 0.90 | 0.90 | 0.94 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | slow | 0.99 | 0.99 | 1.00 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | ambush | 0.01 | 0.01 | 0.31 | 0.97 | 0.97 | 0.99 |
| ASCENT + Session-Seeking (combined) | *FA/day* | 0.05 | 0.10 | 0.60 | 1.10 | 1.95 | 4.19 |
| Session-Seeking Test only (NEW) | noisy | 0.73 | 0.90 | 0.90 | 0.90 | 0.90 | 0.90 |
| Session-Seeking Test only (NEW) | mimic | 0.76 | 0.91 | 0.91 | 0.91 | 0.91 | 0.91 |
| Session-Seeking Test only (NEW) | slow | 0.94 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | ambush | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 |
| Session-Seeking Test only (NEW) | *FA/day* | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 | 0.05 |
| ASCENT-core (gain CUSUM) | noisy | 0.00 | 0.00 | 0.28 | 0.99 | 0.99 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.00 | 0.00 | 0.23 | 0.90 | 0.90 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.10 | 0.16 | 0.53 | 0.94 | 0.94 | 1.00 |
| ASCENT-core (gain CUSUM) | ambush | 0.00 | 0.00 | 0.33 | 1.00 | 1.00 | 1.00 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.10 | 0.21 | 0.76 | 0.95 | 1.19 | 4.19 |
| ASCENT e-value (conformal) | noisy | 0.07 | 0.07 | 0.07 | 0.69 | 0.69 | 0.69 |
| ASCENT e-value (conformal) | mimic | 0.11 | 0.14 | 0.14 | 0.60 | 0.60 | 0.60 |
| ASCENT e-value (conformal) | slow | 0.10 | 0.13 | 0.13 | 0.67 | 0.67 | 0.67 |
| ASCENT e-value (conformal) | ambush | 0.07 | 0.08 | 0.08 | 0.69 | 0.69 | 0.69 |
| ASCENT e-value (conformal) | *FA/day* | 0.10 | 0.10 | 0.10 | 0.55 | 0.55 | 0.55 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.12 | 0.24 | 0.40 | 1.02 | 2.38 | 5.45 |
| Triple novelty (first-seen style) | noisy | 0.00 | 0.01 | 0.02 | 0.10 | 0.22 | 0.54 |
| Triple novelty (first-seen style) | mimic | 0.00 | 0.00 | 0.04 | 0.10 | 0.20 | 0.47 |
| Triple novelty (first-seen style) | slow | 0.00 | 0.01 | 0.06 | 0.11 | 0.20 | 0.48 |
| Triple novelty (first-seen style) | ambush | 0.00 | 0.02 | 0.04 | 0.11 | 0.19 | 0.50 |
| Triple novelty (first-seen style) | *FA/day* | 0.17 | 0.31 | 0.48 | 1.00 | 2.19 | 5.40 |

## Benign = noisy, lookahead gamma = 0.0

Benign events/day ≈ 1516; benign ASCENT chains/day ≈ 4.07; benign scored hops/day ≈ 768.93

Recall *before tier-0 is reached* at a fixed alert budget (threshold chosen on 14 benign days before the test window). FA = measured false alerts/day on 14 benign test days.

| Detector | Variant | @0.1/day | @0.25/day | @0.5/day | @1/day | @2/day | @5/day |
|---|---|---|---|---|---|---|---|
| ASCENT + Session-Seeking (combined) | noisy | 0.89 | 0.89 | 0.93 | 0.96 | 0.96 | 1.00 |
| ASCENT + Session-Seeking (combined) | mimic | 0.89 | 0.89 | 0.93 | 0.98 | 0.98 | 1.00 |
| ASCENT + Session-Seeking (combined) | slow | 0.99 | 0.99 | 0.99 | 1.00 | 1.00 | 1.00 |
| ASCENT + Session-Seeking (combined) | ambush | 0.01 | 0.01 | 0.27 | 0.73 | 0.73 | 0.99 |
| ASCENT + Session-Seeking (combined) | *FA/day* | 0.02 | 0.02 | 0.31 | 1.12 | 1.86 | 4.14 |
| Session-Seeking Test only (NEW) | noisy | 0.73 | 0.90 | 0.90 | 0.90 | 0.90 | 0.90 |
| Session-Seeking Test only (NEW) | mimic | 0.74 | 0.90 | 0.90 | 0.90 | 0.90 | 0.90 |
| Session-Seeking Test only (NEW) | slow | 0.93 | 0.99 | 0.99 | 0.99 | 0.99 | 0.99 |
| Session-Seeking Test only (NEW) | ambush | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 | 0.01 |
| Session-Seeking Test only (NEW) | *FA/day* | 0.02 | 0.02 | 0.02 | 0.02 | 0.02 | 0.02 |
| ASCENT-core (gain CUSUM) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |
| ASCENT-core (gain CUSUM) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |
| ASCENT-core (gain CUSUM) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 1.00 |
| ASCENT-core (gain CUSUM) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.99 |
| ASCENT-core (gain CUSUM) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 4.14 |
| ASCENT e-value (conformal) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| ASCENT e-value (conformal) | *FA/day* | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | noisy | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | mimic | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | slow | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | ambush | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 |
| Edge-rarity, structural (Euler-like proxy) | *FA/day* | 0.12 | 0.24 | 0.40 | 1.02 | 2.38 | 5.45 |
| Triple novelty (first-seen style) | noisy | 0.00 | 0.01 | 0.02 | 0.10 | 0.22 | 0.54 |
| Triple novelty (first-seen style) | mimic | 0.00 | 0.00 | 0.04 | 0.10 | 0.20 | 0.47 |
| Triple novelty (first-seen style) | slow | 0.00 | 0.01 | 0.06 | 0.11 | 0.20 | 0.48 |
| Triple novelty (first-seen style) | ambush | 0.00 | 0.02 | 0.04 | 0.11 | 0.19 | 0.50 |
| Triple novelty (first-seen style) | *FA/day* | 0.17 | 0.31 | 0.48 | 1.00 | 2.19 | 5.40 |

## Calibration data available to the e-value statistic

Benign scored hops collected in the 7-day calibration window, per Mondrian group (design doc §9.4: too few hops caps the evidence a single hop can carry):

```
{
 "helpdesk|ws": 8,
 "*|*": 8
}
```
