#!/usr/bin/env bash
# Starts hovis.launch.py with the virtual HOVIS Lite (no rosbridge, no SLAM) and runs hovis_smoke.py.
set -eo pipefail
source install/setup.bash
log=/tmp/hovis_launch.log
ros2 launch herkulex_buddy hovis.launch.py rosbridge:=false > "$log" 2>&1 &
launch=$!
trap 'kill $launch 2>/dev/null || true; echo "----- launch log -----"; cat "$log"' EXIT
python3 "$(dirname "$0")/hovis_smoke.py"
