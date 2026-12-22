"""서보 영점 보정: 조립한 로봇의 관절이 3D 모델과 같은 각도를 가리키게 맞춰요.

혼(horn)을 끼울 때 톱니 하나만 어긋나도 관절이 몇 도씩 틀어져요. HerkuleX 서보는
'보정 값(Calibration Difference)' 을 기억해서, 읽는 위치와 가는 위치를 그만큼 옮겨 줘요.

    1. 힘을 빼고 로봇을 기본 자세(3D 와 같은 자세)로 손으로 맞춰요
    2. 서보가 읽은 위치와 기본 자세의 위치 차이를 보정 값에 더해요
    3. 다시 읽어서 맞았는지 확인하고, 맞으면 EEP(전원을 꺼도 기억)에 저장해요

보정 값의 방향(+/-)은 설명서마다 다르게 적혀 있어서, RAM 에 먼저 써 보고 다시 읽어서
맞는 방향을 골라요. 틀리면 원래 값으로 되돌려요.

레지스터 (HerkuleX 놀이터 앱의 registers.js 와 같아요):
    DRS-0101/0201/0401/0601: EEP 53, RAM 47 (1바이트, -127 ~ 127)
    DRS-0102/0402/0602:      EEP 52, RAM 46 (2바이트)
"""

import time
from dataclasses import dataclass
from typing import Optional, Tuple

from . import protocol as p
from .models import get_spec


class CalibrationError(ValueError):
    """사람에게 보여줄 문장을 담은 보정 에러."""


@dataclass(frozen=True)
class CalRegister:
    ram: int
    eep: int
    size: int

    @property
    def limit(self) -> int:
        return 127 if self.size == 1 else 2047


def register_for(model: str) -> CalRegister:
    if get_spec(model).has_velocity_gain:
        return CalRegister(ram=46, eep=52, size=2)
    return CalRegister(ram=47, eep=53, size=1)


def decode(raw: bytes, size: int) -> int:
    if size == 1:
        return raw[0] - 256 if raw[0] & 0x80 else raw[0]
    return p.to_signed16(raw[0], raw[1])


def encode(value: int, size: int):
    if size == 1:
        return [value & 0xFF]
    return p.word(value)


def read_position(buddy, servo_id: int) -> Optional[int]:
    """보정된 지금 위치 (RAM 58). 대답이 없으면 None."""
    reply = buddy.bus.request(p.ram_read(servo_id, p.RAM_CAL_POSITION, 2), servo_id, p.CMD_RAM_READ, 0.08)
    raw = reply.register_bytes() if reply else b''
    if len(raw) < 2:
        return None
    spec = get_spec(buddy.models.get(servo_id))
    return ((raw[1] & spec.msb_mask) << 8) | raw[0]


def read_difference(buddy, servo_id: int) -> Optional[int]:
    reg = register_for(buddy.models.get(servo_id, 'DRS-0101'))
    reply = buddy.bus.request(p.ram_read(servo_id, reg.ram, reg.size), servo_id, p.CMD_RAM_READ, 0.08)
    raw = reply.register_bytes() if reply else b''
    return decode(raw, reg.size) if len(raw) >= reg.size else None


def write_difference(buddy, servo_id: int, value: int, save: bool) -> None:
    reg = register_for(buddy.models.get(servo_id, 'DRS-0101'))
    if not -reg.limit <= value <= reg.limit:
        raise CalibrationError(f'{servo_id}번 서보의 보정 값({value})이 너무 커요. 혼을 한 칸 옮겨 끼워 주세요.')
    buddy.bus.send(p.ram_write(servo_id, reg.ram, encode(value, reg.size)))
    if save:
        buddy.bus.send(p.eep_write(servo_id, reg.eep, encode(value, reg.size)))


def calibrate(buddy, servo_id: int, target: int, tolerance: int = 2,
              settle: float = 0.03) -> Tuple[int, int, int]:
    """지금 자세가 target 위치가 되도록 보정해요. (보정 전 위치, 보정 후 위치, 새 보정 값)"""
    buddy.relax(servo_id)  # 힘을 준 채로 영점을 옮기면 관절이 갑자기 움직여요
    before = read_position(buddy, servo_id)
    old = read_difference(buddy, servo_id)
    if before is None or old is None:
        raise CalibrationError(f'{servo_id}번 서보가 대답하지 않아요.')
    delta = int(target) - before
    if delta == 0:
        return before, before, old
    for sign in (1, -1):  # 1: 보정 위치 = 진짜 위치 - 보정 값
        value = old - sign * delta
        try:
            write_difference(buddy, servo_id, value, save=False)
        except CalibrationError:
            continue
        time.sleep(settle)
        after = read_position(buddy, servo_id)
        if after is not None and abs(after - target) <= tolerance:
            write_difference(buddy, servo_id, value, save=True)
            return before, after, value
    write_difference(buddy, servo_id, old, save=False)
    reg = register_for(buddy.models.get(servo_id, 'DRS-0101'))
    if abs(delta) > reg.limit:
        raise CalibrationError(f'{servo_id}번 관절이 너무 많이 틀어졌어요({delta}). 혼을 다시 끼워 주세요.')
    raise CalibrationError(f'{servo_id}번 서보의 영점을 맞추지 못했어요. 관절을 손으로 잡고 다시 해 주세요.')


def clear(buddy, servo_id: int) -> None:
    buddy.relax(servo_id)
    write_difference(buddy, servo_id, 0, save=True)
