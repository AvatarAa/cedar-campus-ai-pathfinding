#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
./build.sh
python3 generate_campus.py --seed 42 --layout all --output datasets/seed-42 --no-plots
python3 generate_campus.py --seed 2026 --layout all --output datasets/seed-2026 --no-plots
mkdir -p results
java -cp build/classes cedar.Main self-test generated
java -cp build/classes cedar.Main experiment generated results/seed-3720.csv 200 3720
java -cp build/classes cedar.Main experiment datasets/seed-42 results/seed-42.csv 200 42
java -cp build/classes cedar.Main experiment datasets/seed-2026 results/seed-2026.csv 200 2026
python3 scripts/summarize_results.py results/seed-*.csv --summary results/condition-summary.csv --paired results/paired-effects.csv
echo "Results saved under results/"
