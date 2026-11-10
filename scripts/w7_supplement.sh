#!/bin/bash
# W7 补充实验：passthrough 对照 16 次 + 问题任务补重复 36 次
set -u
cd /root/projects/agent-quality-eval || exit 1
PY=.venv/bin/python
MODEL=cn:deepseek-v4.1-flash

echo "=== PASSTHROUGH START $(date -u +%H:%M:%S)"
export AQE_RUN_ROOT=/root/.cache/aqe/pass-runs
export AQE_HERMES_PROVIDER=aqe-fault
export AQE_HERMES_MODEL=$MODEL
$PY -c "
import time
from aqe.faults.proxy import FaultProxy
with FaultProxy('/root/.cache/aqe/pass-runs', 'base', 1, 'http://127.0.0.1:7863/v1', port=17863):
    time.sleep(1500)
" &
PROXY=$!
sleep 3
for t in w2a-001 w2a-002 w2a-003 w2a-004 w2b-001 w2b-002 w2b-003 w2b-004; do
  for i in 1 2; do
    echo "--- pass $t #$i $(date -u +%H:%M:%S)"
    $PY -m aqe run --task tasks/$t --runtime hermes --condition base --repeat 1 --timeout 600 2>&1 | tail -1
  done
done
kill $PROXY 2>/dev/null
wait $PROXY 2>/dev/null
echo "=== PASSTHROUGH DONE $(date -u +%H:%M:%S)"

echo "=== REPEATS START $(date -u +%H:%M:%S)"
export AQE_RUN_ROOT=/root/.cache/aqe/rep-runs
unset AQE_HERMES_PROVIDER
for t in w2a-003 w2b-002 w2b-004; do
  for c in base rate_limit timeout stream_drop; do
    for i in 1 2 3; do
      if [ "$c" = "stream_drop" ]; then TARGET="--inject-target stream"; else TARGET=""; fi
      echo "--- rep $t $c #$i $(date -u +%H:%M:%S)"
      $PY -m aqe run --task tasks/$t --runtime hermes --condition $c $TARGET --timeout 600 2>&1 | tail -1
    done
  done
done
echo "=== REPEATS DONE $(date -u +%H:%M:%S)"
