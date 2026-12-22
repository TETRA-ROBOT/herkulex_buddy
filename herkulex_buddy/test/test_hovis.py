"""HOVIS 관제(hovis_node)의 ROS 없이 도는 부분: 제어기 편지, 걷기, 가상 방, 지도 저장."""

import math
import time
from pathlib import Path

import pytest

from herkulex_buddy import Buddy, drc, maps
from herkulex_buddy import protocol as p
from herkulex_buddy.hovis import Gait, Step, apply_step, battery_percent, choose_walk, \
    get_profile, parse_ids, parse_step
from herkulex_buddy.sim_drc import SimDrc
from herkulex_buddy.sim_world import SimWorld, ray_distance


class FakeClock:
    def __init__(self):
        self.now = 50.0

    def __call__(self):
        return self.now


# HOVIS Studio 의 src/core/drc.js 가 만든 바이트 (node -e 로 뽑았어요)
STUDIO_DRC = {
    'play5': (lambda: drc.play_motion(5), 'ffff09fd16e6180500'),
    'ready7': (lambda: drc.play_motion(7, True), 'ffff09fd16e41a0701'),
    'stop': (drc.stop_motion, 'ffff09fd161ce2fe00'),
    'ram68': (lambda: drc.ram_read(68, 1), 'ffff09fd14a45a4401'),
    'torque_on': (lambda: drc.torque_all(True), 'ffff0afe03a25c340160'),
    'torque_off': (lambda: drc.torque_all(False), 'ffff0afe03c23c340100'),
    'stat': (drc.status, 'ffff07fd19e21c'),
}


@pytest.mark.parametrize('name', STUDIO_DRC)
def test_drc_packets_match_hovis_studio(name):
    make, expected = STUDIO_DRC[name]
    assert make().hex() == expected


def test_play_motion_rejects_bad_numbers():
    with pytest.raises(ValueError):
        drc.play_motion(128)


def test_sim_drc_plays_motions_and_passes_servo_packets():
    clock = FakeClock()
    bus = SimDrc({0: 'DRS-0101', 1: 'DRS-0101'}, clock=clock)
    bus.motion_seconds = {3: 1.5}
    buddy = Buddy(bus=bus, ids=[0, 1], model='DRS-0101')
    read = lambda: drc.playing_motion_from(  # noqa: E731
        bus.request(drc.ram_read(drc.RAM_PLAYING_MOTION, 1), drc.DRC_ID, drc.CMD_RAM_READ))
    assert read() == 0xFF
    bus.send(drc.play_motion(3))
    assert bus.played == [3] and read() == 3
    clock.now += 1.6
    assert read() == 0xFF
    bus.send(drc.torque_all(True))
    assert all(s.online and s.strong for s in buddy.states())


def test_profiles_and_settings():
    lite, fighter = get_profile('lite'), get_profile('Fighter')
    assert len(lite.ids) == 20 and len(fighter.ids) == 17
    assert parse_ids('0-3, 7') == [0, 1, 2, 3, 7]
    step = parse_step('motion=9, turn=-30', lite.walks['turn_right'])
    assert step.motion == 9 and step.dyaw == pytest.approx(math.radians(-30))
    assert step.seconds == lite.walks['turn_right'].seconds
    assert lite.walks['turn_right'].motion == 4  # 원래 설정은 그대로예요
    with pytest.raises(ValueError):
        parse_step('speed=3')
    with pytest.raises(ValueError):
        get_profile('genibo')
    assert battery_percent(7.6, 6.8, 8.4) == 50 and battery_percent(0, 6.8, 8.4) == -1


def test_choose_walk_picks_the_biggest_command():
    assert choose_walk(0, 0, 0) is None
    assert choose_walk(0.1, 0, 0) == 'forward'
    assert choose_walk(-0.1, 0.02, 0) == 'backward'
    assert choose_walk(0.02, 0, 0.6) == 'turn_left'
    assert choose_walk(0, -0.1, 0) == 'side_right'


def test_gait_finishes_each_step_and_counts_odometry():
    clock = FakeClock()
    walks = {'forward': Step(1, dx=0.1, seconds=1.0), 'turn_left': Step(3, dyaw=math.pi / 2, seconds=1.0)}
    gait = Gait(walks, clock)
    assert gait.tick(0.1, 0, 0).motion == 1
    clock.now += 0.5
    assert gait.tick(0, 0, 1.0) is None          # 걷는 중에는 다음 걸음을 기다려요
    assert gait.current_pose()[0] == pytest.approx(0.05)
    assert gait.velocity() == pytest.approx((0.1, 0, 0))
    clock.now += 0.6
    assert gait.tick(0, 0, 1.0).motion == 3        # 다 걸었으니 돌기
    clock.now += 1.0
    assert gait.tick(0.1, 0, 0).motion == 1
    clock.now += 1.0
    assert gait.tick(0, 0, 0) is None
    x, y, yaw = gait.current_pose()
    assert (x, y, yaw) == pytest.approx((0.1, 0.1, math.pi / 2))
    assert gait.count == 3 and gait.velocity() == (0, 0, 0)


def test_gait_skips_walks_without_a_motion_and_cancel_keeps_the_part_done():
    clock = FakeClock()
    gait = Gait({'forward': Step(1, dx=0.2, seconds=2.0), 'backward': Step(-1, dx=-0.1)}, clock)
    assert gait.tick(-0.1, 0, 0) is None
    gait.tick(0.1, 0, 0)
    clock.now += 0.5
    gait.cancel()
    assert gait.current_pose()[0] == pytest.approx(0.05) and not gait.busy()


def test_apply_step_turns_while_walking():
    x, y, yaw = apply_step((0, 0, 0), Step(1, dx=1.0, dyaw=math.pi / 2), 1.0)
    assert yaw == pytest.approx(math.pi / 2)
    assert x == pytest.approx(math.cos(math.pi / 4)) and y == pytest.approx(math.sin(math.pi / 4))


def test_sim_world_lidar_sees_the_walls():
    world = SimWorld(walls=[((2, -5), (2, 5))], start=(0, 0, 0), noise=0, seed=1)
    assert ray_distance((0, 0), 0, world.walls, 8) == pytest.approx(2)
    ranges = world.scan(beams=4, range_noise=0)
    # 빛은 뒤(-180°)부터 왼쪽으로 돌아요: 뒤, 오른쪽, 앞, 왼쪽
    assert math.isinf(ranges[0]) and ranges[2] == pytest.approx(2)


def test_sim_world_walks_with_a_little_error_and_stops_at_walls():
    world = SimWorld(walls=[((0.5, -5), (0.5, 5))], start=(0, 0, 0), noise=0.1, seed=3)
    step = Step(1, dx=0.2, seconds=1)
    world.follow(step, 0.5)
    world.follow(step, 1.0)
    assert 0.15 < world.truth[0] < 0.22 and not world.bumped
    for _ in range(5):
        step = Step(1, dx=0.2, seconds=1)
        world.follow(step, 1.0)
    assert world.truth[0] < 0.5 - world.radius + 1e-9 and world.bumped


def test_default_room_keeps_the_robot_inside():
    world = SimWorld(seed=0)
    ranges = [r for r in world.scan() if not math.isinf(r)]
    assert len(ranges) == 360 and max(ranges) < 7.6


def test_save_map_writes_map_server_files(tmp_path):
    # 2x2 지도: 아래 줄 [모름, 비었음], 위 줄 [막힘, 애매함]
    path = maps.save_map(str(tmp_path), '거실 1/2', 2, 2, 0.05, (-1.0, -2.0, 0.0), [-1, 0, 100, 50])
    assert path.name == '거실_1_2.yaml'
    pgm = (tmp_path / '거실_1_2.pgm').read_bytes()
    assert pgm.startswith(b'P5\n') and pgm.endswith(bytes([maps.OCCUPIED, maps.UNKNOWN, maps.UNKNOWN, maps.FREE]))
    text = path.read_text(encoding='utf-8')
    assert 'image: 거실_1_2.pgm' in text and 'origin: [-1.000000, -2.000000, 0.000000]' in text
    assert maps.list_maps(str(tmp_path)) == ['거실_1_2']
    with pytest.raises(ValueError):
        maps.safe_name(' / ')
    with pytest.raises(ValueError):
        maps.to_pgm(3, 3, [0])


def test_torque_packet_reaches_every_sim_servo():
    bus = SimDrc({1: 'DRS-0101', 2: 'DRS-0101'})
    bus.send(drc.torque_all(True))
    assert all(s.ram[p.RAM_TORQUE] == p.TORQUE_ON for s in bus.servos)


# ─── 서보 영점 보정 ───────────────────────────────────────────

from herkulex_buddy import calibration  # noqa: E402
from herkulex_buddy.hovis import load_walks, measured_step, save_walks  # noqa: E402
from herkulex_buddy.nav import deep_merge, initial_covariance, quaternion, write_params  # noqa: E402
from herkulex_buddy.sim_bus import SimBus, SimServo  # noqa: E402


@pytest.mark.parametrize('sign', [1, -1])
@pytest.mark.parametrize('model', ['DRS-0101', 'DRS-0602'])
def test_calibrate_moves_the_zero_whichever_way_the_servo_counts(monkeypatch, sign, model):
    monkeypatch.setattr(SimServo, 'CAL_SIGN', sign)
    bus = SimBus({1: model})
    buddy = Buddy(bus=bus, ids=[1], model=model)
    servo = bus.servos[0]
    center = servo.spec.center
    bus.hand_turn(1, center + 9)          # 혼이 9칸 어긋나게 조립됐어요
    assert calibration.read_position(buddy, 1) == center + 9
    before, after, value = calibration.calibrate(buddy, 1, center, settle=0)
    assert (before, after) == (center + 9, center)
    assert calibration.read_difference(buddy, 1) == value
    reg = calibration.register_for(model)
    assert calibration.decode(bytes(servo.eep[reg.eep:reg.eep + reg.size]), reg.size) == value  # EEP 에도
    # 보정한 뒤에 가운데로 보내면 진짜로는 어긋난 만큼 옮겨진 자리로 가요
    buddy.move(1, 0, seconds=0.01)
    time.sleep(0.02)
    assert calibration.read_position(buddy, 1) == center
    calibration.clear(buddy, 1)
    assert calibration.read_difference(buddy, 1) == 0
    assert calibration.read_position(buddy, 1) == center + 9


def test_calibrate_refuses_a_joint_that_is_far_off():
    bus = SimBus({1: 'DRS-0101'})
    buddy = Buddy(bus=bus, ids=[1], model='DRS-0101')
    bus.hand_turn(1, 512 + 300)
    with pytest.raises(calibration.CalibrationError, match='혼'):
        calibration.calibrate(buddy, 1, 512, settle=0)
    assert calibration.read_difference(buddy, 1) == 0


def test_calibrate_a_servo_that_does_not_answer():
    buddy = Buddy(bus=SimBus({1: 'DRS-0101'}), ids=[1], model='DRS-0101')
    buddy.models[9] = 'DRS-0101'
    with pytest.raises(calibration.CalibrationError, match='대답'):
        calibration.calibrate(buddy, 9, 512, settle=0)


def test_signed_register_values():
    assert calibration.decode(bytes([0xF7]), 1) == -9
    assert calibration.encode(-9, 1) == [0xF7]
    assert calibration.decode(bytes(calibration.encode(-300, 2)), 2) == -300


# ─── 걸음 보정 ────────────────────────────────────────────────

def test_measured_step_is_in_the_robots_starting_frame():
    # 북쪽(+y)을 보고 출발해서 5걸음에 북쪽으로 30cm, 서쪽으로 5cm, 왼쪽으로 10도
    dx, dy, turn = measured_step((1.0, 1.0, math.pi / 2), (0.95, 1.3, math.pi / 2 + math.radians(10)), 5)
    assert dx == pytest.approx(0.06) and dy == pytest.approx(0.01) and math.degrees(turn) == pytest.approx(2)
    with pytest.raises(ValueError):
        measured_step((0, 0, 0), (1, 0, 0), 0)


def test_walk_settings_round_trip(tmp_path):
    file = tmp_path / 'deep' / 'lite_walks.json'
    walks = get_profile('lite').walks
    walks['forward'] = Step(11, dx=0.055, seconds=1.4)
    save_walks(str(file), walks)
    back = load_walks(str(file))
    assert back['forward'].motion == 11 and back['forward'].dx == pytest.approx(0.055)
    assert back['turn_left'].dyaw == pytest.approx(walks['turn_left'].dyaw, abs=1e-4)
    assert load_walks(str(tmp_path / 'none.json')) == {}


def test_gait_start_and_finish_for_calibration():
    clock = FakeClock()
    gait = Gait({'forward': Step(1, dx=0.1, seconds=1.0)}, clock)
    assert gait.start('forward').motion == 1 and gait.start('nope') is None
    gait.start('forward')
    clock.now += 0.3
    gait.finish()
    # 앞의 걸음은 다 한 것으로, 뒤의 걸음은 끝낸 것으로 쳐요
    assert gait.current_pose()[0] == pytest.approx(0.2) and gait.count == 2


# ─── 길찾기 ───────────────────────────────────────────────────

def test_deep_merge_overrides_and_swaps_controller_plugins():
    base = {'controller_server': {'ros__parameters': {
        'controller_frequency': 20.0,
        'FollowPath': {'plugin': 'nav2_mppi_controller::MPPIController', 'critics': ['A']},
        'goal_checker': {'xy_goal_tolerance': 0.25, 'plugin': 'x'}}}}
    over = {'controller_server': {'ros__parameters': {
        'controller_frequency': 10.0,
        'FollowPath': {'plugin': 'rpp', 'desired_linear_vel': 0.05},
        'goal_checker': {'xy_goal_tolerance': 0.15}}}}
    merged = deep_merge(base, over)['controller_server']['ros__parameters']
    assert merged['controller_frequency'] == 10.0
    assert merged['FollowPath'] == {'plugin': 'rpp', 'desired_linear_vel': 0.05}
    assert merged['goal_checker'] == {'xy_goal_tolerance': 0.15, 'plugin': 'x'}
    assert base['controller_server']['ros__parameters']['controller_frequency'] == 20.0


def test_write_params_merges_the_hovis_file(tmp_path):
    yaml = pytest.importorskip('yaml')
    default = tmp_path / 'nav2_params.yaml'
    default.write_text('amcl:\n  ros__parameters:\n    max_particles: 2000\n    alpha1: 0.2\n')
    hovis = Path(__file__).resolve().parents[1] / 'config' / 'hovis_nav2.yaml'
    out = write_params(str(default), str(hovis), str(tmp_path))
    data = yaml.safe_load(Path(out).read_text(encoding='utf-8'))
    amcl = data['amcl']['ros__parameters']
    assert amcl['max_particles'] == 2000 and amcl['alpha1'] == 0.4
    assert 'RegulatedPurePursuit' in data['controller_server']['ros__parameters']['FollowPath']['plugin']
    assert write_params(None, str(hovis), str(tmp_path))  # nav2_bringup 이 없어도 파일은 만들어요


def test_pose_helpers():
    assert quaternion(math.pi)[2:] == pytest.approx([1, 0], abs=1e-9)
    cov = initial_covariance(0.5, 0.2)
    assert cov[0] == cov[7] == pytest.approx(0.25) and cov[35] == pytest.approx(0.04) and len(cov) == 36
