"""예제 공통 도우미: dofXX_*.py 예제들이 함께 쓰는 작은 도구 상자예요.

이 파일은 라이브러리(herkulex_buddy)가 아니라 예제 폴더에 있는 파일이에요.
예제와 같은 폴더에 두고 쓰면 되고, 마음대로 고쳐도 괜찮아요.

모든 예제가 같은 명령줄 옵션을 가져요:

    --port sim            가상 서보 (기본값). 진짜는 --port COM3 또는 --port /dev/ttyUSB0
    --baud 115200         통신 속도 (진짜 서보만)
    --ids 1,2,3 / 1-7     서보 번호. 가상 서보는 이 번호 그대로 만들어져요
    --model auto          서보 모델 (auto = 서보에게 물어보기)
    --fast                기다리지 않고 바로 끝까지 실행 (테스트용, 가상 서보 전용)

'sim', 'sim2' 처럼 sim 으로 시작하는 포트 이름은 모두 가상 체인이에요.
이름이 다르면 서로 다른 체인이에요 (마스터-슬레이브 예제에서 써요).
"""

import argparse
import time
from typing import Dict, List, Optional, Sequence

import os
import sys

try:
    import herkulex_buddy  # noqa: F401  (설치되어 있으면 그대로 써요)
except ImportError:
    # 설치하지 않고 소스 폴더에서 바로 실행할 때: 한 단계 위 폴더(패키지 폴더)를 찾아 넣어요.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from herkulex_buddy import Buddy
from herkulex_buddy import protocol
from herkulex_buddy.bus import BusError
from herkulex_buddy.models import angle_to_position, get_spec, normalize_model_name
from herkulex_buddy.sim_bus import SimBus

# 서보에게 '몇 초 동안 움직여' 라고 한 번에 말할 수 있는 가장 긴 시간 (약 2.8초)
MAX_MOVE_SECONDS = protocol.MAX_PLAYTIME_MS / 1000.0


class VirtualClock:
    """--fast 에서 쓰는 가상 시계: 진짜로 기다리는 대신 시곗바늘만 앞으로 돌려요."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += max(0.0, float(seconds))


def is_sim(port: Optional[str]) -> bool:
    """'sim', 'sim2' 처럼 sim 으로 시작하면 가상 체인이에요."""
    return str(port or '').lower().startswith('sim')


def parse_ids(text: str) -> List[int]:
    """'1,2,3' 이나 '1-7' 이나 '1-3,10' 을 [1, 2, 3, ...] 목록으로 바꿔요."""
    ids: List[int] = []
    try:
        for part in str(text).split(','):
            part = part.strip()
            if not part:
                continue
            if '-' in part:
                first, last = part.split('-', 1)
                ids += range(int(first), int(last) + 1)
            else:
                ids.append(int(part))
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f'"{text}" 은(는) 서보 번호 목록이 아니에요. 예: 1,2,3 또는 1-7') from exc
    if not ids:
        raise argparse.ArgumentTypeError('서보 번호가 비어 있어요.')
    bad = [i for i in ids if not 0 <= i <= 253]
    if bad:
        raise argparse.ArgumentTypeError(f'서보 번호는 0 ~ 253 이어야 해요: {bad}')
    if len(set(ids)) != len(ids):
        raise argparse.ArgumentTypeError(f'같은 번호가 두 번 있어요: {ids}')
    return ids


def make_parser(description: str, default_ids: Sequence[int],
                sim_model: str = 'DRS-0101') -> argparse.ArgumentParser:
    """모든 예제가 같이 쓰는 옵션(--port, --baud, --ids, --model, --fast)을 만들어요."""
    parser = argparse.ArgumentParser(description=description,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--port', default='sim',
                        help='시리얼 포트 (예: COM3, /dev/ttyUSB0). 기본값 sim = 가상 서보')
    parser.add_argument('--baud', type=int, default=115200, help='통신 속도 (기본 115200)')
    parser.add_argument('--ids', type=parse_ids, default=list(default_ids),
                        help=f'서보 번호 (예: 1,2 또는 1-7). 기본 {",".join(map(str, default_ids))}')
    parser.add_argument('--model', default='auto',
                        help=f'서보 모델 (예: 0101, 0602). auto = 서보에게 물어봐요. '
                             f'가상 서보에서 auto 면 {sim_model}')
    parser.add_argument('--fast', action='store_true',
                        help='기다리지 않고 바로 끝까지 실행해요 (테스트용, 가상 서보 전용)')
    parser.set_defaults(sim_model=sim_model)
    return parser


def parse_args(parser: argparse.ArgumentParser, argv: Optional[Sequence[str]] = None,
               min_ids: int = 1, max_ids: int = 253) -> argparse.Namespace:
    """옵션을 읽고, 서보 개수와 --fast 를 검사해요."""
    args = parser.parse_args(argv)
    if not min_ids <= len(args.ids) <= max_ids:
        need = str(min_ids) if min_ids == max_ids else f'{min_ids}~{max_ids}'
        parser.error(f'이 예제는 서보 {need}개가 필요해요 (--ids 로 {len(args.ids)}개를 줬어요).')
    if args.model != 'auto' and normalize_model_name(args.model) is None:
        parser.error(f'"{args.model}" 은(는) 모르는 모델이에요. 예: 0101, 0201, 0401, 0601, 0602')
    ports = [value for name, value in vars(args).items() if name.endswith('port') and value]
    if args.fast and not all(is_sim(port) for port in ports):
        parser.error('--fast 는 가상 서보(--port sim)에서만 쓸 수 있어요. 진짜 서보는 천천히!')
    # --fast 면 모든 가상 체인이 같은 가상 시계를 함께 써요
    args.clock = VirtualClock() if args.fast else time.monotonic
    return args


def open_buddy(args: argparse.Namespace, port: Optional[str] = None,
               ids: Optional[Sequence[int]] = None, baud: Optional[int] = None) -> Buddy:
    """가상 또는 진짜 서보 체인을 열어서 Buddy 를 돌려줘요.

    - 가상(sim): ids 와 같은 번호의 가상 서보를 만들어요.
    - 진짜: ids 의 서보가 모두 대답하는지 확인하고, 없으면 친절하게 알려주고 끝내요.
    """
    port = port or args.port
    ids = list(ids if ids is not None else args.ids)
    if is_sim(port):
        model = args.model if args.model != 'auto' else args.sim_model
        bus = SimBus({sid: model for sid in ids}, clock=args.clock)
        buddy = Buddy(bus=bus, ids=ids)
        if args.fast:
            buddy.wait = args.clock.advance   # 기다리는 대신 가상 시계를 돌려요
        print(f'🎮 가상 서보 {ids} ({model}) 로 연습해요. 진짜 서보는 --port COM3 처럼 주세요.')
        return buddy
    try:
        buddy = Buddy(port, baud or args.baud, ids=ids, model=args.model)
    except BusError as exc:
        raise SystemExit(f'❌ {exc}') from exc
    missing = [sid for sid in ids if not buddy.ping(sid, timeout=0.1)]
    if missing:
        buddy.close()
        raise SystemExit(f'😢 {port} 에서 {missing}번 서보가 대답하지 않아요.\n'
                         '   전원, 선, 통신 속도(--baud), 번호(--ids)를 확인하거나 '
                         'buddy_doctor 로 찾아 보세요.')
    models = ', '.join(f'{sid}:{buddy.models[sid]}' for sid in ids)
    print(f'🔌 {port} @ {baud or args.baud}bps 에서 서보 {models} 를 찾았어요.')
    return buddy


def clamp(value: float, low: float, high: float) -> float:
    """value 를 low ~ high 사이로 잘라요. 안전 각도를 지킬 때 써요."""
    return max(low, min(high, float(value)))


def go(buddy: Buddy, angles: Dict[int, float], seconds: float, limit: float = 90.0,
       colors: Optional[Dict[int, str]] = None) -> None:
    """여러 서보를 '같은 시간' 동안 한꺼번에 움직이고, 도착할 때까지 기다려요.

    - angles: {서보 번호: 각도}. 각도는 ±limit 도 안으로 잘라요 (안전!).
    - seconds: 0.2초 ~ 약 2.8초. 모두 같은 시간이라 동시에 출발해서 동시에 도착해요.
    - buddy.move_many 는 여러 서보 명령을 편지(S_JOG 패킷) 한 장에 담아 보내요.
    """
    safe = {sid: clamp(angle, -limit, limit) for sid, angle in angles.items()}
    seconds = clamp(seconds, 0.2, MAX_MOVE_SECONDS)
    buddy.move_many(safe, seconds, colors)
    buddy.wait(seconds + 0.1)


def hand_turn(buddy: Buddy, servo_id: int, angle: float) -> bool:
    """가상 서보만: 힘을 뺀 서보를 '가상 손'으로 angle 도까지 돌려요.

    진짜 서보에서는 아무것도 안 하고 False 를 돌려줘요 (진짜 손으로 돌리면 돼요!).
    """
    if not hasattr(buddy.bus, 'hand_turn'):
        return False
    spec = get_spec(buddy.models.get(servo_id))
    buddy.bus.hand_turn(servo_id, angle_to_position(spec, angle))
    return True
