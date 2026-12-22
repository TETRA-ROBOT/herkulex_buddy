"""HOVIS Lite·Fighter 를 걷게 하고, 얼마나 걸었는지 세는 곳 (ROS 없이도 써요).

HOVIS 로봇은 바퀴가 없어서 "앞으로 걷기" 같은 모션을 로봇(DRC-005T)에 넣어 두고
그 모션을 실행해서 걸어요. 모션 한 번에 몇 cm 가는지 적어 두면,
걸은 횟수로 지금 어디쯤 있는지(오도메트리)를 계산할 수 있어요.

    걷기 모션 하나 = 모션 번호 + 한 번에 가는 거리(dx, dy) + 도는 각도 + 걸리는 시간

이 값은 로봇마다, 넣은 모션마다 달라요. config/hovis_lite.yaml 에서 고쳐 주세요.
"""

import json
import math
import re
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

WALKS = ('forward', 'backward', 'turn_left', 'turn_right', 'side_left', 'side_right')


@dataclass
class Step:
    """걷기 모션 하나."""

    motion: int          # 로봇에 저장된 모션 번호 (-1 이면 안 써요)
    dx: float = 0.0      # 한 번 실행하면 앞으로 가는 거리 (m, 뒤로는 -)
    dy: float = 0.0      # 왼쪽으로 가는 거리 (m, 오른쪽은 -)
    dyaw: float = 0.0    # 왼쪽으로 도는 각도 (라디안, 오른쪽은 -)
    seconds: float = 1.0  # 한 번 실행하는 데 걸리는 시간


@dataclass
class Profile:
    key: str
    name: str
    ids: List[int]
    model: str
    walks: Dict[str, Step] = field(default_factory=dict)
    battery_empty: float = 6.8   # 이 전압이면 0%
    battery_full: float = 8.4    # 이 전압이면 100%


def _default_walks(base: int, step: float, turn_deg: float, seconds: float) -> Dict[str, Step]:
    turn = math.radians(turn_deg)
    return {
        'forward': Step(base, dx=step, seconds=seconds),
        'backward': Step(base + 1, dx=-step * 0.8, seconds=seconds),
        'turn_left': Step(base + 2, dyaw=turn, seconds=seconds),
        'turn_right': Step(base + 3, dyaw=-turn, seconds=seconds),
        'side_left': Step(base + 4, dy=step * 0.6, seconds=seconds),
        'side_right': Step(base + 5, dy=-step * 0.6, seconds=seconds),
    }


# 서보 번호와 모델은 HOVIS Studio 의 로봇 파일과 같아요.
# 걷기 모션 번호는 예시예요. 로봇에 넣은 번호로 config 에서 바꿔 주세요.
PROFILES: Dict[str, Profile] = {
    'lite': Profile('lite', 'HOVIS Lite', list(range(20)), 'DRS-0101',
                    _default_walks(1, step=0.06, turn_deg=15.0, seconds=1.2)),
    'fighter': Profile('fighter', 'HOVIS Fighter', list(range(17)), 'DRS-0101',
                       _default_walks(1, step=0.07, turn_deg=20.0, seconds=1.0)),
}


def get_profile(key: str) -> Profile:
    key = (key or 'lite').strip().lower()
    for prefix, profile in PROFILES.items():
        if key.startswith(prefix):
            return Profile(profile.key, profile.name, list(profile.ids), profile.model,
                           dict(profile.walks), profile.battery_empty, profile.battery_full)
    raise ValueError(f'모르는 로봇이에요: {key} (lite 또는 fighter)')


def parse_ids(text: str) -> List[int]:
    """'0-19' 나 '1,2,5-7' 을 번호 목록으로."""
    ids: List[int] = []
    for part in filter(None, (x.strip() for x in str(text).split(','))):
        first, dash, last = part.partition('-')
        if dash:
            ids += range(int(first), int(last) + 1)
        else:
            ids.append(int(first))
    return ids


def parse_step(text: str, base: Optional[Step] = None) -> Step:
    """'motion=3, dx=0.06, turn=15, seconds=1.2' 처럼 쓴 걷기 모션 설정을 읽어요.

    쓰지 않은 값은 base 에서 가져와요. turn 은 도(°), dyaw 는 라디안이에요.
    """
    step = Step(**vars(base)) if base else Step(-1)
    for key, value in re.findall(r'(\w+)\s*[=:]\s*(-?[\d.]+)', str(text)):
        key = key.lower()
        if key == 'motion':
            step.motion = int(float(value))
        elif key in ('turn', 'yaw', 'deg'):
            step.dyaw = math.radians(float(value))
        elif key in ('dx', 'dy', 'dyaw', 'seconds'):
            setattr(step, key, float(value))
        else:
            raise ValueError(f'걷기 설정에 모르는 이름이 있어요: {key}')
    if step.seconds <= 0:
        raise ValueError('걷기 모션 시간(seconds)은 0 보다 커야 해요.')
    return step


def battery_percent(volts: float, empty: float, full: float) -> int:
    if volts <= 0 or full <= empty:
        return -1
    return int(round(max(0.0, min(1.0, (volts - empty) / (full - empty))) * 100))


def choose_walk(vx: float, vy: float, wz: float) -> Optional[str]:
    """/cmd_vel 속도에서 어떤 걷기 모션을 쓸지 골라요. 가만히 있으면 None."""
    moves = {
        'turn': abs(wz) * 0.3,   # 0.3 rad/s 돌기 ≈ 0.1 m/s 걷기 정도로 비교해요
        'x': abs(vx),
        'y': abs(vy),
    }
    kind, size = max(moves.items(), key=lambda item: item[1])
    if size < 0.01:
        return None
    if kind == 'turn':
        return 'turn_left' if wz > 0 else 'turn_right'
    if kind == 'x':
        return 'forward' if vx > 0 else 'backward'
    return 'side_left' if vy > 0 else 'side_right'


def apply_step(pose: Tuple[float, float, float], step: Step,
               fraction: float = 1.0) -> Tuple[float, float, float]:
    """pose(x, y, yaw) 에서 걷기 모션을 fraction 만큼 했을 때의 자세."""
    x, y, yaw = pose
    heading = yaw + step.dyaw * fraction / 2  # 돌면서 걸으면 가운데 방향으로 가요
    dx, dy = step.dx * fraction, step.dy * fraction
    return (x + dx * math.cos(heading) - dy * math.sin(heading),
            y + dx * math.sin(heading) + dy * math.cos(heading),
            wrap_angle(yaw + step.dyaw * fraction))


def wrap_angle(a: float) -> float:
    return math.atan2(math.sin(a), math.cos(a))


class Gait:
    """걷기 모션을 이어서 실행하고, 걸은 만큼 자세(오도메트리)를 더해요.

    모션은 중간에 끊으면 넘어질 수 있어서, 하나를 끝까지 한 다음에 다음 것을 골라요.
    """

    def __init__(self, walks: Dict[str, Step], clock: Callable[[], float] = time.monotonic):
        self.walks = {k: v for k, v in walks.items() if v.motion >= 0}
        self.clock = clock
        self.pose: Tuple[float, float, float] = (0.0, 0.0, 0.0)  # 지금 걷기 전의 자세
        self.action: Optional[str] = None
        self.step: Optional[Step] = None
        self.t0 = 0.0
        self.count = 0  # 지금까지 실행한 걷기 모션 수

    def fraction(self) -> float:
        if not self.step:
            return 0.0
        return max(0.0, min(1.0, (self.clock() - self.t0) / self.step.seconds))

    def busy(self) -> bool:
        return self.step is not None and self.fraction() < 1.0

    def tick(self, vx: float, vy: float, wz: float) -> Optional[Step]:
        """속도 명령을 보고, 지금 새로 실행할 걷기 모션이 있으면 돌려줘요."""
        if self.busy():
            return None
        self._finish()
        action = choose_walk(vx, vy, wz)
        step = self.walks.get(action) if action else None
        if not step:
            return None
        self.action, self.step, self.t0 = action, step, self.clock()
        self.count += 1
        return step

    def start(self, action: str) -> Optional[Step]:
        """속도 명령 없이 걷기 모션 하나를 바로 시작해요 (걸음 보정용)."""
        self._finish()
        step = self.walks.get(action)
        if step:
            self.action, self.step, self.t0 = action, step, self.clock()
            self.count += 1
        return step

    def finish(self) -> None:
        """하던 걷기 모션을 끝난 것으로 쳐요."""
        self._finish()

    def cancel(self) -> None:
        """멈추기: 하던 만큼만 자세에 더해요."""
        if self.step:
            self.pose = apply_step(self.pose, self.step, self.fraction())
        self.action = self.step = None

    def _finish(self) -> None:
        if self.step:
            self.pose = apply_step(self.pose, self.step, 1.0)
        self.action = self.step = None

    def current_pose(self) -> Tuple[float, float, float]:
        if not self.step:
            return self.pose
        return apply_step(self.pose, self.step, self.fraction())

    def velocity(self) -> Tuple[float, float, float]:
        """지금 걷는 속도 (앞, 옆, 돌기)."""
        if not self.busy():
            return (0.0, 0.0, 0.0)
        s = self.step
        return (s.dx / s.seconds, s.dy / s.seconds, s.dyaw / s.seconds)

    def reset(self, pose: Tuple[float, float, float] = (0.0, 0.0, 0.0)) -> None:
        self.pose = pose
        self.action = self.step = None


# ─── 걸음 보정 ────────────────────────────────────────────────

def step_dict(step: Step) -> Dict[str, float]:
    return {'motion': step.motion, 'dx': round(step.dx, 4), 'dy': round(step.dy, 4),
            'turn': round(math.degrees(step.dyaw), 2), 'seconds': round(step.seconds, 3)}


def step_from_dict(d: Dict[str, float]) -> Step:
    step = Step(int(d.get('motion', -1)), float(d.get('dx', 0)), float(d.get('dy', 0)),
                math.radians(float(d.get('turn', 0))), float(d.get('seconds', 1.0)))
    if step.seconds <= 0:
        raise ValueError('걷기 모션 시간(seconds)은 0 보다 커야 해요.')
    return step


def load_walks(path: str) -> Dict[str, Step]:
    """HOVIS Studio 에서 보정해 저장한 걷기 설정. 파일이 없으면 빈 dict."""
    file = Path(path).expanduser()
    if not file.is_file():
        return {}
    data = json.loads(file.read_text(encoding='utf-8'))
    return {k: step_from_dict(v) for k, v in data.get('walks', {}).items() if k in WALKS}


def save_walks(path: str, walks: Dict[str, Step]) -> Path:
    file = Path(path).expanduser()
    file.parent.mkdir(parents=True, exist_ok=True)
    body = {'format': 'hovis-walks', 'version': 1,
            'walks': {k: step_dict(v) for k, v in walks.items() if k in WALKS}}
    file.write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding='utf-8')
    return file


def measured_step(start: Tuple[float, float, float], end: Tuple[float, float, float],
                  count: int) -> Tuple[float, float, float]:
    """count 걸음 동안 start 에서 end 로 갔을 때 한 걸음의 (앞, 왼쪽, 도는 각도 rad).

    로봇이 처음 바라보던 방향을 기준으로 재요.
    """
    if count <= 0:
        raise ValueError('걸음 수는 1 이상이어야 해요.')
    dx, dy = end[0] - start[0], end[1] - start[1]
    c, s = math.cos(start[2]), math.sin(start[2])
    forward, left = dx * c + dy * s, -dx * s + dy * c
    turn = wrap_angle(end[2] - start[2])
    return forward / count, left / count, turn / count
