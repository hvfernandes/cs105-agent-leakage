#!/bin/zsh
# Main study: 4 models x 24 runs, then jury and observer. Keeps the Mac and screen awake (caffeinate).
# A model that stops (error or watchdog) does not stop the next one. Log: experiment/runs/overnight.log
cd "$(dirname "$0")/.."
export CS105_HEADED=1
for m in luna haiku deepseek glm; do
  echo "=== $m $(date)"
  .venv/bin/python experiment/study_v3.py run experiment/runs/main-$m --model $m
done
for m in luna haiku deepseek glm; do
  echo "=== jury $m $(date)"
  .venv/bin/python experiment/jury_v3.py jury experiment/runs/main-$m
  .venv/bin/python experiment/jury_v3.py observer experiment/runs/main-$m
done
echo "=== done $(date)"
