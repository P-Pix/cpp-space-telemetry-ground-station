#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bin=${1:-../build}
results=$(mktemp -d)
echo "Results: $results"
python3 generate.py --check
for mode in avr sketch; do
  for scenario in normal faults; do
    echo "$mode / $scenario"
    python3 run.py "$mode" "$results/$mode-$scenario" --case "$scenario" --bin "$bin"
  done
done
python3 test_rfc2217.py "$results/sketch-faults/uart.txt" "$results/rfc2217" --bin "$bin"
