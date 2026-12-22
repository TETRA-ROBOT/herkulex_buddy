"""hovis_node: HOVIS Lite·Fighter 를 ROS 2 로 걷게 하고, 지도를 그리고, 목표점까지 가고, 상태를 알려줘요.

    ros2 launch herkulex_buddy hovis.launch.py                          # 가상 로봇 + 가상 방
    ros2 launch herkulex_buddy hovis.launch.py port:=/dev/ttyUSB0 robot:=fighter

HOVIS Studio 의 "관제" 탭이 rosbridge(웹소켓, 9090번)로 이 노드와 이야기해요.

    /cmd_vel (Twist)         → 걷기 모션을 골라 실행해요 (nav2 도 여기로 보내요)
    /odom, TF odom→base      ← 걸은 만큼 센 자리
    /scan                    ← 가상 로봇일 때 가상 라이다 (진짜는 라이다 드라이버가 내요)
    /hovis/status            ← 배터리, 모드, 지도 위 자리, 목표점, 걷기 설정, 서보 상태
    /hovis/motion            모션 실행/정지 · /hovis/torque 힘주기/빼기 · /hovis/stop 멈춤
    /hovis/mapping           지도 그리기 시작/끝 (slam_toolbox, 그리는 동안 nav2 도 켜요)
    /hovis/save_map          지도 저장 · /hovis/navigation 저장한 지도로 길찾기(nav2 + AMCL)
    /hovis/goto              목표점까지 가기 · /hovis/cancel_goal 취소 · /hovis/set_pose 처음 자리 알려주기
    /hovis/walk_steps        걸음 보정 (N걸음 걷고 시간 재기) · /hovis/set_walk 걷기 설정 저장
    /hovis/calibrate_servos  서보 영점 보정
"""

import math
import os
import shlex
import signal
import statistics
import subprocess
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional

import rclpy
from action_msgs.msg import GoalStatus
from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, TransformStamped, Twist
from nav2_msgs.action import NavigateToPose
from nav_msgs.msg import OccupancyGrid, Odometry
from rclpy.action import ActionClient
from rclpy.callback_groups import MutuallyExclusiveCallbackGroup, ReentrantCallbackGroup
from rclpy.duration import Duration
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
from rclpy.time import Time
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String
from std_srvs.srv import SetBool, Trigger
from tf2_ros import Buffer, TransformBroadcaster, TransformListener

from herkulex_buddy_interfaces.msg import BuddyState, HovisStatus, WalkSetting
from herkulex_buddy_interfaces.srv import (CalibrateServos, HovisMotion, MapPose, OpenMap, SaveMap,
                                           SetWalk, WalkSteps)

from . import calibration, drc, maps, nav
from .buddy import Buddy
from .bus import BusError
from .hovis import (WALKS, Gait, Step, battery_percent, get_profile, load_walks, parse_ids,
                    parse_step, save_walks)
from .sim_drc import SimDrc
from .sim_world import SimWorld

WALK_NAMES = {'forward': '앞으로', 'backward': '뒤로', 'turn_left': '왼쪽 돌기', 'turn_right': '오른쪽 돌기',
              'side_left': '왼쪽 옆걸음', 'side_right': '오른쪽 옆걸음'}


def yaw_to_quaternion(yaw: float):
    return (0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2))


def share_file(*parts: str) -> Optional[Path]:
    try:
        return Path(get_package_share_directory(parts[0])).joinpath(*parts[1:])
    except PackageNotFoundError:
        return None


class HovisNode(Node):
    def __init__(self) -> None:
        super().__init__('hovis_node')
        param = lambda name, default: self.declare_parameter(name, default).value  # noqa: E731
        self.profile = get_profile(param('robot', 'lite'))
        self.port = str(param('port', 'sim'))
        baud = int(param('baud', 115200))
        ids_text = str(param('ids', '')).strip()
        model = str(param('model', '')).strip() or self.profile.model
        self.display_name = str(param('name', '')).strip() or self.profile.name
        for walk in WALKS:
            text = str(param(f'walk_{walk}', '')).strip()
            if text:
                self.profile.walks[walk] = parse_step(text, self.profile.walks.get(walk))
        self.calibration_file = str(param('calibration_file', '')).strip() or \
            f'~/.hovis/{self.profile.key}_walks.json'
        try:  # HOVIS Studio 에서 보정한 값이 설정 파일보다 먼저예요
            self.profile.walks.update(load_walks(self.calibration_file))
        except (OSError, ValueError) as exc:
            self.get_logger().warn(f'걸음 보정 파일을 읽지 못했어요 ({self.calibration_file}): {exc}')
        self.profile.battery_empty = float(param('battery_empty', self.profile.battery_empty))
        self.profile.battery_full = float(param('battery_full', self.profile.battery_full))
        self.cmd_timeout = float(param('cmd_timeout', 0.6))
        rate = float(param('rate', 20.0))
        servo_rate = float(param('servo_rate', 1.0))
        self.map_dir = str(param('map_dir', '~/hovis_maps'))
        self.odom_frame = str(param('odom_frame', 'odom'))
        self.base_frame = str(param('base_frame', 'base_footprint'))
        self.map_frame = str(param('map_frame', 'map'))
        self.laser_frame = str(param('laser_frame', 'laser'))
        self.publish_tf = bool(param('publish_tf', True))
        self.simulated = self.port == 'sim'
        sim_lidar = bool(param('sim_lidar', self.simulated))
        self.slam_command = str(param('slam_command', ''))
        self.nav_params = str(param('nav_params', '')) or str(share_file('herkulex_buddy', 'config', 'hovis_nav2.yaml'))
        self.nav_while_mapping = bool(param('nav_while_mapping', True))
        self.wait_motion_end = bool(param('wait_motion_end', True))

        ids = parse_ids(ids_text) if ids_text else self.profile.ids
        bus = None
        if self.simulated:
            bus = SimDrc({i: model for i in ids})
        self.buddy = Buddy(self.port, baud, ids=ids, model=model, bus=bus)
        self.bus = self.buddy.bus
        self.gait = Gait(self.profile.walks)
        self.sync_sim_motions()
        self.world = SimWorld() if sim_lidar else None

        self.lock = threading.Lock()        # 걷기(gait)와 버스 쓰기
        self.work_lock = threading.Lock()   # 서보 보정 중에는 상태 읽기를 쉬어요
        self.cmd = (0.0, 0.0, 0.0)
        self.cmd_time = 0.0
        self.connected = False
        self.playing: Optional[int] = None
        self.torque = False
        self.servos: List[BuddyState] = []
        self.voltage = 0.0
        self.message = ''
        self.procs: Dict[str, Optional[subprocess.Popen]] = {'slam': None, 'nav': None}
        self.nav_map = ''
        self.nav_file: Optional[str] = None
        self.last_map: Optional[OccupancyGrid] = None
        self.goal = None
        self.goal_state = ''
        self.goal_distance = -1.0
        self.goal_handle = None
        self.calibrating = False
        self.calib_stop = threading.Event()
        self.measured_seconds = 0.0

        fast = ReentrantCallbackGroup()
        slow = MutuallyExclusiveCallbackGroup()  # 서보 읽기는 오래 걸려서 따로 해요
        self.odom_pub = self.create_publisher(Odometry, 'odom', 10)
        self.status_pub = self.create_publisher(HovisStatus, 'hovis/status', 10)
        self.reply_pub = self.create_publisher(String, 'hovis/reply', 10)
        self.pose_pub = self.create_publisher(PoseWithCovarianceStamped, 'initialpose', 10)
        self.scan_pub = self.create_publisher(LaserScan, 'scan', 10) if self.world else None
        self.tf_pub = TransformBroadcaster(self) if self.publish_tf else None
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.nav_client = ActionClient(self, NavigateToPose, 'navigate_to_pose', callback_group=fast)
        latched = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL,
                             reliability=ReliabilityPolicy.RELIABLE)
        self.create_subscription(OccupancyGrid, 'map', self.on_map, latched, callback_group=fast)
        self.create_subscription(Twist, 'cmd_vel', self.on_cmd_vel, 10, callback_group=fast)
        services = [
            (HovisMotion, 'hovis/motion', self.srv_motion),
            (SetBool, 'hovis/torque', self.srv_torque),
            (Trigger, 'hovis/stop', self.srv_stop),
            (SetBool, 'hovis/mapping', self.srv_mapping),
            (SaveMap, 'hovis/save_map', self.srv_save_map),
            (Trigger, 'hovis/reset_pose', self.srv_reset_pose),
            (OpenMap, 'hovis/navigation', self.srv_navigation),
            (MapPose, 'hovis/goto', self.srv_goto),
            (Trigger, 'hovis/cancel_goal', self.srv_cancel_goal),
            (MapPose, 'hovis/set_pose', self.srv_set_pose),
            (WalkSteps, 'hovis/walk_steps', self.srv_walk_steps),
            (SetWalk, 'hovis/set_walk', self.srv_set_walk),
            (CalibrateServos, 'hovis/calibrate_servos', self.srv_calibrate_servos),
        ]
        for kind, name, callback in services:
            self.create_service(kind, name, callback, callback_group=fast)
        self.create_timer(1.0 / rate, self.control, callback_group=fast)
        self.create_timer(0.2, self.publish_status, callback_group=fast)
        if self.world:
            self.create_timer(0.2, self.publish_scan, callback_group=fast)
        if servo_rate > 0:
            self.create_timer(1.0 / servo_rate, self.read_robot, callback_group=slow)

        self.read_robot()
        where = '가상 로봇 + 가상 방 🎮' if self.simulated else self.port
        walks = ', '.join(f'{k}={v.motion}' for k, v in self.profile.walks.items() if v.motion >= 0)
        self.say(f'{self.display_name} 준비 완료! [{where}] 걷기 모션: {walks}')
        if not self.connected:
            self.say('😥 제어기(DRC-005T)가 대답하지 않아요. 전원, 케이블, 통신 속도를 확인해 주세요.')

    # ─── 도우미 ───────────────────────────────────────────────
    def say(self, text: str) -> str:
        self.message = text
        self.reply_pub.publish(String(data=text))
        self.get_logger().info(text)
        return text

    def stamp(self):
        return self.get_clock().now().to_msg()

    def sync_sim_motions(self) -> None:
        self.gait.walks = {k: v for k, v in self.profile.walks.items() if v.motion >= 0}
        if self.simulated:
            self.bus.motion_seconds = {s.motion: s.seconds for s in self.profile.walks.values()}

    def drc_playing(self) -> Optional[int]:
        reply = self.bus.request(drc.ram_read(drc.RAM_PLAYING_MOTION, 1), drc.DRC_ID, drc.CMD_RAM_READ, 0.05)
        now = drc.playing_motion_from(reply)
        return None if now is None or now >= 128 else now

    # ─── 걷기 ─────────────────────────────────────────────────
    def on_cmd_vel(self, msg: Twist) -> None:
        with self.lock:
            self.cmd = (msg.linear.x, msg.linear.y, msg.angular.z)
            self.cmd_time = time.monotonic()

    def control(self) -> None:
        with self.lock:
            if self.world:
                self.world.follow(self.gait.step, self.gait.fraction())
            if not self.calibrating:
                self._walk()
            pose = self.gait.current_pose()
            speed = self.gait.velocity()
        self.publish_odom(pose, speed)

    def _walk(self) -> None:
        fresh = time.monotonic() - self.cmd_time < self.cmd_timeout
        vx, vy, wz = self.cmd if fresh else (0.0, 0.0, 0.0)
        step = self.gait.step
        if step and not self.gait.busy() and self.wait_motion_end and not self.simulated \
                and self.drc_playing() == step.motion:
            return  # 진짜 로봇이 아직 걷는 중이면 기다려요 (넘어지지 않게)
        new = self.gait.tick(vx, vy, wz)
        if new:
            self.bus.send(drc.play_motion(new.motion))

    def publish_odom(self, pose, speed) -> None:
        now = self.stamp()
        q = yaw_to_quaternion(pose[2])
        odom = Odometry()
        odom.header.stamp = now
        odom.header.frame_id = self.odom_frame
        odom.child_frame_id = self.base_frame
        odom.pose.pose.position.x, odom.pose.pose.position.y = pose[0], pose[1]
        (odom.pose.pose.orientation.x, odom.pose.pose.orientation.y,
         odom.pose.pose.orientation.z, odom.pose.pose.orientation.w) = q
        odom.twist.twist.linear.x, odom.twist.twist.linear.y = speed[0], speed[1]
        odom.twist.twist.angular.z = speed[2]
        self.odom_pub.publish(odom)
        if self.tf_pub:
            t = TransformStamped()
            t.header.stamp = now
            t.header.frame_id = self.odom_frame
            t.child_frame_id = self.base_frame
            t.transform.translation.x, t.transform.translation.y = pose[0], pose[1]
            (t.transform.rotation.x, t.transform.rotation.y,
             t.transform.rotation.z, t.transform.rotation.w) = q
            self.tf_pub.sendTransform(t)

    def publish_scan(self) -> None:
        ranges = self.world.scan()
        scan = LaserScan()
        scan.header.stamp = self.stamp()
        scan.header.frame_id = self.laser_frame
        scan.angle_min = -math.pi
        scan.angle_increment = 2 * math.pi / len(ranges)
        scan.angle_max = scan.angle_min + scan.angle_increment * (len(ranges) - 1)
        scan.scan_time = 0.2
        scan.range_min, scan.range_max = 0.12, 8.0
        scan.ranges = [float(r) for r in ranges]
        self.scan_pub.publish(scan)

    # ─── 상태 ─────────────────────────────────────────────────
    def read_robot(self) -> None:
        """제어기와 서보에게 상태를 물어봐요 (1초에 한 번)."""
        if not self.work_lock.acquire(blocking=False):
            return
        try:
            reply = self.bus.request(drc.ram_read(drc.RAM_PLAYING_MOTION, 1), drc.DRC_ID, drc.CMD_RAM_READ, 0.1)
            self.connected = reply is not None
            now = drc.playing_motion_from(reply)
            self.playing = None if now is None or now >= 128 else now
            states = self.buddy.states()
        finally:
            self.work_lock.release()
        online = [s for s in states if s.online]
        self.servos = states
        volts = [s.voltage for s in online if s.voltage > 0]
        self.voltage = statistics.median(volts) if volts else 0.0
        if online:
            self.torque = sum(s.strong for s in online) * 2 > len(online)

    def map_pose(self):
        try:
            t = self.tf_buffer.lookup_transform(self.map_frame, self.base_frame, Time(),
                                                timeout=Duration(seconds=0.0))
        except Exception:  # noqa: BLE001 — 지도가 아직 없으면 걸은 만큼 센 자리를 써요
            return None
        r = t.transform.rotation
        yaw = math.atan2(2 * (r.w * r.z + r.x * r.y), 1 - 2 * (r.y * r.y + r.z * r.z))
        return (t.transform.translation.x, t.transform.translation.y, yaw)

    def walk_settings(self) -> List[WalkSetting]:
        return [WalkSetting(walk=k, motion=s.motion, dx=float(s.dx), dy=float(s.dy),
                            turn=float(math.degrees(s.dyaw)), seconds=float(s.seconds))
                for k, s in self.profile.walks.items()]

    def publish_status(self) -> None:
        with self.lock:
            walk = self.gait.action if self.gait.busy() or self.calibrating else ''
            odom = self.gait.current_pose()
            steps = self.gait.count
        pose = self.map_pose()
        msg = HovisStatus(stamp=self.stamp())
        msg.robot = self.profile.key
        msg.name = self.display_name
        msg.connected = self.connected
        msg.simulated = self.simulated
        msg.walk = walk or ''
        msg.playing_motion = -1 if self.playing is None else self.playing
        msg.mode = 'walking' if walk else ('motion' if self.playing is not None else 'idle')
        msg.mapping = self.running('slam')
        msg.torque = self.torque
        msg.battery_voltage = float(self.voltage)
        msg.battery_percent = battery_percent(self.voltage, self.profile.battery_empty,
                                              self.profile.battery_full)
        msg.pose_frame = self.map_frame if pose else self.odom_frame
        msg.x, msg.y, msg.yaw = pose or odom
        msg.steps = steps
        msg.maps = maps.list_maps(self.map_dir)
        msg.navigating = self.running('nav')
        msg.nav_map = self.nav_map if msg.navigating else ''
        msg.goal_state = self.goal_state
        if self.goal:
            msg.goal_x, msg.goal_y, msg.goal_yaw = self.goal
        msg.goal_distance = float(self.goal_distance)
        msg.calibrating = self.calibrating
        msg.measured_seconds = float(self.measured_seconds)
        msg.walks = self.walk_settings()
        msg.message = self.message
        msg.servos = [BuddyState(
            id=s.id, name=f'{s.id}', model=s.model, online=s.online, angle=float(s.angle),
            position=s.position, voltage=float(s.voltage), heat_percent=s.heat_percent,
            effort=s.effort, strong=s.strong, moving=s.moving, mood=s.mood,
            problems=s.problems, problem_texts=s.problem_texts) for s in self.servos]
        self.status_pub.publish(msg)

    # ─── 서비스: 움직이기 ─────────────────────────────────────
    def srv_motion(self, req, res):
        self.calib_stop.set()
        with self.lock:
            self.gait.cancel()
            self.cmd = (0.0, 0.0, 0.0)
            if req.number < 0:
                self.bus.send(drc.stop_motion())
                res.ok, res.message = True, self.say('⏹ 모션을 멈췄어요.')
                return res
            try:
                self.bus.send(drc.play_motion(req.number, req.ready_only))
            except ValueError as exc:
                res.ok, res.message = False, self.say(f'😥 {exc}')
                return res
        self.playing = req.number
        what = '준비 자세' if req.ready_only else '모션'
        res.ok, res.message = True, self.say(f'🎬 {req.number}번 {what} 실행!')
        return res

    def srv_torque(self, req, res):
        self.bus.send(drc.torque_all(req.data))
        self.torque = req.data
        res.success = True
        res.message = self.say('💪 힘을 줬어요!' if req.data else '😴 힘을 뺐어요. 로봇을 손으로 받쳐 주세요!')
        return res

    def srv_stop(self, _req, res):
        self.cancel_goal()
        self.calib_stop.set()
        with self.lock:
            self.gait.cancel()
            self.cmd = (0.0, 0.0, 0.0)
            self.bus.send(drc.stop_motion())
        res.success, res.message = True, self.say('🧊 멈췄어요!')
        return res

    def srv_reset_pose(self, _req, res):
        with self.lock:
            self.gait.reset()
            if self.world:
                self.world.truth = self.world.start
        res.success, res.message = True, self.say('📍 지금 자리를 출발점(0, 0)으로 정했어요.')
        return res

    # ─── 따로 켜는 프로그램 (slam_toolbox, nav2) ──────────────
    def running(self, name: str) -> bool:
        proc = self.procs.get(name)
        return proc is not None and proc.poll() is None

    def start_proc(self, name: str, args: List[str]) -> None:
        self.stop_proc(name)
        self.get_logger().info(f'{name}: {" ".join(args)}')
        self.procs[name] = subprocess.Popen(args, start_new_session=True)

    def stop_proc(self, name: str) -> None:
        proc, self.procs[name] = self.procs.get(name), None
        if not proc or proc.poll() is not None:
            return
        for sig, wait in ((signal.SIGINT, 5.0), (signal.SIGTERM, 3.0), (signal.SIGKILL, 1.0)):
            try:
                os.killpg(proc.pid, sig)
                proc.wait(wait)
                return
            except subprocess.TimeoutExpired:
                continue
            except ProcessLookupError:
                return

    def slam_args(self) -> List[str]:
        if self.slam_command:
            return shlex.split(self.slam_command)
        config = share_file('herkulex_buddy', 'config', 'hovis_slam.yaml') or \
            Path(__file__).resolve().parents[1] / 'config' / 'hovis_slam.yaml'
        return ['ros2', 'launch', 'slam_toolbox', 'online_async_launch.py',
                f'slam_params_file:={config}', 'use_sim_time:=false']

    def nav_args(self, map_yaml: Optional[str]) -> List[str]:
        default = share_file('nav2_bringup', 'params', 'nav2_params.yaml')
        if self.nav_file and os.path.exists(self.nav_file):
            os.remove(self.nav_file)
        self.nav_file = nav.write_params(str(default) if default else None, self.nav_params)
        common = [f'params_file:={self.nav_file}', 'use_sim_time:=false', 'autostart:=true']
        if map_yaml:  # 저장한 지도: map_server + AMCL + 길찾기
            return ['ros2', 'launch', 'nav2_bringup', 'bringup_launch.py', f'map:={map_yaml}',
                    'slam:=False', 'use_composition:=False'] + common
        return ['ros2', 'launch', 'nav2_bringup', 'navigation_launch.py'] + common  # 지도는 slam_toolbox 가 줘요

    def srv_mapping(self, req, res):
        try:
            if req.data:
                if self.running('slam'):
                    res.success, res.message = True, self.say('🗺️ 벌써 지도를 그리고 있어요.')
                    return res
                self.cancel_goal()
                self.stop_proc('nav')
                self.nav_map = ''
                self.start_proc('slam', self.slam_args())
                self.last_map = None
                extra = ''
                if self.nav_while_mapping:
                    self.start_proc('nav', self.nav_args(None))
                    extra = ' 그리면서 지도를 눌러 목표점으로 보낼 수도 있어요.'
                res.success = True
                res.message = self.say('🗺️ 지도 그리기를 시작했어요. 천천히 걸어서 방을 한 바퀴 돌아 보세요!' + extra)
                return res
            if not self.running('slam'):
                res.success, res.message = True, self.say('지도를 그리고 있지 않아요.')
                return res
            self.cancel_goal()
            self.stop_proc('slam')
            if not self.nav_map:
                self.stop_proc('nav')
            res.success, res.message = True, self.say('🛑 지도 그리기를 끝냈어요. 저장하지 않은 지도는 사라져요.')
        except (OSError, ValueError) as exc:
            res.success, res.message = False, self.say(f'😥 켤 수 없어요: {exc}')
        return res

    def srv_navigation(self, req, res):
        name = req.name.strip()
        try:
            self.cancel_goal()
            if not name:
                self.stop_proc('nav')
                self.nav_map = ''
                res.ok, res.message = True, self.say('🛑 길찾기를 껐어요.')
                return res
            path = Path(self.map_dir).expanduser() / f'{maps.safe_name(name)}.yaml'
            if not path.is_file():
                res.ok, res.message = False, self.say(f'😥 "{name}" 지도가 없어요. 있는 지도: {maps.list_maps(self.map_dir)}')
                return res
            self.stop_proc('slam')
            self.start_proc('nav', self.nav_args(str(path)))
            self.nav_map = path.stem
            res.ok = True
            res.message = self.say(f'🧭 "{path.stem}" 지도로 길찾기를 켰어요. 먼저 지도에서 로봇이 있는 곳을 알려 주세요 (📍).')
        except (OSError, ValueError) as exc:
            res.ok, res.message = False, self.say(f'😥 길찾기를 켤 수 없어요: {exc}')
        return res

    # ─── 지도 ─────────────────────────────────────────────────
    def on_map(self, msg: OccupancyGrid) -> None:
        self.last_map = msg

    def srv_save_map(self, req, res):
        grid = self.last_map
        if grid is None or not grid.info.width:
            res.ok, res.message = False, self.say('😥 아직 그린 지도가 없어요. 지도 그리기를 먼저 시작해 주세요.')
            res.maps = maps.list_maps(self.map_dir)
            return res
        info = grid.info
        o = info.origin
        yaw = math.atan2(2 * (o.orientation.w * o.orientation.z), 1 - 2 * o.orientation.z ** 2)
        try:
            path = maps.save_map(self.map_dir, req.name or time.strftime('map_%Y%m%d_%H%M%S'),
                                 info.width, info.height, info.resolution,
                                 (o.position.x, o.position.y, yaw), grid.data)
        except (OSError, ValueError) as exc:
            res.ok, res.message = False, self.say(f'😥 지도를 저장하지 못했어요: {exc}')
        else:
            res.ok, res.path = True, str(path)
            res.message = self.say(f'💾 지도를 저장했어요: {path}')
        res.maps = maps.list_maps(self.map_dir)
        return res

    # ─── 목표점 (nav2) ────────────────────────────────────────
    def srv_goto(self, req, res):
        if not self.running('nav'):
            res.ok, res.message = False, self.say('😥 길찾기가 꺼져 있어요. 지도 그리기를 시작하거나 저장한 지도로 길찾기를 켜 주세요.')
            return res
        if self.calibrating:
            res.ok, res.message = False, self.say('😥 걸음 보정 중이에요. 끝나면 다시 해 주세요.')
            return res
        if not self.nav_client.wait_for_server(timeout_sec=3.0):
            res.ok, res.message = False, self.say('😥 nav2 가 아직 준비되지 않았어요. 몇 초 뒤에 다시 눌러 주세요.')
            return res
        goal = NavigateToPose.Goal()
        pose = PoseStamped()
        pose.header.frame_id = self.map_frame
        pose.header.stamp = self.stamp()
        pose.pose.position.x, pose.pose.position.y = req.x, req.y
        q = nav.quaternion(req.yaw)
        (pose.pose.orientation.x, pose.pose.orientation.y,
         pose.pose.orientation.z, pose.pose.orientation.w) = q
        goal.pose = pose
        self.cancel_goal(quiet=True)
        self.goal = (req.x, req.y, req.yaw)
        self.goal_state = 'moving'
        self.goal_distance = -1.0
        future = self.nav_client.send_goal_async(goal, feedback_callback=self.on_goal_feedback)
        future.add_done_callback(lambda f, g=self.goal: self.on_goal_accepted(f, g))
        res.ok = True
        res.message = self.say(f'🚶 ({req.x:.2f}, {req.y:.2f}) 로 걸어가요.')
        return res

    def on_goal_feedback(self, feedback) -> None:
        self.goal_distance = float(feedback.feedback.distance_remaining)

    def on_goal_accepted(self, future, goal) -> None:
        handle = future.result()
        if self.goal != goal:
            if handle.accepted:
                handle.cancel_goal_async()
            return
        if not handle.accepted:
            self.goal_state = 'rejected'
            self.say(nav.GOAL_TEXT['rejected'])
            return
        self.goal_handle = handle
        handle.get_result_async().add_done_callback(lambda f: self.on_goal_result(f, handle))

    def on_goal_result(self, future, handle) -> None:
        if handle is not self.goal_handle:
            return
        self.goal_handle = None
        status = future.result().status
        self.goal_state = {GoalStatus.STATUS_SUCCEEDED: 'reached',
                           GoalStatus.STATUS_CANCELED: 'canceled'}.get(status, 'failed')
        if self.goal_state == 'reached':
            self.goal_distance = 0.0
        self.say(nav.GOAL_TEXT[self.goal_state])

    def cancel_goal(self, quiet: bool = False) -> bool:
        handle, self.goal_handle = self.goal_handle, None
        if handle:
            handle.cancel_goal_async()
        was = self.goal_state == 'moving'
        if was:
            self.goal_state = 'canceled'
            if not quiet:
                self.say(nav.GOAL_TEXT['canceled'])
        return was

    def srv_cancel_goal(self, _req, res):
        moving = self.cancel_goal()
        with self.lock:
            self.cmd = (0.0, 0.0, 0.0)
        res.success = True
        res.message = self.message if moving else self.say('가고 있는 목표점이 없어요.')
        return res

    def srv_set_pose(self, req, res):
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = self.map_frame
        msg.header.stamp = self.stamp()
        msg.pose.pose.position.x, msg.pose.pose.position.y = req.x, req.y
        q = nav.quaternion(req.yaw)
        (msg.pose.pose.orientation.x, msg.pose.pose.orientation.y,
         msg.pose.pose.orientation.z, msg.pose.pose.orientation.w) = q
        msg.pose.covariance = nav.initial_covariance()
        self.pose_pub.publish(msg)
        res.ok = True
        res.message = self.say(f'📍 로봇이 ({req.x:.2f}, {req.y:.2f}) 에 있다고 알려줬어요. 조금 걸으면 자리를 더 잘 찾아요.')
        return res

    # ─── 걸음 보정 ────────────────────────────────────────────
    def srv_walk_steps(self, req, res):
        step = self.profile.walks.get(req.walk)
        count = int(req.count)
        if not step or step.motion < 0:
            res.ok, res.message = False, self.say(f'😥 "{req.walk}" 걷기 모션이 정해져 있지 않아요.')
            return res
        if not 1 <= count <= 50:
            res.ok, res.message = False, self.say('😥 걸음 수는 1 ~ 50 이에요.')
            return res
        if self.calibrating:
            res.ok, res.message = False, self.say('😥 벌써 걸음 보정 중이에요.')
            return res
        self.cancel_goal(quiet=True)
        self.calibrating = True
        self.calib_stop = threading.Event()
        threading.Thread(target=self.run_walk_steps, args=(req.walk, count, self.calib_stop),
                         daemon=True).start()
        res.ok = True
        res.message = self.say(f'📏 {WALK_NAMES.get(req.walk, req.walk)} {count}걸음을 걸어요. 다 걸으면 움직인 거리를 재 주세요.')
        return res

    def run_walk_steps(self, walk: str, count: int, stop: threading.Event) -> None:
        durations: List[float] = []
        try:
            for _ in range(count):
                if stop.is_set():
                    break
                with self.lock:
                    step = self.gait.start(walk)
                    if not step:
                        break
                    self.bus.send(drc.play_motion(step.motion))
                durations.append(self.wait_for_motion(step, stop))
                with self.lock:
                    if self.world:
                        self.world.follow(self.gait.step, 1.0)
                    self.gait.finish()
        finally:
            self.calibrating = False
        if stop.is_set():
            self.say('✋ 걸음 보정을 멈췄어요.')
            return
        if durations:
            self.measured_seconds = statistics.median(durations)
            self.say(f'📏 {len(durations)}걸음 다 걸었어요. 모션 한 번에 {self.measured_seconds:.2f}초 걸렸어요. '
                     '이제 움직인 거리와 각도를 적어 주세요.')

    def wait_for_motion(self, step: Step, stop: threading.Event) -> float:
        """제어기가 모션을 끝낼 때까지 기다리고 걸린 시간을 돌려줘요."""
        t0 = time.monotonic()
        limit = max(step.seconds * 3, 5.0)
        while not stop.is_set():
            time.sleep(0.05)
            elapsed = time.monotonic() - t0
            if elapsed > limit:
                break
            if elapsed > 0.2:
                with self.lock:
                    playing = self.drc_playing()
                if playing != step.motion:
                    break
        return time.monotonic() - t0

    def srv_set_walk(self, req, res):
        s = req.setting
        if s.walk not in WALKS:
            res.ok, res.message = False, self.say(f'😥 모르는 걷기예요: {s.walk}')
            return res
        if s.seconds <= 0 or not -1 <= s.motion <= 127:
            res.ok, res.message = False, self.say('😥 모션 번호(-1 ~ 127)와 시간(0 보다 크게)을 확인해 주세요.')
            return res
        with self.lock:
            self.profile.walks[s.walk] = Step(int(s.motion), float(s.dx), float(s.dy),
                                              math.radians(float(s.turn)), float(s.seconds))
            self.sync_sim_motions()
        try:
            path = save_walks(self.calibration_file, self.profile.walks)
        except OSError as exc:
            res.ok, res.message = False, self.say(f'😥 걷기 설정을 저장하지 못했어요: {exc}')
            return res
        res.ok = True
        res.message = self.say(f'💾 {WALK_NAMES[s.walk]} 설정을 저장했어요: 모션 {s.motion}번, '
                               f'{s.dx * 100:.1f}cm / {s.dy * 100:.1f}cm / {s.turn:.1f}°, {s.seconds:.2f}초 ({path})')
        return res

    # ─── 서보 영점 보정 ───────────────────────────────────────
    def srv_calibrate_servos(self, req, res):
        ids = list(req.ids) or list(self.buddy.ids)
        targets = list(req.targets)
        if req.apply and len(targets) != len(ids):
            res.ok, res.message = False, self.say('😥 서보마다 목표 위치가 있어야 해요.')
            return res
        if req.apply or req.clear:
            if self.calibrating or self.gait.busy():
                res.ok, res.message = False, self.say('😥 걷는 중에는 보정할 수 없어요.')
                return res
            self.cancel_goal(quiet=True)
        done = 0
        with self.work_lock:
            for k, sid in enumerate(ids):
                if sid not in self.buddy.models:
                    self.buddy.add(sid)
                error, ok = '', False
                try:
                    if req.clear:
                        calibration.clear(self.buddy, sid)
                        ok = True
                    elif req.apply:
                        calibration.calibrate(self.buddy, sid, int(targets[k]))
                        ok = True
                except calibration.CalibrationError as exc:
                    error = str(exc)
                position = calibration.read_position(self.buddy, sid)
                diff = calibration.read_difference(self.buddy, sid)
                res.ids.append(sid)
                res.models.append(self.buddy.models.get(sid, ''))
                res.positions.append(-1 if position is None else position)
                res.differences.append(0 if diff is None else diff)
                res.done.append(ok)
                res.errors.append(error)
                done += ok
        res.ok = not any(res.errors)
        if req.clear:
            res.message = self.say(f'↺ 서보 {done}개의 영점 보정을 지웠어요.')
        elif req.apply:
            failed = len(ids) - done
            res.message = self.say(f'🎯 서보 {done}개의 영점을 맞췄어요.' + (f' {failed}개는 못 했어요.' if failed else ''))
        else:
            answered = sum(p >= 0 for p in res.positions)
            res.message = f'서보 {answered}/{len(ids)}개를 읽었어요.'
        return res

    def close(self) -> None:
        self.calib_stop.set()
        self.cancel_goal(quiet=True)
        for name in list(self.procs):
            self.stop_proc(name)
        if self.nav_file and os.path.exists(self.nav_file):
            os.remove(self.nav_file)
        try:
            self.bus.send(drc.stop_motion())
        except Exception:  # noqa: BLE001 — 끄는 중이라 포트가 이미 닫혔을 수 있어요
            pass
        self.buddy.close()


def main(args: List[str] = None) -> None:
    rclpy.init(args=args)
    try:
        node = HovisNode()
    except (BusError, ValueError) as exc:
        print(f'\n😥 {exc}\n')
        rclpy.try_shutdown()
        return
    executor = MultiThreadedExecutor()
    executor.add_node(node)
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
