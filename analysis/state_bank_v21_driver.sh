#!/bin/sh
# Plan 2026-12-01 D2: the bank v2.1 replay in three sets, each in blocks of at most 10 h (resuming from the cache),
# then the build. Prints "set <name> complete" after each set (the session pings Randall after pilot40).
cd "/Users/randallbennington/Bazaar Markets" || exit 1
T="engine 1.3.2 (fb6245d): tests/test_v132.py 12 passed (1.3.1 digests reproduce); full suite runs/tests_132.log"
for S in pilot40 private public_rest; do
  done_set=0
  for i in 1 2 3; do
    echo "set $S block $i start $(date '+%Y-%m-%d %H:%M:%S')"
    PYTHONPATH=. .venv/bin/python -m analysis.state_bank_v21 --phase run --set $S --workers 7 --min-swap-mb 0 --max-secs 36000 --tests "$T" || { echo "set $S block $i exited $?"; exit 1; }
    if grep "run: set $S " runs/state_bank_v21/state_bank_v21_run.log | tail -1 | grep -q "complete True"; then
      echo "set $S complete $(date '+%Y-%m-%d %H:%M:%S')"; done_set=1; break
    fi
  done
  [ $done_set = 1 ] || { echo "set $S not complete after 3 blocks"; exit 2; }
done
PYTHONPATH=. .venv/bin/python -m analysis.state_bank_v21 --phase build --workers 7 --tests "$T" || exit 1
echo "build done $(date '+%Y-%m-%d %H:%M:%S')"
