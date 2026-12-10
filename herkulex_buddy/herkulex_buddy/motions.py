"""동작(모션): 여러 장의 '자세 사진(프레임)'을 차례로 보여주면 춤이 돼요.

동작 파일(.json) 모양 — HerkuleX Playground 앱에서 만든 파일도 똑같아요:

    {
      "format": "herkulex-buddy-motion",
      "version": 1,
      "name": "my dance",
      "emoji": "💃",
      "frames": [
        {"seconds": 0.8, "hold": 0.2, "angles": {"1": 30, "2": -30}, "colors": {"1": "red"}},
        {"seconds": 0.8, "angles": {"1": -30, "2": 30}}
      ]
    }

- seconds : 그 자세까지 가는 시간 (초)
- hold    : 도착해서 기다리는 시간 (초, 없어도 돼요)
- angles  : 서보 번호 -> 각도
- colors  : 서보 번호 -> LED 색 (없어도 돼요)
"""

import json
import threading
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from .friendly import color_name
from .models import clamp_angle

FORMAT = 'herkulex-buddy-motion'
RAINBOW = ['red', 'yellow', 'green', 'cyan', 'blue', 'pink']
BUILTIN_EMOJI = {'wave': '👋', 'nod': '🙆', 'dance': '💃', 'wiggle': '🐛', 'rainbow': '🌈'}


class MotionError(ValueError):
    pass


def _frame(seconds: float, angles: Dict[int, float], colors: Optional[Dict[int, str]] = None,
           hold: float = 0.0) -> dict:
    frame = {'seconds': seconds, 'angles': {str(k): v for k, v in angles.items()}}
    if colors:
        frame['colors'] = {str(k): v for k, v in colors.items()}
    if hold:
        frame['hold'] = hold
    return frame


def builtin_motion(name: str, ids: Sequence[int]) -> dict:
    """기본 동작을 지금 연결된 서보 번호에 맞춰 만들어요.

    (Playground 앱의 src/core/motion.js 도 같은 규칙으로 만들어요.)
    """
    ids = list(ids)
    if not ids:
        raise MotionError('움직일 서보가 없어요. 먼저 서보를 찾아 주세요.')
    first = ids[:1]
    frames: List[dict] = []
    if name == 'wave':
        for i, angle in enumerate([40, -40, 40, -40, 0]):
            color = 'cyan' if i % 2 == 0 else 'blue'
            frames.append(_frame(0.4, {s: angle for s in first}, {s: color for s in first}))
    elif name == 'nod':
        for angle in [25, -10, 25, -10, 0]:
            frames.append(_frame(0.35, {s: angle for s in ids}, {s: 'green' for s in ids}))
    elif name == 'dance':
        for step in range(6):
            sign = 1 if step % 2 == 0 else -1
            angles = {s: sign * (45 if i % 2 == 0 else -45) for i, s in enumerate(ids)}
            colors = {s: RAINBOW[(step + i) % len(RAINBOW)] for i, s in enumerate(ids)}
            frames.append(_frame(0.5, angles, colors, hold=0.1))
        frames.append(_frame(0.6, {s: 0 for s in ids}, {s: 'white' for s in ids}))
    elif name == 'wiggle':
        for step in range(8):
            angle = 15 if step % 2 == 0 else -15
            frames.append(_frame(0.2, {s: angle for s in ids}, {s: 'pink' for s in ids}))
        frames.append(_frame(0.3, {s: 0 for s in ids}))
    elif name == 'rainbow':
        for color in RAINBOW + ['off']:
            frames.append({'seconds': 0.4, 'angles': {}, 'colors': {str(s): color for s in ids}})
    else:
        raise MotionError(f'"{name}" 동작은 없어요. 기본 동작: {", ".join(BUILTIN_EMOJI)}')
    return {'format': FORMAT, 'version': 1, 'name': name,
            'emoji': BUILTIN_EMOJI[name], 'frames': frames}


def validate_motion(motion: dict) -> dict:
    """동작 dict 가 올바른지 확인하고, 각도/시간을 안전한 범위로 정리해요."""
    if not isinstance(motion, dict) or not isinstance(motion.get('frames'), list):
        raise MotionError('동작 파일에 "frames" 목록이 없어요.')
    frames = []
    for index, frame in enumerate(motion['frames']):
        try:
            seconds = max(0.0, min(float(frame.get('seconds', 1.0)), 2.85))
            hold = max(0.0, float(frame.get('hold', 0.0)))
            angles = {int(k): clamp_angle(float(v)) for k, v in frame.get('angles', {}).items()}
            colors = {int(k): color_name(v) or 'off' for k, v in frame.get('colors', {}).items()}
        except (TypeError, ValueError, AttributeError) as exc:
            raise MotionError(f'{index + 1}번째 자세가 이상해요: {exc}') from exc
        frames.append({'seconds': seconds, 'hold': hold, 'angles': angles, 'colors': colors})
    return {**motion, 'frames': frames}


def load_motion(path: str) -> dict:
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise MotionError(f'동작 파일을 읽을 수 없어요: {exc}') from exc
    return validate_motion(data)


def save_motion(motion: dict, path: str) -> None:
    out = {'format': FORMAT, 'version': 1, **motion}
    Path(path).expanduser().write_text(json.dumps(out, ensure_ascii=False, indent=2),
                                       encoding='utf-8')


def resolve_motion(motion, ids: Sequence[int], search_dirs: Sequence[str] = ()) -> dict:
    """이름, 파일 경로, dict 무엇이든 받아서 재생할 수 있는 동작으로 만들어요."""
    if isinstance(motion, dict):
        return validate_motion(motion)
    name = str(motion).strip()
    if name in BUILTIN_EMOJI:
        return validate_motion(builtin_motion(name, ids))
    candidates = [Path(name).expanduser()]
    for folder in search_dirs:
        candidates += [Path(folder).expanduser() / name, Path(folder).expanduser() / f'{name}.json']
    for path in candidates:
        if path.is_file():
            return load_motion(str(path))
    raise MotionError(f'"{name}" 동작을 찾을 수 없어요. 기본 동작: {", ".join(BUILTIN_EMOJI)}')


def play_motion(buddy, motion: dict, speed: float = 1.0, loop: bool = False,
                stop_event: Optional[threading.Event] = None,
                on_frame=None) -> bool:
    """동작을 재생해요. 끝까지 하면 True, 중간에 멈추면 False."""
    stop_event = stop_event or threading.Event()
    speed = speed if speed and speed > 0 else 1.0
    while True:
        for index, frame in enumerate(motion['frames']):
            if stop_event.is_set():
                return False
            if on_frame:
                on_frame(index)
            seconds = frame['seconds'] / speed
            known = {sid: a for sid, a in frame['angles'].items() if sid in buddy.models}
            colors = {sid: c for sid, c in frame['colors'].items() if sid in buddy.models}
            if known:
                buddy.move_many(known, seconds, colors)
            else:
                for sid, color in colors.items():
                    buddy.color(sid, color)
            if stop_event.wait(seconds + frame['hold'] / speed):
                return False
        if not loop:
            return True
