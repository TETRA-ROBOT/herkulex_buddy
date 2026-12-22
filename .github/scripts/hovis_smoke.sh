#!/usr/bin/env bash
# Starts hovis.launch.py with the virtual HOVIS Lite (no rosbridge, no SLAM) and runs hovis_smoke.py.
set -eo pipefail
source install/setup.bash
log=/tmp/hovis_launch.log
ros2 launch herkulex_buddy hovis.launch.py rosbridge:=false > "$log" 2>&1 &
launch=$!
finish() {
  code=$?
  kill $launch 2>/dev/null || true
  echo "----- launch log -----"
  cat "$log"
  # the log tail as an annotation, which shows on the run page without signing in
  if [ $code -ne 0 ]; then
    echo "::error title=launch log::$(tail -n 40 "$log" | sed 's/%/%25/g' | sed ':a;N;$!ba;s/\n/%0A/g')"
  fi
}
trap finish EXIT
python3 "$(dirname "$0")/hovis_smoke.py"
