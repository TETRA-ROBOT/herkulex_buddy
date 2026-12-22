"""Calls the HOVIS node's services the way HOVIS Studio does and checks the answers.

Run while `ros2 launch herkulex_buddy hovis.launch.py` (virtual robot) is up.
"""
import json
import sys
import time
from pathlib import Path

import rclpy
from herkulex_buddy_interfaces.msg import HovisStatus, WalkSetting
from herkulex_buddy_interfaces.srv import CalibrateServos, MapPose, OpenMap, SetWalk, WalkSteps
from rclpy.node import Node


class Smoke(Node):
    def __init__(self):
        super().__init__('hovis_smoke')
        self.status = None
        self.create_subscription(HovisStatus, '/hovis/status', self.on_status, 10)

    def on_status(self, msg):
        self.status = msg

    def call(self, srv, service, **fields):
        client = self.create_client(srv, service)
        if not client.wait_for_service(timeout_sec=40.0):
            fail(f'{service} never came up')
        req = srv.Request()
        for k, v in fields.items():
            setattr(req, k, v)
        future = client.call_async(req)
        rclpy.spin_until_future_complete(self, future, timeout_sec=30.0)
        if not future.done():
            fail(f'{service} did not answer')
        res = future.result()
        print(f'{service}: ok={res.ok} {res.message}', flush=True)
        return res

    def wait_status(self, test, seconds=30.0):
        end = time.time() + seconds
        while time.time() < end:
            rclpy.spin_once(self, timeout_sec=0.2)
            if self.status is not None and test(self.status):
                return self.status
        fail('status never got there')


def fail(what):
    print(f'::error title=hovis smoke::{what}', flush=True)
    sys.exit(f'!! {what}')


def check(cond, what):
    if not cond:
        fail(what)
    print(f'   ✓ {what}')


def main():
    rclpy.init()
    n = Smoke()
    st = n.wait_status(lambda s: True, 40.0)
    check(st.robot == 'lite' and st.simulated, f'status from the virtual lite ({len(st.servos)} servos, {len(st.walks)} walks)')

    r = n.call(CalibrateServos, '/hovis/calibrate_servos', ids=[3, 4])
    pos = list(r.positions)
    check(r.ok and len(pos) == 2 and min(pos) >= 0, f'servos 3, 4 read {pos}')
    want = [pos[0] + 9, pos[1] - 12]
    r = n.call(CalibrateServos, '/hovis/calibrate_servos', ids=[3, 4], targets=want, apply=True)
    check(r.ok and all(abs(a - b) <= 2 for a, b in zip(r.positions, want)), f'zero moved to {list(r.positions)}, differences {list(r.differences)}')
    r = n.call(CalibrateServos, '/hovis/calibrate_servos', ids=[3, 4], clear=True)
    check(list(r.differences) == [0, 0], 'calibration cleared')
    r = n.call(CalibrateServos, '/hovis/calibrate_servos', ids=[3], targets=[pos[0] + 400], apply=True)
    check(not r.ok and r.errors[0], f'too far refused: {r.errors[0]}')

    before = n.status.steps
    r = n.call(WalkSteps, '/hovis/walk_steps', walk='forward', count=2)
    check(r.ok, 'walk_steps accepted')
    n.wait_status(lambda s: s.calibrating, 10.0)
    st = n.wait_status(lambda s: not s.calibrating, 40.0)
    check(st.steps >= before + 2 and st.measured_seconds > 0, f'walked {st.steps - before} steps, one took {st.measured_seconds:.2f}s')
    setting = WalkSetting(walk='forward', motion=1, dx=0.05, dy=0.0, turn=0.0, seconds=1.3)
    check(n.call(SetWalk, '/hovis/set_walk', setting=setting).ok, 'set_walk saved')
    saved = json.loads((Path.home() / '.hovis' / 'lite_walks.json').read_text())
    check(abs(saved['walks']['forward']['dx'] - 0.05) < 1e-9, 'walk file written')
    st = n.wait_status(lambda s: any(w.walk == 'forward' and abs(w.dx - 0.05) < 1e-6 for w in s.walks), 5.0)
    check(True, 'status shows the new walk')

    check(not n.call(MapPose, '/hovis/goto', x=1.0, y=0.5, yaw=0.0).ok, 'goto refused while navigation is off')
    check(not n.call(OpenMap, '/hovis/navigation', name='nowhere').ok, 'unknown map refused')
    check(n.call(MapPose, '/hovis/set_pose', x=0.0, y=0.0, yaw=0.0).ok, 'set_pose published')
    print('all good')
    n.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    try:
        main()
    except Exception:  # noqa: BLE001 - shown on the run page
        import traceback
        text = traceback.format_exc()
        print(text)
        print('::error title=hovis smoke crashed::' + text.replace('%', '%25').replace('\n', '%0A'), flush=True)
        sys.exit(1)
