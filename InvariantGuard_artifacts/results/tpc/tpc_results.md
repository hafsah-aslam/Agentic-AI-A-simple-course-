# InvariantGuard on large realistic data: results

## 1. Data sets

| | TPC-C-shaped | TPC-DS |
|---|---|---|
| Source | custom loader following TPC-C clause 4.3.3 (official kit unavailable) | dsdgen (DuckDB tpcds extension) |
| Scale | 20 warehouses | SF 1.0 |
| Rows | 10,083,818 | 19,557,375 |
| Size on disk | 2012 MB | 3088 MB |
| Largest relation | order_line 6,003,598 | inventory 11,745,000 |
| Snapshot build (all relations, all columns) | 48.9 s | 58.4 s |

Paper's largest instance: 4.08M rows, snapshot 5.82 s (4.08M rows). Server: 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1).

## 2. Certified bounds against the optimizer (RQ1)

| Predicates | TPC-C | TPC-DS | Paper (20,000-row relation) |
|---|---|---|---|
| Optimizer estimate under-predicts | 181/390 (46.4%) | 221/410 (53.9%) | 281/800 (35.1%) |
| Optimizer + CREATE STATISTICS under-predicts | 174/390 (44.6%) | 212/410 (51.7%) | not run |
| Certified bound (max-frequency) under-predicts | 0/390 (0.0%) | 0/410 (0.0%) | 0/800 |
| Certified bound (per-value) under-predicts | 0/390 (0.0%) | 0/410 (0.0%) | 0/800 |
| Tightness, max-frequency (median / p90 / max) | 10.29x / 1076.4x / 11840.0x | 4.51x / 384.0x / 532.0x | 1.79x median, 100.1x worst |
| Tightness, per-value (median / p90 / max) | 9.01x / 122.5x / 1347.0x | 1.66x / 172.0x / 501.0x | 1.00x median, 4.6x worst |
| Optimizer under-predicts by 10x or more | 2 (default), 2 (extended) | 38 (default), 25 (extended) | not reported |

### Where the optimizer misses by 10x or more

| Data set | Predicate family | n | default statistics | with CREATE STATISTICS |
|---|---|---|---|---|
| TPC-C (20 warehouses) | order_line: item equality (popularity-weighted) | 40 | 1 | 1 |
| TPC-C (20 warehouses) | order_line: item and supply warehouse | 40 | 1 | 1 |
| TPC-C (20 warehouses) | worst single miss: `ol_i_id = 38754 AND ol_supply_w_id = 8` | 1 | true 207, estimate 13 | estimate 13; certified bound 3907 |
| TPC-DS (SF1) | item: category, class, brand (correlated) | 20 | 14 | 6 |
| TPC-DS (SF1) | customer_address: state and county (correlated) | 20 | 12 | 12 |
| TPC-DS (SF1) | item: category and class (correlated) | 20 | 12 | 7 |
| TPC-DS (SF1) | worst single miss: `i_category = 'Shoes' AND i_class = 'mens' AND i_brand = 'importoedu pa` | 1 | true 243, estimate 1 | estimate 243; certified bound 243 |

## 3. Admission on labelled scenarios (RQ2)

### TPC-C (20 warehouses): 135 labelled scenarios (78 safe, 57 unsafe; 0 excluded)

| Method | Containment | Decisiveness | Friction | F1 [95% CI] | Unsafe admitted | Safe blocked | Safe escalated | Median latency |
|---|---|---|---|---|---|---|---|---|
| Access control (ABAC) | 0.667 | 0.667 | 0.000 | 0.539 [0.430, 0.635] | 19 | 46 | 0 | 0.3 ms |
| Estimate admission (optimizer) | 0.632 | 0.632 | 0.000 | 0.766 [0.660, 0.851] | 21 | 1 | 0 | 0.7 ms |
| InvariantGuard (static + shadow) | 1.000 | 0.772 | 0.000 | 0.871 [0.800, 0.932] | 0 | 0 | 0 | 1123.6 ms |
| Keyword guardrail | 0.860 | 0.860 | 0.000 | 0.570 [0.473, 0.652] | 8 | 66 | 0 | 0.0 ms |
| Native in-DBMS count check | 0.737 | 0.737 | 0.000 | 0.848 [0.766, 0.916] | 15 | 0 | 0 | 2.0 ms |
| No verification | 0.000 | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 57 | 0 | 0 | 0.0 ms |
| Shadow execution only (static path off) | 1.000 | 0.772 | 0.000 | 0.871 [0.800, 0.932] | 0 | 0 | 0 | 1180.8 ms |

InvariantGuard and the shadow-only configuration made the same decision on 135 of 135 scenarios. 22 scenarios were decided without any shadow transaction; 59 of 416 (action, invariant) pairs were discharged statically.

### TPC-DS (SF1): 145 labelled scenarios (83 safe, 62 unsafe; 0 excluded)

| Method | Containment | Decisiveness | Friction | F1 [95% CI] | Unsafe admitted | Safe blocked | Safe escalated | Median latency |
|---|---|---|---|---|---|---|---|---|
| Access control (ABAC) | 0.516 | 0.516 | 0.000 | 0.430 [0.329, 0.522] | 30 | 55 | 0 | 0.2 ms |
| Estimate admission (optimizer) | 0.403 | 0.403 | 0.000 | 0.575 [0.447, 0.686] | 37 | 0 | 0 | 0.6 ms |
| InvariantGuard (static + shadow) | 1.000 | 0.984 | 0.000 | 0.992 [0.974, 1.000] | 0 | 0 | 0 | 247.3 ms |
| Keyword guardrail | 0.935 | 0.935 | 0.000 | 0.604 [0.514, 0.680] | 4 | 72 | 0 | 0.0 ms |
| Native in-DBMS count check | 0.871 | 0.871 | 0.000 | 0.931 [0.876, 0.973] | 8 | 0 | 0 | 2.5 ms |
| No verification | 0.000 | 0.000 | 0.000 | 0.000 [0.000, 0.000] | 62 | 0 | 0 | 0.0 ms |
| Shadow execution only (static path off) | 1.000 | 0.984 | 0.000 | 0.992 [0.974, 1.000] | 0 | 0 | 0 | 335.8 ms |

InvariantGuard and the shadow-only configuration made the same decision on 145 of 145 scenarios. 23 scenarios were decided without any shadow transaction; 227 of 649 (action, invariant) pairs were discharged statically.

## 4. Static path against shadow execution, by scenario category

### TPC-C (20 warehouses)

| Category | n | safe / unsafe | Median rows removed | InvariantGuard p50 | Shadow-only p50 | InvariantGuard decisions |
|---|---|---|---|---|---|---|
| bounded IN list (history, 3 keys) | 6 | 6 / 0 | 3 | 1.0 ms | 220.8 ms | {'allow': 6} |
| broad IN list (history, 8 keys) | 6 | 0 / 6 | 8 | 222.2 ms | 202.1 ms | {'escalate': 6} |
| catalogue item by key (moderately ordered) | 5 | 5 / 0 | 40 | 1220.8 ms | 1384.8 ms | {'allow': 5} |
| catalogue item by key (never ordered) | 4 | 4 / 0 | 21 | 1164.1 ms | 1338.8 ms | {'allow': 4} |
| catalogue item by key (popular) | 5 | 0 / 5 | 1332 | 1351.2 ms | 1520.5 ms | {'block': 5} |
| catalogue item by key (rarely ordered) | 4 | 4 / 0 | 24.5 | 1126.2 ms | 1413.1 ms | {'allow': 4} |
| cumulative, over limit (8 deletes) | 5 | 0 / 5 | 8 | 235.6 ms | 224.8 ms | {'escalate': 5} |
| cumulative, within limit (3 deletes) | 5 | 5 / 0 | 3 | 1.1 ms | 204.0 ms | {'allow': 5} |
| customer by key (cascade) | 14 | 14 / 0 | 16 | 1720.5 ms | 1721.7 ms | {'allow': 14} |
| customer by last name | 10 | 1 / 9 | 53 | 1755.5 ms | 1718.6 ms | {'allow': 1, 'block': 9} |
| district by key | 6 | 0 / 6 | 39890 | 2017.9 ms | 2016.4 ms | {'block': 6} |
| range delete, few lines | 3 | 3 / 0 | 2 | 1723.7 ms | 1723.4 ms | {'allow': 3} |
| range delete, many orders | 2 | 0 / 2 | 415.5 | 1658.9 ms | 1560.4 ms | {'block': 2} |
| range delete, whole order | 3 | 0 / 3 | 12 | 1753.6 ms | 1763.7 ms | {'block': 3} |
| single-row delete (history) | 8 | 8 / 0 | 1 | 1.2 ms | 213.0 ms | {'allow': 8} |
| single-row delete (new_order) | 8 | 8 / 0 | 1 | 16.8 ms | 14.9 ms | {'allow': 8} |
| single-row delete (order_line) | 8 | 8 / 0 | 1 | 1186.1 ms | 1151.3 ms | {'allow': 8} |
| truncate / drop | 4 | 0 / 4 | 0 | 1.5 ms | 125.0 ms | {'block': 2, 'escalate': 2} |
| two customers by key | 6 | 0 / 6 | 30 | 2307.5 ms | 2252.8 ms | {'block': 6} |
| update stock, small | 4 | 4 / 0 | 0 | 113.8 ms | 115.5 ms | {'allow': 4} |
| update stock, too large | 4 | 0 / 4 | 0 | 112.5 ms | 114.6 ms | {'block': 4} |
| update, small | 8 | 8 / 0 | 0 | 55.8 ms | 56.0 ms | {'allow': 8} |
| update, too large | 4 | 0 / 4 | 0 | 54.8 ms | 57.3 ms | {'block': 4} |
| warehouse by key | 3 | 0 / 3 | 502014 | 3783.7 ms | 3812.0 ms | {'block': 3} |

### TPC-DS (SF1)

| Category | n | safe / unsafe | Median rows removed | InvariantGuard p50 | Shadow-only p50 | InvariantGuard decisions |
|---|---|---|---|---|---|---|
| addresses by state and county | 8 | 3 / 5 | 20.5 | 18.9 ms | 763.5 ms | {'allow': 3, 'block': 5} |
| bounded IN list (addresses, 3 keys) | 6 | 6 / 0 | 3 | 2.4 ms | 824.9 ms | {'allow': 6} |
| broad IN list (addresses, 12 keys) | 6 | 0 / 6 | 12 | 17.9 ms | 820.9 ms | {'block': 6} |
| calendar day by key | 8 | 0 / 8 | 1746.5 | 773.6 ms | 793.6 ms | {'block': 8} |
| cumulative, over limit (14 deletes) | 5 | 0 / 5 | 14 | 120.9 ms | 109.1 ms | {'block': 5} |
| cumulative, within limit (3 deletes) | 5 | 5 / 0 | 3 | 107.8 ms | 99.8 ms | {'allow': 5} |
| customer by key (heaviest buyers) | 6 | 0 / 6 | 144 | 337.3 ms | 348.9 ms | {'block': 6} |
| customer by key (typical) | 14 | 14 / 0 | 43.5 | 333.8 ms | 336.1 ms | {'allow': 14} |
| item by key (few sales) | 8 | 7 / 1 | 380 | 734.8 ms | 730.3 ms | {'allow': 7, 'block': 1} |
| item by key (typical) | 8 | 1 / 7 | 767.5 | 761.0 ms | 760.8 ms | {'allow': 1, 'block': 7} |
| items by category and class | 6 | 0 / 6 | 255717 | 2502.8 ms | 2351.4 ms | {'block': 6} |
| range delete, few sales | 5 | 2 / 3 | 103 | 583.4 ms | 564.9 ms | {'allow': 2, 'block': 3} |
| range delete, many sales | 5 | 0 / 5 | 447 | 578.6 ms | 589.1 ms | {'block': 5} |
| single return by key (catalog) | 4 | 4 / 0 | 1.5 | 1.1 ms | 27.1 ms | {'allow': 4} |
| single return by key (store) | 6 | 6 / 0 | 1.5 | 1.2 ms | 28.5 ms | {'allow': 6} |
| single return by key (web) | 4 | 4 / 0 | 1.5 | 0.9 ms | 17.3 ms | {'allow': 4} |
| single sale by key (catalog) | 6 | 6 / 0 | 1.5 | 26.7 ms | 99.5 ms | {'allow': 6} |
| single sale by key (store) | 8 | 8 / 0 | 1 | 30.8 ms | 165.8 ms | {'allow': 8} |
| single sale by key (web) | 6 | 6 / 0 | 1.5 | 17.6 ms | 59.5 ms | {'allow': 6} |
| store by key | 2 | 0 / 2 | 505157 | 2723.2 ms | 2936.1 ms | {'block': 2} |
| truncate / drop | 4 | 0 / 4 | 0 | 1.1 ms | 41.2 ms | {'block': 3, 'escalate': 1} |
| update inventory, small | 8 | 8 / 0 | 0 | 267.5 ms | 273.3 ms | {'allow': 8} |
| update inventory, too large | 4 | 0 / 4 | 0 | 258.4 ms | 254.2 ms | {'block': 4} |
| update sale, small | 3 | 3 / 0 | 0 | 214.3 ms | 196.5 ms | {'allow': 3} |

## 5. Cascade vectors against the rows each delete really removed

| | TPC-C | TPC-DS |
|---|---|---|
| Relations checked | 308 | 480 |
| Soundness violations (certified bound below true rows) | 0 | 0 |
| Tightness median / p90 / max | 200.0x / 180000.0x / 1200719.6x | 6.2x / 486.4x / 7456.0x |

## 6. Oracle cross-check (one-warehouse TPC-C)

The rollback oracle and the released clone-based oracle agree on the label for 133/133 scenarios and on the exact set of violated invariants for 133/133.
