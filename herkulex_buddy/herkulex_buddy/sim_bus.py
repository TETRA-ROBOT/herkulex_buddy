"""가상 서보: 진짜 서보가 없어도 똑같이 연습할 수 있어요.

진짜 서보처럼 편지(패킷)를 받아서 읽고, 검사값이 틀리면 무시하고,
필요하면 대답 편지를 만들어 줘요. 그래서 위쪽 코드는 진짜인지 가상인지 몰라도 돼요.
"""

import random
import threading
import time
from typing import Callable, Dict, List, Optional

from . import protocol as p
from .models import ModelSpec, get_spec

EEP_SIZE = 54
RAM_SIZE = 74
MAX_TEMP_RAW = 0xDF

# 위의 기본값과 다른 모델별 공장값 (주소, 바이트들).
# DRS-0602: 설명서 "[Kor]Herkulex0602 manual_140804.pdf" 19~21쪽 (진짜 서보 펌웨어 0.82 와 비교함).
# 다른 모델은 설명서를 확인할 때까지 위 기본값을 그대로 써요.
FACTORY_EEP = {
    'DRS-0602': (
        (8, [0x5F]),                                         # 에러 LED 정책
        (9, [0x15]),                                         # 토크 정책: 전압, 온도, 과부하
        (11, [80]), (12, [95]), (13, [170]),                 # 최고 온도, 최저/최고 전압
        (26, p.word(10627) + p.word(22129)),                 # 최소/최대 위치 (약 ±160도)
        (30, p.word(70) + p.word(0) + p.word(0)),            # 위치 Kp, Kd, Ki
    ),
}


class SimServo:
    # 보정된 위치 = 진짜 위치 - CAL_SIGN x 보정 값 (calibration.py 는 방향을 몰라도 맞춰요)
    CAL_SIGN = 1

    def __init__(self, servo_id: int, model: str, clock: Callable[[], float]):
        self.spec: ModelSpec = get_spec(model)
        self.clock = clock
        digits = self.spec.name[4:]  # 'DRS-0602' -> '0602'
        self.eep = bytearray(EEP_SIZE)
        self.eep[0], self.eep[1] = int(digits[:2]), int(digits[2:])
        self.eep[p.EEP_BAUD] = p.BAUD_CODES[115200]
        self.eep[p.EEP_ID] = servo_id
        self.eep[7] = 1  # ACK 정책: 읽기에만 대답
        self.eep[11] = MAX_TEMP_RAW
        # 공장 PID 기본값 (C++ 드라이버 모델 표와 같아요): Kp 440, Kd 8000, Ki 0
        self.eep[30:36] = bytes(p.word(440) + p.word(8000) + p.word(0))
        if self.spec.has_velocity_gain:
            self.eep[40:44] = bytes(p.word(100) + p.word(12000))
        for addr, data in FACTORY_EEP.get(self.spec.name, ()):
            self.eep[addr:addr + len(data)] = bytes(data)
        self.ram = bytearray(RAM_SIZE)
        self.position = float(self.spec.center)
        self.heat = 110.0
        self._boot()

    @property
    def servo_id(self) -> int:
        return self.ram[p.RAM_ID]

    def _boot(self) -> None:
        """전원을 켤 때처럼 EEP 내용을 RAM 으로 복사해요."""
        self.ram[0:EEP_SIZE - 6] = self.eep[6:EEP_SIZE]
        self.ram[p.RAM_TORQUE] = p.TORQUE_FREE
        self.ram[p.RAM_LED] = 0
        self.start = self.goal = self.position
        self.t0 = self.t1 = self.clock()
        self.spin_speed = 0

    def cal_difference(self) -> int:
        """보정 값 (RAM 47, 0x02 계열은 RAM 46~47)."""
        if self.spec.has_velocity_gain:
            return p.to_signed16(self.ram[46], self.ram[47])
        v = self.ram[47]
        return v - 256 if v & 0x80 else v

    # ─── 움직임 계산 ──────────────────────────────────────────
    def current_position(self) -> float:
        now = self.clock()
        strong = self.ram[p.RAM_TORQUE] == p.TORQUE_ON
        if strong and self.spin_speed:
            # 바퀴 모드: 계속 돌다가 끝에 닿으면 반대쪽으로 넘어가요
            delta = self.spin_speed * 0.3 * (now - self.t0) / self.spec.deg_per_count
            span = self.spec.max_position + 1
            self.position = (self.start + delta) % span
        elif strong and now < self.t1:
            ratio = (now - self.t0) / (self.t1 - self.t0)
            ratio = ratio * ratio * (3 - 2 * ratio)  # 부드럽게 출발하고 멈춰요
            self.position = self.start + (self.goal - self.start) * ratio
        elif strong:
            self.position = self.goal
        return self.position

    def moving(self) -> bool:
        strong = self.ram[p.RAM_TORQUE] == p.TORQUE_ON
        return strong and (bool(self.spin_speed) or self.clock() < self.t1)

    def jog(self, value: int, set_byte: int, playtime: int) -> None:
        self.current_position()
        self.ram[p.RAM_LED] = (set_byte >> 2) & 0x07
        self.start = self.position
        self.t0 = self.clock()
        if set_byte & 0x02:
            speed = value & 0x03FF
            self.spin_speed = -speed if value & 0x4000 else speed
            return
        self.spin_speed = 0
        if value > self.spec.max_position:
            self.ram[p.RAM_STATUS_ERROR] |= 0x02
            value = self.spec.max_position
        # 목표는 보정된 위치로 와요
        self.goal = float(value + self.CAL_SIGN * self.cal_difference())
        self.t1 = self.t0 + max(playtime * 0.0112, 0.001)

    def hand_turn(self, position: float) -> None:
        """가상 손으로 서보를 돌려요 (힘을 뺐을 때만 돌아가요)."""
        if self.ram[p.RAM_TORQUE] != p.TORQUE_ON:
            self.position = max(0.0, min(float(self.spec.max_position), position))

    def _refresh_ram(self) -> None:
        absolute = int(round(self.current_position()))
        position = max(0, min(self.spec.max_position, absolute - self.CAL_SIGN * self.cal_difference()))
        moving = self.moving()
        self.heat += (0.4 if moving else -0.2) + random.uniform(-0.3, 0.3)
        self.heat = max(100.0, min(200.0, self.heat))
        self.ram[p.RAM_VOLTAGE] = 100 + random.randint(-1, 1)   # 01xx/02xx 약 7.4V, 04xx/06xx 약 10V
        self.ram[p.RAM_TEMPERATURE] = int(self.heat)
        self.ram[p.RAM_CAL_POSITION:p.RAM_CAL_POSITION + 2] = bytes(p.word(position))
        self.ram[60:62] = bytes(p.word(absolute))
        effort = int(abs(self.spin_speed) or (300 if moving else 0))
        self.ram[p.RAM_PWM:p.RAM_PWM + 2] = bytes(p.word(effort))
        detail = 0x01 if moving else 0x02
        if self.ram[p.RAM_TORQUE] == p.TORQUE_ON:
            detail |= 0x40
        self.ram[p.RAM_STATUS_DETAIL] = detail

    def status_bytes(self) -> List[int]:
        return [self.ram[p.RAM_STATUS_ERROR], self.ram[p.RAM_STATUS_DETAIL]]

    # ─── 편지 처리 ────────────────────────────────────────────
    def handle(self, cmd: int, data: bytes) -> Optional[List[int]]:
        """편지를 처리하고, 대답할 내용(없으면 None)을 돌려줘요."""
        self._refresh_ram()
        if cmd in (p.CMD_RAM_READ, p.CMD_EEP_READ) and len(data) >= 2:
            memory = self.ram if cmd == p.CMD_RAM_READ else self.eep
            addr, length = data[0], data[1]
            values = list(memory[addr:addr + length]) + [0] * max(0, addr + length - len(memory))
            return [addr, length, *values, *self.status_bytes()]
        if cmd in (p.CMD_RAM_WRITE, p.CMD_EEP_WRITE) and len(data) >= 2:
            memory = self.ram if cmd == p.CMD_RAM_WRITE else self.eep
            addr, length = data[0], data[1]
            values = data[2:2 + length]
            if addr == p.RAM_TORQUE and cmd == p.CMD_RAM_WRITE:
                self.current_position()
                self.start = self.goal = self.position
                self.t1 = self.clock()
                self.spin_speed = 0
            memory[addr:addr + len(values)] = values
            return self.status_bytes()
        if cmd == p.CMD_REBOOT:
            self._boot()
            return None
        if cmd == p.CMD_ROLLBACK:
            keep_id, keep_baud = (data[0], data[1]) if len(data) >= 2 else (0, 0)
            old_id, old_baud = self.eep[p.EEP_ID], self.eep[p.EEP_BAUD]
            fresh = SimServo(253, self.spec.name, self.clock)
            self.eep[:] = fresh.eep
            if keep_id:
                self.eep[p.EEP_ID] = old_id
            if keep_baud:
                self.eep[p.EEP_BAUD] = old_baud
            return None
        if cmd == p.CMD_STAT:
            return self.status_bytes()
        return None

    def wants_reply(self, cmd: int) -> bool:
        policy = self.ram[p.RAM_ACK_POLICY]
        if cmd == p.CMD_STAT:
            return True
        if cmd in (p.CMD_RAM_READ, p.CMD_EEP_READ):
            return policy >= 1
        return policy >= 2 and cmd not in (p.CMD_S_JOG, p.CMD_I_JOG, p.CMD_REBOOT)


class SimBus:
    """진짜 SerialBus 와 똑같이 send / request / close 를 가진 가상 버스."""

    port = 'sim'
    baud = 115200

    def __init__(self, servos: Optional[Dict[int, str]] = None,
                 clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self._lock = threading.Lock()
        self.servos: List[SimServo] = [
            SimServo(sid, model, clock)
            for sid, model in (servos or {1: 'DRS-0101', 2: 'DRS-0101', 3: 'DRS-0602'}).items()
        ]
        self.sent: List[bytes] = []  # 테스트에서 무엇을 보냈는지 볼 수 있어요

    def _targets(self, servo_id: int) -> List[SimServo]:
        if servo_id == p.BROADCAST_ID:
            return list(self.servos)
        return [s for s in self.servos if s.servo_id == servo_id]

    def _deliver(self, packet: bytes) -> List[p.Packet]:
        self.sent.append(packet)
        replies: List[p.Packet] = []
        for frame in p.parse_packets(bytearray(packet)):
            if frame.cmd == p.CMD_S_JOG:
                self._deliver_jog(frame.data)
                continue
            for servo in self._targets(frame.servo_id):
                answer = servo.handle(frame.cmd, frame.data)
                if answer is not None and frame.servo_id != p.BROADCAST_ID \
                        and servo.wants_reply(frame.cmd):
                    raw = p.build_packet(servo.servo_id, frame.cmd | p.ACK_FLAG, answer)
                    replies += p.parse_packets(bytearray(raw))
        return replies

    def _deliver_jog(self, data: bytes) -> None:
        if not data:
            return
        playtime = data[0]
        for i in range(1, len(data) - 3, 4):
            value = data[i] | (data[i + 1] << 8)
            for servo in self._targets(data[i + 3]):
                servo.jog(value, data[i + 2], playtime)

    def send(self, packet: bytes) -> None:
        with self._lock:
            self._deliver(packet)

    def request(self, packet: bytes, servo_id: int, cmd: int,
                timeout: float = 0.05) -> Optional[p.Packet]:
        with self._lock:
            return p.find_reply(self._deliver(packet), servo_id, cmd)

    def hand_turn(self, servo_id: int, position: float) -> None:
        with self._lock:
            for servo in self._targets(servo_id):
                servo.hand_turn(position)

    def close(self) -> None:
        pass
