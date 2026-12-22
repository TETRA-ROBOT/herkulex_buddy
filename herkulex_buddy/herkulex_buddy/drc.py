"""HOVIS 로봇의 제어기 DRC-005T 와 주고받는 편지.

DRC-005T 는 HerkuleX 서보와 같은 모양의 편지를 쓰고, 253번(0xFD)으로 대답해요.
서보에게 가는 편지(S_JOG, RAM_READ ...)는 그대로 서보들에게 전해 줘요.
그래서 Buddy 로 서보 상태를 읽고, 이 파일의 편지로 로봇에 저장된 모션을 실행해요.

HOVIS Studio 의 src/core/drc.js 와 바이트까지 같아요.
"""

from typing import Optional

from . import protocol as p

DRC_ID = 0xFD

CMD_EEP_WRITE = 0x11
CMD_EEP_READ = 0x12
CMD_RAM_WRITE = 0x13
CMD_RAM_READ = 0x14
CMD_PLAY_MOTION = 0x16
CMD_PLAY_TASK = 0x17
CMD_PLAY_BUZZ = 0x18
CMD_STAT = 0x19
CMD_REBOOT = 0x1B

RAM_PLAYING_MOTION = 68
RAM_PLAYING_TASK = 69

STOP_MOTION = 254
TASK_RUN = 0
TASK_STOP = 254


def play_motion(number: int, ready_only: bool = False) -> bytes:
    """로봇에 저장된 number 번 모션 (0~127). ready_only 면 첫 자세로만 천천히 가요."""
    if not 0 <= number <= 127 and number != STOP_MOTION:
        raise ValueError(f'모션 번호는 0 ~ 127 이에요: {number}')
    return p.build_packet(DRC_ID, CMD_PLAY_MOTION, [number, 1 if ready_only else 0])


def stop_motion() -> bytes:
    return p.build_packet(DRC_ID, CMD_PLAY_MOTION, [STOP_MOTION, 0])


def play_task(instruction: int) -> bytes:
    return p.build_packet(DRC_ID, CMD_PLAY_TASK, [instruction])


def play_buzz(number: int) -> bytes:
    return p.build_packet(DRC_ID, CMD_PLAY_BUZZ, [0, number])


def status() -> bytes:
    return p.build_packet(DRC_ID, CMD_STAT)


def ram_read(address: int, length: int) -> bytes:
    return p.build_packet(DRC_ID, CMD_RAM_READ, [address, length])


def torque_all(on: bool) -> bytes:
    """모든 서보 힘주기/힘빼기 (모두에게 RAM 52번 쓰기)."""
    return p.ram_write(p.BROADCAST_ID, p.RAM_TORQUE, [p.TORQUE_ON if on else p.TORQUE_FREE])


def playing_motion_from(reply: Optional[p.Packet]) -> Optional[int]:
    """ram_read(RAM_PLAYING_MOTION, 1) 의 대답에서 지금 실행 중인 모션 번호."""
    raw = reply.register_bytes() if reply else b''
    return raw[0] if raw else None
