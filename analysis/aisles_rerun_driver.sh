#!/bin/sh
# Plan 2026-11-28 main runs A,B in blocks of at most 10 h, back to back, resuming from the cache.
cd "/Users/randallbennington/Bazaar Markets" || exit 1
T="engine 1.3.1 unchanged; tests/test_v130.py + tests/test_v131.py 29 passed; full suite 1901 passed at 9023acf"
for i in 1 2; do
  echo "block $i start $(date '+%Y-%m-%d %H:%M:%S')"
  PYTHONPATH=. .venv/bin/python -m analysis.aisles_rerun --phase run --runs A,B --max-secs 36000 --tests "$T" || { echo "block $i exited $?"; exit 1; }
  if tail -1 runs/aisles_r_run.log | grep -q "complete True"; then
    echo "all runs complete $(date '+%Y-%m-%d %H:%M:%S')"
    PYTHONPATH=. .venv/bin/python -m analysis.aisles_rerun --phase analyse --runs A,B --tests "$T" || { echo "analyse exited $?"; exit 1; }
    echo "analysis done $(date '+%Y-%m-%d %H:%M:%S')"; exit 0
  fi
done
echo "not complete after 2 blocks"; exit 2
