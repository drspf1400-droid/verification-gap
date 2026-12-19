#!/usr/bin/env bash
# Run the full experiment. Requires Linux + openssh-server.
set -euo pipefail

cd "$(dirname "$0")"

python3 corpus/generate.py
python3 src/run_experiment.py --repeats 3
python3 src/run_guarded.py
python3 src/analyze.py
python3 src/make_figure.py

cd second-target
python3 generate.py
python3 run.py
