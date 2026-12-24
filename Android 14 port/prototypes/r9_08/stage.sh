#!/bin/bash
# Run after R9-07 setup, before its synthetic module is installed.
set -euo pipefail
scratch=${1:?beta image directory}
python -B src/inventory.py "$scratch"
python -B src/overlay.py "$scratch" >resources.txt
bash src/build.sh
touch guest/probe
