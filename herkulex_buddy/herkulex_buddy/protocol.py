"""HerkuleX 서보와 주고받는 '편지(패킷)'를 만들고 읽는 곳.

서보와 이야기하려면 정해진 모양의 바이트 묶음을 보내야 해요.

    FF FF | 크기 | 서보번호 | 명령 | 검사값1 | 검사값2 | 내용...

- FF FF       : "지금부터 편지 시작!" 표시
- 크기        : 편지 전체 길이
- 검사값 1, 2 : 편지가 망가지지 않았는지 확인하는 숫자

이 파일은 시리얼 포트를 직접 만지지 않아요. 바이트만 만들고 읽어요.
그래서 진짜 서보 없이도 테스트할 수 있어요.
"""

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

HEADER = 0xFF
MIN_PACKET_SIZE = 7
MAX_PACKET_SIZE = 223
BROADCAST_ID = 0xFE
MAX_ID = 0xFD

# 요청 명령
CMD_EEP_WRITE = 0x01
CMD_EEP_READ = 0x02
CMD_RAM_WRITE = 0x03
CMD_RAM_READ = 0x04
CMD_I_JOG = 0x05
CMD_S_JOG = 0x06
CMD_STAT = 0x07
CMD_ROLLBACK = 0x08
CMD_REBOOT = 0x09
ACK_FLAG = 0x40  # 서보의 대답은 명령 번호에 0x40이 더해져요

# EEP (전원을 꺼도 기억하는 메모리) 주소
EEP_MODEL = 0          # 2바이트: 모델 번호
EEP_BAUD = 4
EEP_ID = 6

# RAM (전원을 끄면 잊어버리는 메모리) 주소
RAM_ID = 0
RAM_ACK_POLICY = 1
RAM_MAX_TEMPERATURE = 5
RAM_MAX_VOLTAGE = 7
RAM_KP = 24
RAM_KD = 26
RAM_KI = 28
RAM_STATUS_ERROR = 48
RAM_STATUS_DETAIL = 49
RAM_TORQUE = 52
RAM_LED = 53
RAM_VOLTAGE = 54
RAM_TEMPERATURE = 55
RAM_CAL_POSITION = 58
RAM_PWM = 64

# 상태를 한 번에 읽는 구간: 52(토크) ~ 65(PWM), 14바이트
BLOCK_START = RAM_TORQUE
BLOCK_LENGTH = 14

TORQUE_FREE = 0x00   # 쉬기: 손으로 돌릴 수 있어요
TORQUE_BRAKE = 0x40  # 브레이크: 천천히 버텨요
TORQUE_ON = 0x60     # 힘주기: 자리를 꽉 지켜요

# 통신 속도 값 (EEP 4번). 서보 속은 2,000,000 / (값 + 1) 로 계산해요.
BAUD_CODES: Dict[int, int] = {
    57600: 0x22,
    115200: 0x10,
    200000: 0x09,
    250000: 0x07,
    400000: 0x04,
    500000: 0x03,
    666666: 0x02,
    1000000: 0x01,  # 0x02 계열(DRS-0102/0402/0602)만 돼요
}

MAX_PLAYTIME_MS = 2856  # 한 번에 움직일 수 있는 가장 긴 시간 (255 x 11.2ms)


@dataclass
class Packet:
    """서보에게서 받은 편지 한 통."""

    servo_id: int
    cmd: int
    data: bytes

    @property
    def is_ack(self) -> bool:
        return bool(self.cmd & ACK_FLAG)

    @property
    def request_cmd(self) -> int:
        return self.cmd & ~ACK_FLAG

    def status(self) -> Tuple[int, int]:
        """대답 끝에 붙는 (에러, 자세한 상태) 두 바이트."""
        if len(self.data) < 2:
            return (0, 0)
        return (self.data[-2], self.data[-1])

    def register_bytes(self) -> bytes:
        """READ 대답에서 레지스터 값 부분만 꺼내요: [주소, 길이, 값..., 에러, 상태]."""
        if len(self.data) < 4:
            return b''
        length = self.data[1]
        return bytes(self.data[2:2 + length])


def checksums(size: int, servo_id: int, cmd: int, data: Iterable[int]) -> Tuple[int, int]:
    """검사값 두 개를 계산해요. 모든 바이트를 XOR 하고 마지막 비트를 지워요."""
    cs1 = size ^ servo_id ^ cmd
    for byte in data:
        cs1 ^= byte
    cs1 &= 0xFE
    cs2 = (~cs1) & 0xFE
    return cs1, cs2


def build_packet(servo_id: int, cmd: int, data: Sequence[int] = ()) -> bytes:
    """보낼 편지를 만들어요."""
    payload = bytes(int(b) & 0xFF for b in data)
    size = MIN_PACKET_SIZE + len(payload)
    if size > MAX_PACKET_SIZE:
        raise ValueError(f'packet too long ({size} bytes)')
    cs1, cs2 = checksums(size, servo_id, cmd, payload)
    return bytes([HEADER, HEADER, size, servo_id, cmd, cs1, cs2]) + payload


def parse_packets(buffer: bytearray) -> List[Packet]:
    """받은 바이트 더미에서 완성된 편지를 모두 꺼내요.

    꺼낸 부분과 망가진 부분은 buffer 에서 지워지고, 아직 덜 온 편지는 남겨둬요.
    """
    packets: List[Packet] = []
    while True:
        start = buffer.find(bytes([HEADER, HEADER]))
        if start < 0:
            # FF 하나로 끝나면 다음 FF 를 기다려요
            keep = 1 if buffer[-1:] == bytes([HEADER]) else 0
            del buffer[:len(buffer) - keep]
            return packets
        del buffer[:start]
        if len(buffer) < MIN_PACKET_SIZE:
            return packets
        size = buffer[2]
        if size < MIN_PACKET_SIZE or size > MAX_PACKET_SIZE:
            del buffer[:1]
            continue
        if len(buffer) < size:
            return packets
        frame = bytes(buffer[:size])
        servo_id, cmd, cs1, cs2 = frame[3], frame[4], frame[5], frame[6]
        data = frame[7:]
        if checksums(size, servo_id, cmd, data) != (cs1, cs2):
            del buffer[:1]  # 망가진 편지는 버리고 다음 FF 를 찾아요
            continue
        packets.append(Packet(servo_id, cmd, data))
        del buffer[:size]


# ─── 자주 쓰는 편지 만들기 ─────────────────────────────────────

def ram_write(servo_id: int, address: int, values: Sequence[int]) -> bytes:
    return build_packet(servo_id, CMD_RAM_WRITE, [address, len(values), *values])


def ram_read(servo_id: int, address: int, length: int) -> bytes:
    return build_packet(servo_id, CMD_RAM_READ, [address, length])


def eep_write(servo_id: int, address: int, values: Sequence[int]) -> bytes:
    return build_packet(servo_id, CMD_EEP_WRITE, [address, len(values), *values])


def eep_read(servo_id: int, address: int, length: int) -> bytes:
    return build_packet(servo_id, CMD_EEP_READ, [address, length])


def stat(servo_id: int) -> bytes:
    return build_packet(servo_id, CMD_STAT)


def reboot(servo_id: int) -> bytes:
    return build_packet(servo_id, CMD_REBOOT)


def rollback(servo_id: int, keep_id: bool = True, keep_baud: bool = True) -> bytes:
    """공장 초기화. 보통 ID 와 통신 속도는 그대로 둬요 (안 그러면 서보를 못 찾을 수 있어요)."""
    return build_packet(servo_id, CMD_ROLLBACK, [int(keep_id), int(keep_baud)])


def word(value: int) -> List[int]:
    """2바이트 숫자를 [작은 쪽, 큰 쪽] 으로 나눠요."""
    value &= 0xFFFF
    return [value & 0xFF, value >> 8]


def ms_to_playtime(ms: float) -> int:
    """밀리초를 서보 시간 단위(11.2ms)로 바꿔요."""
    if ms <= 0:
        return 0
    return int(min(ms, MAX_PLAYTIME_MS) / 11.2)


@dataclass
class JogTarget:
    """S_JOG 로 보낼 서보 한 개의 목표."""

    servo_id: int
    value: int           # 위치 모드: 목표 위치 / 회전 모드: 속도(-1023 ~ 1023)
    led_bits: int = 0    # colors.py 의 LED 비트 (초록 1, 파랑 2, 빨강 4)
    spin: bool = False   # True 면 바퀴처럼 계속 돌아요


def build_jog(targets: Sequence[JogTarget], playtime_ms: float) -> bytes:
    """여러 서보를 '동시에' 움직이는 편지 (S_JOG).

    서보가 한 개면 그 서보 번호로, 여러 개면 모두에게(0xFE) 보내요.
    내용: [시간, (위치 아래, 위치 위, 설정, 번호) x 서보 수]
    """
    if not targets:
        raise ValueError('no servos to move')
    data = [ms_to_playtime(playtime_ms)]
    for target in targets:
        value = target.value
        if target.spin:
            value = max(-1023, min(1023, value))
            value = (-value) | 0x4000 if value < 0 else value  # 14번 비트 = 반대 방향
        set_byte = ((target.led_bits & 0x07) << 2) | (0x02 if target.spin else 0x00)
        data += [*word(value), set_byte, target.servo_id]
    packet_id = targets[0].servo_id if len(targets) == 1 else BROADCAST_ID
    return build_packet(packet_id, CMD_S_JOG, data)


def to_signed16(lsb: int, msb: int) -> int:
    value = (msb << 8) | lsb
    return value - 0x10000 if value & 0x8000 else value


def reply_matches(packet: Packet, servo_id: int, cmd: int) -> bool:
    return packet.is_ack and packet.servo_id == servo_id and packet.request_cmd == cmd


def find_reply(packets: Sequence[Packet], servo_id: int, cmd: int) -> Optional[Packet]:
    for packet in packets:
        if reply_matches(packet, servo_id, cmd):
            return packet
    return None
