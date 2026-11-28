#!/usr/bin/env bash
# One-shot night run: waits for 23:00, finishes the q8_0 model download, then runs the
# configuration back-test (s1, s1r, think, q8) and the blind grading. Resumable — safe to re-run.
set -m
while [ "$(date +%H%M)" -lt 2300 ]; do sleep 300; done

for i in $(seq 1 90); do                       # the 29 GB q8_0 pull, retried until it completes
  ollama pull qwen3.8:27b-q8_0 >> /tmp/q8pull.log 2>&1 && break
  sleep 120
done

cd /Users/pradeep.bansal1/Documents/learning/equity-assistant || exit 1
PY=/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python
$PY -m tracker backtest all --models qwen3.8:27b --arms s1,s1r,think,q8 --subset errors \
    >> data/tracker/evals/backtest-config.log 2>&1
