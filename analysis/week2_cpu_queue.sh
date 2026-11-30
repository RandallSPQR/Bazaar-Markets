#!/bin/sh
# Plan 2026-12-01: Stage 3 main run (A1, A3; one block of at most 10 h, resumed once if needed) and its analysis,
# then the Stage 2 replay by set (D2: analysis/state_bank_v21_driver.sh).
cd "/Users/randallbennington/Bazaar Markets" || exit 1
T="engine 1.3.2 (fb6245d): tests/test_v132.py 12 passed (1.3.1 digests reproduce); full suite runs/tests_132.log; pilot gates pass (runs/pilot_agent_shoppers/gates.json)"
for i in 1 2; do
  echo "stage 3 block $i start $(date '+%Y-%m-%d %H:%M:%S')"
  PYTHONPATH=. .venv/bin/python -m analysis.agent_shoppers --phase run --workers 7 --max-secs 36000 --tests "$T" || { echo "stage 3 exited $?"; exit 1; }
  if tail -1 runs/agent_shoppers/run.log | grep -q "complete True"; then break; fi
done
tail -1 runs/agent_shoppers/run.log | grep -q "complete True" || { echo "stage 3 not complete"; exit 2; }
PYTHONPATH=. .venv/bin/python -m analysis.agent_shoppers --phase analyse --tests "$T" || exit 1
echo "stage 3 done $(date '+%Y-%m-%d %H:%M:%S')"
sh analysis/state_bank_v21_driver.sh
