"""Buddy: 서보 친구들을 쉽게 움직이는 파이썬 클래스.

ROS 없이도 바로 쓸 수 있어요.

    from herkulex_buddy import Buddy

    buddy = Buddy('sim')          # 가상 서보로 연습 (진짜는 Buddy('/dev/ttyUSB0'))
    buddy.move(1, 45)             # 1번 서보를 45도로!
    buddy.color(1, 'red')         # 빨간 불 켜기
    buddy.play('wave')            # 손 흔들기 동작
"""

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional

from . import protocol as p
from .bus import SerialBus
from .friendly import COLOR_BITS, color_from_bits, color_name, mood, problem_codes, problem_texts
from .models import angle_to_position, get_spec, model_from_eep, \
    normalize_model_name, position_to_angle, volt_per_count
from .sim_bus import SimBus


@dataclass
class BuddyState:
    id: int
    model: str
    online: bool = False
    angle: float = 0.0
    position: int = 0
    voltage: float = 0.0
    heat_percent: int = 0
    effort: int = 0
    strong: bool = False
    moving: bool = False
    color: str = 'off'
    status_error: int = 0
    problems: List[str] = field(default_factory=list)
    problem_texts: List[str] = field(default_factory=list)
    mood: str = '💤'


class Buddy:
    def __init__(self, port: str = 'sim', baud: int = 115200,
                 ids: Optional[Iterable[int]] = None, model: str = 'auto',
                 lang: str = 'ko', bus=None):
        """port='sim' 이면 가상 서보, 아니면 '/dev/ttyUSB0' 같은 포트 이름.

        ids 를 안 주면 연결된 서보를 자동으로 찾아요.
        model='auto' 면 서보에게 모델을 물어보고, 대답이 없으면 DRS-0101 로 생각해요.
        """
        self.bus = bus or (SimBus() if port == 'sim' else SerialBus(port, baud))
        self.lang = lang
        self.default_model = normalize_model_name(model) if model != 'auto' else None
        self.models: Dict[int, str] = {}
        self._max_heat: Dict[int, int] = {}
        self._strong: Dict[int, bool] = {}
        self._colors: Dict[int, str] = {}
        if ids is None and self.bus.port != 'sim':
            print('🔎 서보 친구들을 찾는 중이에요... (몇 초 걸려요. 번호를 알면 ids=[1, 2] 로 빨라져요)')
        for servo_id in (list(ids) if ids is not None else self.find()):
            self.add(servo_id)

    # ─── 친구 찾기 ────────────────────────────────────────────
    @property
    def ids(self) -> List[int]:
        return sorted(self.models)

    def ping(self, servo_id: int, timeout: float = 0.03) -> bool:
        """'거기 있니?' 하고 물어봐요."""
        return self.bus.request(p.stat(servo_id), servo_id, p.CMD_STAT, timeout) is not None

    def find(self, first: int = 0, last: int = p.MAX_ID,
             on_progress: Optional[Callable[[int, List[int]], None]] = None) -> List[int]:
        """first ~ last 번호를 하나씩 불러서 대답한 서보 번호를 돌려줘요."""
        found: List[int] = []
        for servo_id in range(first, last + 1):
            if self.ping(servo_id):
                found.append(servo_id)
            if on_progress:
                on_progress(servo_id, found)
        return found

    def add(self, servo_id: int) -> None:
        """서보를 친구 목록에 넣고 대답 방식을 맞춰요."""
        self.bus.send(p.ram_write(servo_id, p.RAM_ACK_POLICY, [1]))
        self.models[servo_id] = self.default_model or self.detect_model(servo_id) or 'DRS-0101'
        reply = self.bus.request(p.ram_read(servo_id, p.RAM_MAX_TEMPERATURE, 1),
                                 servo_id, p.CMD_RAM_READ)
        value = reply.register_bytes() if reply else b''
        self._max_heat[servo_id] = value[0] if value and value[0] else 0xDF

    def detect_model(self, servo_id: int) -> Optional[str]:
        reply = self.bus.request(p.eep_read(servo_id, p.EEP_MODEL, 2), servo_id, p.CMD_EEP_READ)
        raw = reply.register_bytes() if reply else b''
        return model_from_eep(raw[0], raw[1]) if len(raw) == 2 else None

    def _targets(self, servo_id: Optional[int]) -> List[int]:
        return self.ids if not servo_id else [servo_id]

    # ─── 움직이기 ─────────────────────────────────────────────
    def move(self, servo_id: int, angle: float, seconds: float = 1.0,
             color: Optional[str] = None) -> None:
        """서보 하나를 angle 도로 seconds 초 동안 움직여요. (-150 ~ 150도)"""
        self.move_many({servo_id: angle}, seconds, {servo_id: color} if color else None)

    def move_many(self, angles: Dict[int, float], seconds: float = 1.0,
                  colors: Optional[Dict[int, str]] = None) -> None:
        """여러 서보를 한꺼번에 움직여요. 예: move_many({1: 30, 2: -30})"""
        if not angles:
            return
        colors = colors or {}
        targets = []
        for servo_id, angle in angles.items():
            servo_id = int(servo_id)
            if not self._strong.get(servo_id):
                self.strong(servo_id)
            led = COLOR_BITS.get(color_name(colors.get(servo_id, '')) or '', None)
            if led is None:
                led = COLOR_BITS.get(self._color_of(servo_id), 0)
            spec = get_spec(self.models.get(servo_id))
            targets.append(p.JogTarget(servo_id, angle_to_position(spec, angle), led))
        self.bus.send(p.build_jog(targets, seconds * 1000))

    def spin(self, servo_id: int, speed: int) -> None:
        """바퀴처럼 계속 돌려요. speed: -1023 ~ 1023 (0이면 멈춤)"""
        if not self._strong.get(servo_id):
            self.strong(servo_id)
        led = COLOR_BITS.get(self._color_of(servo_id), 0)
        self.bus.send(p.build_jog([p.JogTarget(servo_id, int(speed), led, spin=True)], 0))

    def stop(self, servo_id: Optional[int] = None) -> None:
        """그 자리에 딱 멈춰요."""
        here = {sid: self.angle(sid) for sid in self._targets(servo_id)}
        self.move_many({sid: a for sid, a in here.items() if a is not None}, 0.05)

    def center(self, seconds: float = 1.0) -> None:
        """모두 가운데(0도)로 돌아가요."""
        self.move_many({sid: 0.0 for sid in self.ids}, seconds)

    # ─── 불빛, 힘 ─────────────────────────────────────────────
    def color(self, servo_id: Optional[int], name: str) -> None:
        """LED 색 바꾸기. servo_id 가 None 이나 0 이면 모두."""
        key = color_name(name)
        if key is None:
            raise ValueError(f'"{name}" 은(는) 모르는 색이에요. 쓸 수 있는 색: {", ".join(COLOR_BITS)}')
        for sid in self._targets(servo_id):
            self.bus.send(p.ram_write(sid, p.RAM_LED, [COLOR_BITS[key]]))
            self._colors[sid] = key

    def strong(self, servo_id: Optional[int] = None) -> None:
        """힘주기 (토크 ON): 서보가 자리를 꽉 지켜요."""
        self._set_torque(servo_id, p.TORQUE_ON)

    def relax(self, servo_id: Optional[int] = None) -> None:
        """쉬기 (토크 OFF): 손으로 돌릴 수 있어요."""
        self._set_torque(servo_id, p.TORQUE_FREE)

    def _set_torque(self, servo_id: Optional[int], value: int) -> None:
        for sid in self._targets(servo_id):
            self.bus.send(p.ram_write(sid, p.RAM_TORQUE, [value]))
            self._strong[sid] = value == p.TORQUE_ON

    def _color_of(self, servo_id: int) -> str:
        return self._colors.get(servo_id, 'off')

    # ─── 상태 읽기 ────────────────────────────────────────────
    def angle(self, servo_id: int) -> Optional[float]:
        """지금 각도. 대답이 없으면 None."""
        reply = self.bus.request(p.ram_read(servo_id, p.RAM_CAL_POSITION, 2),
                                 servo_id, p.CMD_RAM_READ)
        raw = reply.register_bytes() if reply else b''
        if len(raw) < 2:
            return None
        spec = get_spec(self.models.get(servo_id))
        return position_to_angle(spec, ((raw[1] & spec.msb_mask) << 8) | raw[0])

    def state(self, servo_id: int) -> BuddyState:
        """위치, 전압, 온도, 기분까지 한 번에 읽어요."""
        model = self.models.get(servo_id, 'DRS-0101')
        result = BuddyState(id=servo_id, model=model)
        reply = self.bus.request(p.ram_read(servo_id, p.BLOCK_START, p.BLOCK_LENGTH),
                                 servo_id, p.CMD_RAM_READ)
        raw = reply.register_bytes() if reply else b''
        if len(raw) < p.BLOCK_LENGTH:
            return result
        spec = get_spec(model)
        error, detail = reply.status()
        result.online = True
        result.strong = raw[0] == p.TORQUE_ON
        self._strong[servo_id] = result.strong
        result.color = color_from_bits(raw[1])
        result.voltage = round(raw[2] * volt_per_count(model), 1)
        result.heat_percent = min(100, round(raw[3] * 100 / self._max_heat.get(servo_id, 0xDF)))
        result.position = ((raw[7] & spec.msb_mask) << 8) | raw[6]
        result.angle = position_to_angle(spec, result.position)
        result.effort = p.to_signed16(raw[12], raw[13])
        result.moving = bool(detail & 0x01)
        result.status_error = error
        result.problems = problem_codes(error)
        result.problem_texts = problem_texts(error, self.lang)
        result.mood = mood(error, result.strong, result.moving)
        return result

    def states(self) -> List[BuddyState]:
        return [self.state(sid) for sid in self.ids]

    # ─── 돌보기 ───────────────────────────────────────────────
    def fix(self, servo_id: Optional[int] = None) -> None:
        """아픈 곳(에러)을 지우고 다시 힘을 줘요."""
        for sid in self._targets(servo_id):
            self.bus.send(p.ram_write(sid, p.RAM_STATUS_ERROR, [0, 0]))
        self.strong(servo_id)

    def reboot(self, servo_id: int) -> None:
        self.bus.send(p.reboot(servo_id))
        self._strong[servo_id] = False
        time.sleep(0.3)
        self.bus.send(p.ram_write(servo_id, p.RAM_ACK_POLICY, [1]))

    def change_id(self, old_id: int, new_id: int) -> str:
        """서보 이름표(ID)를 바꿔요. 성공하면 안내 문장을 돌려줘요."""
        if not 0 <= new_id <= p.MAX_ID:
            raise ValueError(f'ID 는 0 ~ {p.MAX_ID} 사이여야 해요.')
        if new_id != old_id and self.ping(new_id):
            raise ValueError(f'{new_id}번은 이미 다른 서보가 쓰고 있어요!')
        self.bus.send(p.eep_write(old_id, p.EEP_ID, [new_id]))
        self.reboot(old_id)
        if not self.ping(new_id, timeout=0.2):
            raise RuntimeError(f'{new_id}번이 대답하지 않아요. 전원을 껐다 켜 보세요.')
        self.models.pop(old_id, None)
        self._strong.pop(old_id, None)
        self.add(new_id)
        return f'{old_id}번 서보가 이제 {new_id}번이 되었어요! 🎉'

    def factory_reset(self, servo_id: int) -> None:
        """공장 초기화 (ID 와 통신 속도는 그대로 둬요)."""
        self.bus.send(p.rollback(servo_id, keep_id=True, keep_baud=True))
        self.reboot(servo_id)

    # ─── 동작 ─────────────────────────────────────────────────
    def play(self, motion, speed: float = 1.0, loop: bool = False, stop_event=None) -> None:
        """동작 재생. motion 은 'wave' 같은 이름, 파일 경로, 또는 동작 dict."""
        from .motions import play_motion, resolve_motion
        play_motion(self, resolve_motion(motion, self.ids), speed, loop, stop_event)

    @staticmethod
    def wait(seconds: float) -> None:
        time.sleep(seconds)

    def close(self) -> None:
        self.bus.close()

    def __enter__(self) -> 'Buddy':
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
