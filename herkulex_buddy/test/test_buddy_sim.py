import threading

import pytest

from herkulex_buddy import Buddy
from herkulex_buddy import protocol as p
from herkulex_buddy.motions import MotionError, builtin_motion, play_motion, resolve_motion
from herkulex_buddy.sim_bus import SimBus


class FakeClock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


@pytest.fixture
def world():
    clock = FakeClock()
    bus = SimBus({1: '0101', 2: '0602'}, clock=clock)
    return Buddy(bus=bus, ids=None), bus, clock


def test_find_and_detect_models(world):
    buddy, _bus, _clock = world
    assert buddy.ids == [1, 2]
    assert buddy.models == {1: 'DRS-0101', 2: 'DRS-0602'}


def test_move_reaches_goal_over_time(world):
    buddy, _bus, clock = world
    buddy.move(1, 45, seconds=1.0)
    clock.now += 0.5
    middle = buddy.state(1)
    assert middle.moving and 0 < middle.angle < 45 and middle.mood == '🤸'
    clock.now += 0.6
    done = buddy.state(1)
    assert not done.moving
    assert done.angle == pytest.approx(45, abs=0.4)
    assert done.strong and done.mood == '😊'


def test_move_many_uses_one_packet(world):
    buddy, bus, clock = world
    buddy.strong()
    bus.sent.clear()
    buddy.move_many({1: 30, 2: -30}, 0.5)
    assert len(bus.sent) == 1 and bus.sent[0][3] == p.BROADCAST_ID
    clock.now += 1
    assert buddy.angle(2) == pytest.approx(-30, abs=0.1)


def test_relaxed_servo_can_be_turned_by_hand(world):
    buddy, bus, _clock = world
    buddy.relax(1)
    bus.hand_turn(1, 512 + 100)
    state = buddy.state(1)
    assert state.mood == '😴' and state.angle == pytest.approx(32.5)


def test_color_and_errors(world):
    buddy, bus, _clock = world
    buddy.color(1, '빨강')
    assert buddy.state(1).color == 'red'
    with pytest.raises(ValueError):
        buddy.color(1, 'gold')
    bus.servos[0].ram[p.RAM_STATUS_ERROR] = 0x04
    hot = buddy.state(1)
    assert hot.problems == ['too_hot'] and hot.mood == '🥵'
    buddy.fix(1)
    assert buddy.state(1).problems == []


def test_change_id(world):
    buddy, _bus, _clock = world
    with pytest.raises(ValueError, match='이미'):
        buddy.change_id(1, 2)
    assert '7번' in buddy.change_id(1, 7)
    assert buddy.ids == [2, 7]
    assert buddy.ping(7) and not buddy.ping(1)


def test_spin_and_stop(world):
    buddy, _bus, clock = world
    buddy.spin(1, 500)
    start = buddy.angle(1)
    clock.now += 0.2
    assert buddy.angle(1) != start
    buddy.stop(1)
    here = buddy.angle(1)
    clock.now += 1
    assert buddy.angle(1) == pytest.approx(here, abs=0.4)


def test_builtin_motions_and_playback(world):
    buddy, _bus, _clock = world
    for name in ['wave', 'nod', 'dance', 'wiggle', 'rainbow']:
        motion = resolve_motion(name, buddy.ids)
        assert motion['frames']
    seen = []
    tiny = resolve_motion({'frames': [{'seconds': 0.01, 'angles': {'1': 10, '99': 5}}]}, buddy.ids)
    assert play_motion(buddy, tiny, on_frame=seen.append)
    assert seen == [0]
    stop = threading.Event()
    stop.set()
    assert play_motion(buddy, tiny, stop_event=stop) is False
    with pytest.raises(MotionError):
        builtin_motion('moonwalk', [1])
    with pytest.raises(MotionError):
        builtin_motion('wave', [])
