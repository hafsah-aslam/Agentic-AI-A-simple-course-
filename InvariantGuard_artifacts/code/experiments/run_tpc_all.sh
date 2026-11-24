#!/usr/bin/env bash
# Large-data experiments (TPC-C 20 warehouses, TPC-DS SF1). Needs a PostgreSQL 16 server (IG_PG), as for reproduce.sh.
# Usage: ./run_tpc_all.sh [--load]     (--load rebuilds both databases first, about 3 minutes)
set -euo pipefail
cd "$(dirname "$0")"
if [ "${1:-}" = "--load" ]; then python3 tpcc_load.py 20 tpcc_w20; python3 tpcds_load.py 1 tpcds_sf1; python3 tpcc_load.py 1 tpcc_w1; fi
python3 check_oracle.py                 # rollback oracle against the released clone oracle (one-warehouse TPC-C)
python3 run_tpc.py tpcc                 # admission, baselines, shadow-only ablation, cascade-vector check
python3 run_tpc.py tpcds
python3 run_tpc_bounds.py tpcc          # certified bounds against the optimizer, with and without extended statistics
python3 run_tpc_bounds.py tpcds
