"""buddy_node: 서보 친구들을 ROS2 로 움직이는 노드.

    ros2 run herkulex_buddy buddy_node                       # 가상 서보
    ros2 run herkulex_buddy buddy_node --ros-args -p port:=/dev/ttyUSB0

말로 명령하기:
    ros2 topic pub --once /buddy/say std_msgs/msg/String "{data: 'wave'}"
대답 듣기:
    ros2 topic echo /buddy/reply
"""

import math
import threading
from pathlib import Path
from typing import Callable, Dict, List

import rclpy
from ament_index_python.packages import PackageNotFoundError, get_package_share_directory
from rclpy.callback_groups import ReentrantCallbackGroup
from rclpy.executors import ExternalShutdownException, MultiThreadedExecutor
from rclpy.node import Node
from sensor_msgs.msg import JointState
from std_msgs.msg import String
from std_srvs.srv import Trigger

from herkulex_buddy_interfaces.msg import BuddyState, BuddyStates, Move
from herkulex_buddy_interfaces.srv import ChangeId, FindBuddies, PlayMotion, SetColor, SetStrong

from . import commands
from .bus import BusError
from .buddy import Buddy
from .friendly import COLOR_EMOJI
from .motions import MotionError, play_motion, resolve_motion
from .sim_bus import SimBus

FUN_NAMES = ['뽀삐', '토토', '콩이', '별이', '몽이', '루루', '보리', '하루']


def parse_pairs(text: str) -> Dict[int, str]:
    """'1:뽀삐, 2:토토' -> {1: '뽀삐', 2: '토토'}"""
    pairs = {}
    for item in filter(None, (part.strip() for part in text.split(','))):
        key, _, value = item.partition(':')
        if key.strip().isdigit() and value.strip():
            pairs[int(key)] = value.strip()
    return pairs


class BuddyNode(Node):
    def __init__(self) -> None:
        super().__init__('buddy_node')
        self.port = self.declare_parameter('port', 'sim').value
        baud = self.declare_parameter('baud', 115200).value
        ids_text = str(self.declare_parameter('ids', 'auto').value)
        model = self.declare_parameter('model', 'auto').value
        self.lang = self.declare_parameter('lang', 'ko').value
        rate = float(self.declare_parameter('rate', 10.0).value)
        self.names = parse_pairs(self.declare_parameter('names', '').value)
        sim_text = self.declare_parameter('sim_servos', '1:0101,2:0101,3:0602').value
        self.motion_dirs = [self.declare_parameter('motion_dir', '~/buddy_motions').value]
        try:
            self.motion_dirs.append(str(Path(get_package_share_directory('herkulex_buddy')) / 'motions'))
        except PackageNotFoundError:
            pass

        bus = SimBus(parse_pairs(sim_text)) if self.port == 'sim' else None
        ids = None if ids_text.strip() in ('', 'auto') else \
            [int(x) for x in ids_text.replace(' ', '').split(',') if x]
        self.buddy = Buddy(self.port, baud, ids=ids, model=model, lang=self.lang, bus=bus)
        self.work_lock = threading.Lock()   # 찾기/ID 변경 중에는 상태 읽기를 쉬어요
        self.motion_stop = threading.Event()
        self.motion_thread = None

        group = ReentrantCallbackGroup()
        self.state_pub = self.create_publisher(BuddyStates, 'buddy/states', 10)
        self.reply_pub = self.create_publisher(String, 'buddy/reply', 10)
        self.joint_pub = self.create_publisher(JointState, 'joint_states', 10)
        self.create_subscription(Move, 'buddy/move', self.on_move, 10, callback_group=group)
        self.create_subscription(String, 'buddy/say', self.on_say, 10, callback_group=group)
        self.create_service(SetColor, 'buddy/set_color', self.srv_color, callback_group=group)
        self.create_service(SetStrong, 'buddy/set_strong', self.srv_strong, callback_group=group)
        self.create_service(PlayMotion, 'buddy/play_motion', self.srv_play, callback_group=group)
        self.create_service(FindBuddies, 'buddy/find_buddies', self.srv_find, callback_group=group)
        self.create_service(ChangeId, 'buddy/change_id', self.srv_change_id, callback_group=group)
        self.create_service(Trigger, 'buddy/fix_me', self.srv_fix, callback_group=group)
        self.create_service(Trigger, 'buddy/stop', self.srv_stop, callback_group=group)
        if rate > 0:
            self.create_timer(1.0 / rate, self.publish_states, callback_group=group)

        where = '가상 서보 🎮' if self.port == 'sim' else self.port
        found = ', '.join(f'{i}번({self.name_of(i)})' for i in self.buddy.ids) or '아무도 없어요 😢'
        self.get_logger().info(f'서보 친구들 준비 완료! [{where}] 찾은 친구: {found}')

    # ─── 도우미 ───────────────────────────────────────────────
    def t(self, ko: str, en: str) -> str:
        return en if self.lang == 'en' else ko

    def name_of(self, servo_id: int) -> str:
        return self.names.get(servo_id) or FUN_NAMES[servo_id % len(FUN_NAMES)]

    def reply(self, text: str) -> str:
        self.reply_pub.publish(String(data=text))
        self.get_logger().info(text)
        return text

    def stop_motion(self) -> None:
        self.motion_stop.set()
        if self.motion_thread and self.motion_thread.is_alive():
            self.motion_thread.join(timeout=1.0)
        self.motion_stop = threading.Event()

    def guarded(self, action: Callable[[], str]) -> tuple:
        """에러가 나도 노드가 죽지 않고, 친절한 말로 알려줘요."""
        try:
            return True, self.reply(action())
        except (ValueError, RuntimeError, MotionError) as exc:
            return False, self.reply(f'😥 {exc}')

    # ─── 상태 발행 ────────────────────────────────────────────
    def publish_states(self) -> None:
        if not self.work_lock.acquire(blocking=False):
            return
        try:
            states = self.buddy.states()
        finally:
            self.work_lock.release()
        now = self.get_clock().now().to_msg()
        msg = BuddyStates(stamp=now)
        joints = JointState()
        joints.header.stamp = now
        for s in states:
            msg.buddies.append(BuddyState(
                id=s.id, name=self.name_of(s.id), model=s.model, online=s.online,
                angle=float(s.angle), position=s.position, voltage=float(s.voltage),
                heat_percent=s.heat_percent, effort=s.effort, strong=s.strong,
                moving=s.moving, mood=s.mood, problems=s.problems,
                problem_texts=s.problem_texts))
            if s.online:
                joints.name.append(f'buddy_{s.id}')
                joints.position.append(math.radians(s.angle))
        self.state_pub.publish(msg)
        if joints.name:
            self.joint_pub.publish(joints)

    # ─── 토픽 ─────────────────────────────────────────────────
    def on_move(self, msg: Move) -> None:
        self.stop_motion()
        self.guarded(lambda: self._move(msg.id, msg.angle, msg.seconds or 1.0))

    def _move(self, servo_id: int, angle: float, seconds: float) -> str:
        if servo_id not in self.buddy.models:
            raise ValueError(self.t(f'{servo_id}번 서보는 없어요. 있는 친구: {self.buddy.ids}',
                                    f'No servo #{servo_id}. Known: {self.buddy.ids}'))
        self.buddy.move(servo_id, angle, seconds)
        return f'🤸 {self.name_of(servo_id)}({servo_id}) → {angle:.0f}°'

    def on_say(self, msg: String) -> None:
        try:
            command = commands.parse(msg.data)
        except commands.CommandError as exc:
            self.reply(f'🤔 {exc}')
            return
        self.guarded(lambda: self.run_command(command))

    def run_command(self, c: commands.Command) -> str:
        b = self.buddy
        target = c.servo_id or None
        if c.action in ('move', 'spin', 'stop', 'center', 'play'):
            self.stop_motion()
        if c.action == 'move':
            return self._move(c.servo_id, c.number, c.seconds)
        if c.action == 'spin':
            b.spin(c.servo_id, int(c.number))
            return f'🛞 {c.servo_id}: {int(c.number)}'
        if c.action == 'color':
            b.color(target, c.text)
            return f'{COLOR_EMOJI[c.text]} {c.text}'
        if c.action == 'relax':
            b.relax(target)
            return self.t('😴 힘을 뺐어요. 손으로 돌려 보세요!', '😴 Relaxed. Turn me by hand!')
        if c.action == 'strong':
            b.strong(target)
            return self.t('💪 힘을 줬어요!', '💪 Holding strong!')
        if c.action == 'fix':
            b.fix(target)
            return self.t('🩹 다 나았어요!', '🩹 All better!')
        if c.action == 'stop':
            b.stop()  # 지금 위치로 위치 명령을 보내면 바퀴 모드도 함께 멈춰요
            return self.t('🧊 얼음!', '🧊 Freeze!')
        if c.action == 'center':
            b.center()
            return self.t('🧍 차렷!', '🧍 Back to center!')
        if c.action == 'find':
            return self._find(0, 253)
        return self._start_motion(c.text, loop=False, speed=1.0)

    def _start_motion(self, name: str, loop: bool, speed: float) -> str:
        motion = resolve_motion(name, self.buddy.ids, self.motion_dirs)
        self.stop_motion()
        stop = self.motion_stop
        self.motion_thread = threading.Thread(
            target=play_motion, args=(self.buddy, motion, speed, loop, stop), daemon=True)
        self.motion_thread.start()
        emoji = motion.get('emoji', '🎬')
        return f'{emoji} {motion.get("name", name)}' + (' 🔁' if loop else '')

    def _find(self, first: int, last: int) -> str:
        with self.work_lock:
            found = self.buddy.find(first, last)
            for sid in found:
                if sid not in self.buddy.models:
                    self.buddy.add(sid)
        if not found:
            return self.t('😢 아무도 대답하지 않아요. 전원과 선, 통신 속도를 확인해 주세요.',
                          '😢 Nobody answered. Check power, cable and baud rate.')
        names = ', '.join(f'{sid}번 {self.name_of(sid)}' for sid in found)
        return self.t(f'👋 안녕! 찾은 친구: {names}', f'👋 Hello! Found: {names}')

    # ─── 서비스 ───────────────────────────────────────────────
    def srv_color(self, req, res):
        res.ok, res.message = self.guarded(lambda: self.run_command(
            commands.Command('color', req.id, text=req.color)))
        return res

    def srv_strong(self, req, res):
        action = 'strong' if req.strong else 'relax'
        res.ok, res.message = self.guarded(lambda: self.run_command(
            commands.Command(action, req.id)))
        return res

    def srv_play(self, req, res):
        res.ok, res.message = self.guarded(
            lambda: self._start_motion(req.name, req.loop, req.speed or 1.0))
        return res

    def srv_find(self, req, res):
        last = req.last_id or 253
        res.message = self.reply(self._find(req.first_id, last))
        res.ids = list(self.buddy.ids)
        res.models = [self.buddy.models[i] for i in res.ids]
        return res

    def srv_change_id(self, req, res):
        def change() -> str:
            with self.work_lock:
                return self.buddy.change_id(req.old_id, req.new_id)
        res.ok, res.message = self.guarded(change)
        return res

    def srv_fix(self, _req, res):
        res.success, res.message = self.guarded(lambda: self.run_command(commands.Command('fix')))
        return res

    def srv_stop(self, _req, res):
        res.success, res.message = self.guarded(lambda: self.run_command(commands.Command('stop')))
        return res


def main(args: List[str] = None) -> None:
    rclpy.init(args=args)
    try:
        node = BuddyNode()
    except BusError as exc:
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
        node.stop_motion()
        node.buddy.close()
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
