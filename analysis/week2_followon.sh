#!/bin/sh
# Plan 2026-12-01 D5: after the bank v2.1 build (analysis/week2_cpu_queue.sh prints "build done"), the ceiling check on
# the bank alone, then the rule seller's continuations, then the full reference report. Exits if the queue fails.
cd "/Users/randallbennington/Bazaar Markets" || exit 1
Q=runs/week2_cpu_queue.log
until grep -q "build done" $Q; do
  if grep -q "exited\|not complete" $Q; then echo "queue failed: $(grep 'exited\|not complete' $Q | tail -1)"; exit 1; fi
  sleep 300
done
echo "build seen $(date '+%Y-%m-%d %H:%M:%S')"
PYTHONPATH=. .venv/bin/python -m analysis.state_bank_v21_reference --phase report || exit 1
echo "ceiling report done $(date '+%Y-%m-%d %H:%M:%S')"
for i in 1 2; do
  PYTHONPATH=. .venv/bin/python -m analysis.state_bank_v21_reference --phase rule --workers 7 --max-secs 36000 || exit 1
  tail -1 runs/state_bank_v21/reference_run.log | grep -q "complete True" && break
done
PYTHONPATH=. .venv/bin/python -m analysis.state_bank_v21_reference --phase report || exit 1
echo "reference report done $(date '+%Y-%m-%d %H:%M:%S')"
