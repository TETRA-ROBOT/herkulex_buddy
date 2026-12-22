"""가상 방: 진짜 로봇과 라이다가 없어도 지도 그리기를 연습해요.

벽은 선분으로 만들고, 가상 라이다는 로봇 자리에서 빛을 쏴서 가장 가까운 벽까지 거리를 재요.
가상 로봇은 걷기 모션을 할 때마다 조금씩 덜 가거나 더 돌아요(진짜 로봇처럼).
그래서 오도메트리만 믿으면 지도가 틀어지고, SLAM 이 라이다로 바로잡는 걸 볼 수 있어요.
"""

import math
import random
from typing import List, Optional, Sequence, Tuple

from .hovis import Step, apply_step

Point = Tuple[float, float]
Segment = Tuple[Point, Point]


def _box(x: float, y: float, w: float, h: float) -> List[Segment]:
    a, b, c, d = (x, y), (x + w, y), (x + w, y + h), (x, y + h)
    return [(a, b), (b, c), (c, d), (d, a)]


def default_room() -> List[Segment]:
    """6m x 4.5m 방. 가운데 칸막이, 책상, 상자가 있어요. 로봇은 (0.6, 0.6) 에서 시작해요."""
    walls: List[Segment] = _box(0.0, 0.0, 6.0, 4.5)
    walls += [((3.0, 0.0), (3.0, 2.2)), ((3.0, 3.2), (3.0, 4.5))]  # 문이 있는 칸막이
    walls += _box(1.2, 3.0, 1.0, 0.8)      # 책상
    walls += _box(4.2, 1.0, 0.5, 0.5)      # 상자
    walls += _box(4.8, 3.3, 0.7, 0.7)      # 소파 끝
    walls += [((1.5, 1.4), (2.2, 1.4))]    # 낮은 장
    return walls


def ray_distance(origin: Point, angle: float, walls: Sequence[Segment],
                 max_range: float) -> Optional[float]:
    ox, oy = origin
    dx, dy = math.cos(angle), math.sin(angle)
    best: Optional[float] = None
    for (x1, y1), (x2, y2) in walls:
        ex, ey = x2 - x1, y2 - y1
        denom = dx * ey - dy * ex
        if abs(denom) < 1e-12:
            continue
        t = ((x1 - ox) * ey - (y1 - oy) * ex) / denom   # 빛을 따라간 거리
        u = ((x1 - ox) * dy - (y1 - oy) * dx) / denom   # 벽 위의 위치 (0~1)
        if t > 0 and 0 <= u <= 1 and t <= max_range and (best is None or t < best):
            best = t
    return best


def point_to_segment(p: Point, seg: Segment) -> float:
    (x1, y1), (x2, y2) = seg
    ex, ey = x2 - x1, y2 - y1
    length2 = ex * ex + ey * ey
    t = 0.0 if length2 == 0 else max(0.0, min(1.0, ((p[0] - x1) * ex + (p[1] - y1) * ey) / length2))
    return math.hypot(p[0] - (x1 + t * ex), p[1] - (y1 + t * ey))


class SimWorld:
    def __init__(self, walls: Optional[List[Segment]] = None,
                 start: Tuple[float, float, float] = (0.6, 0.6, 0.0),
                 radius: float = 0.12, noise: float = 0.06, seed: Optional[int] = None):
        self.walls = walls if walls is not None else default_room()
        self.start = start
        self.truth = start      # 진짜 자리 (방 기준)
        self.radius = radius
        self.noise = noise
        self.rng = random.Random(seed)
        self.bumped = False
        self._step: Optional[Step] = None
        self._scale = (1.0, 1.0)
        self._done = 0.0

    def follow(self, step: Optional[Step], fraction: float) -> None:
        """걷기 모션 step 을 fraction 만큼 했을 때로 진짜 자리를 옮겨요 (조금 틀리게)."""
        if step is not self._step:
            self._step = step
            self._done = 0.0
            n = self.noise
            self._scale = (self.rng.uniform(1 - 1.5 * n, 1 + 0.5 * n), self.rng.uniform(1 - n, 1 + n))
        if not step or fraction <= self._done:
            return
        part = fraction - self._done
        self._done = fraction
        moved = Step(step.motion, step.dx * self._scale[0], step.dy * self._scale[0],
                     step.dyaw * self._scale[1], 1.0)
        nxt = apply_step(self.truth, moved, part)
        self.bumped = any(point_to_segment(nxt[:2], w) < self.radius for w in self.walls)
        self.truth = (self.truth[0], self.truth[1], nxt[2]) if self.bumped else nxt

    def scan(self, beams: int = 360, max_range: float = 8.0, min_range: float = 0.12,
             range_noise: float = 0.01) -> List[float]:
        """가상 라이다: 왼쪽으로 돌면서 beams 개의 거리 (못 잰 곳은 inf)."""
        x, y, yaw = self.truth
        out = []
        for i in range(beams):
            angle = yaw - math.pi + 2 * math.pi * i / beams
            d = ray_distance((x, y), angle, self.walls, max_range)
            if d is None or d < min_range:
                out.append(math.inf)
            else:
                out.append(d + self.rng.gauss(0.0, range_noise))
        return out
