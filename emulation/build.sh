#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 generate.py --check
arduino-cli compile -b arduino:avr:uno --output-dir "$PWD/wokwi/build" wokwi
if [[ ${1:-} == --all ]]; then
  for role in satellite ground; do
    arduino-cli compile -b arduino:avr:uno --libraries ../hardware/libraries \
      --output-dir "$PWD/avr/build/$role" "../hardware/$role"
  done
fi
