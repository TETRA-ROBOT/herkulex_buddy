"""진짜 서보와 USB 시리얼 선으로 이야기하는 곳."""

import threading
import time
from typing import List, Optional

from . import protocol as p


class BusError(RuntimeError):
    """포트를 열 수 없을 때 등, 사람에게 보여줄 메시지를 담은 에러."""


class SerialBus:
    """pyserial 로 편지를 보내고 대답을 기다려요.

    여러 스레드(예: ROS 콜백 + 동작 재생)가 동시에 써도 편지가 섞이지 않게 잠금(lock)을 써요.
    """

    def __init__(self, port: str, baud: int = 115200):
        try:
            import serial  # 설치 안 돼 있어도 가상 모드는 쓸 수 있게 여기서 불러요
        except ImportError as exc:
            raise BusError('pyserial 이 없어요: sudo apt install python3-serial') from exc
        try:
            self._serial = serial.Serial(port, baud, timeout=0)
        except serial.SerialException as exc:
            raise BusError(_explain_open_error(port, exc)) from exc
        self._lock = threading.Lock()
        self._buffer = bytearray()
        self.port = port
        self.baud = baud

    def send(self, packet: bytes) -> None:
        with self._lock:
            self._serial.write(packet)
            self._serial.flush()

    def request(self, packet: bytes, servo_id: int, cmd: int,
                timeout: float = 0.05) -> Optional[p.Packet]:
        """편지를 보내고 그 서보의 대답을 timeout 초까지 기다려요."""
        with self._lock:
            self._serial.reset_input_buffer()
            self._buffer.clear()
            self._serial.write(packet)
            self._serial.flush()
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                waiting = self._serial.in_waiting
                if waiting:
                    self._buffer += self._serial.read(waiting)
                    reply = p.find_reply(p.parse_packets(self._buffer), servo_id, cmd)
                    if reply:
                        return reply
                else:
                    time.sleep(0.001)
            return None

    def close(self) -> None:
        with self._lock:
            if self._serial.is_open:
                self._serial.close()


def _explain_open_error(port: str, exc: Exception) -> str:
    text = str(exc)
    if 'Permission denied' in text:
        return (f'{port} 를 열 권한이 없어요. 어른에게 이 명령을 부탁하고 다시 로그인하세요:\n'
                '  sudo usermod -aG dialout $USER')
    if 'No such file' in text or 'could not open' in text:
        return f'{port} 를 찾을 수 없어요. USB 선이 꽂혀 있는지 확인하세요. ({text})'
    if 'busy' in text.lower():
        return f'{port} 를 다른 프로그램이 쓰고 있어요. 그 프로그램을 먼저 꺼 주세요.'
    return f'{port} 를 열 수 없어요: {text}'


def list_ports() -> List[str]:
    """컴퓨터에 꽂힌 시리얼 포트 이름 목록."""
    try:
        from serial.tools import list_ports as lp
    except ImportError:
        return []
    return sorted(info.device for info in lp.comports())
