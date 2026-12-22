"""가상 DRC-005T: HOVIS 로봇이 없어도 관제(지도 그리기, 걷기)를 연습해요.

SimBus 의 가상 서보들 앞에 가상 제어기를 하나 더 둬요.
253번에게 온 편지(모션 실행, 상태)는 여기서 처리하고, 나머지는 서보들에게 전해 줘요.
"""

import time
from typing import Callable, Dict, List, Optional

from . import drc
from . import protocol as p
from .sim_bus import SimBus


class SimDrc(SimBus):
    def __init__(self, servos: Optional[Dict[int, str]] = None,
                 clock: Callable[[], float] = time.monotonic):
        super().__init__(servos, clock)
        self.playing: Optional[int] = None
        self.played: List[int] = []         # 테스트에서 어떤 모션을 실행했는지 봐요
        self.motion_seconds: Dict[int, float] = {}
        self._until = 0.0

    def _deliver(self, packet: bytes) -> List[p.Packet]:
        replies: List[p.Packet] = []
        rest = bytearray()
        for frame in p.parse_packets(bytearray(packet)):
            if frame.servo_id != drc.DRC_ID:
                rest += p.build_packet(frame.servo_id, frame.cmd, frame.data)
                continue
            self.sent.append(p.build_packet(frame.servo_id, frame.cmd, frame.data))
            answer = self._handle(frame.cmd, frame.data)
            if answer is not None:
                raw = p.build_packet(drc.DRC_ID, frame.cmd | p.ACK_FLAG, answer)
                replies += p.parse_packets(bytearray(raw))
        if rest:
            replies += super()._deliver(bytes(rest))
        return replies

    def playing_motion(self) -> Optional[int]:
        if self.playing is not None and self.clock() >= self._until:
            self.playing = None
        return self.playing

    def _handle(self, cmd: int, data: bytes) -> Optional[List[int]]:
        if cmd == drc.CMD_PLAY_MOTION and data:
            number = data[0]
            if number == drc.STOP_MOTION:
                self.playing = None
                return None
            self.played.append(number)
            self.playing = number
            self._until = self.clock() + self.motion_seconds.get(number, 1.0)
            return None
        if cmd == drc.CMD_STAT:
            return [0, 0]
        if cmd == drc.CMD_RAM_READ and len(data) >= 2 and data[0] == drc.RAM_PLAYING_MOTION:
            now = self.playing_motion()
            return [data[0], 1, 0xFF if now is None else now, 0, 0]
        return None
