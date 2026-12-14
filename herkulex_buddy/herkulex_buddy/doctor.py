"""서보 의사 선생님: "서보가 대답을 안 해요!" 할 때 쓰는 진단 도구.

    ros2 run herkulex_buddy buddy_doctor                 # 모든 포트, 모든 속도 검사
    ros2 run herkulex_buddy buddy_doctor --port /dev/ttyUSB0 --all-ids

포트와 통신 속도를 하나씩 바꿔 가며 서보를 불러보고,
찾은 서보의 모델과 아픈 곳을 쉬운 말로 알려줘요.
"""

import argparse
from typing import List, Tuple

from . import protocol as p
from .bus import BusError, SerialBus, list_ports
from .buddy import Buddy
from .friendly import problem_texts

# 공장에서 나올 때 ID 는 보통 219번(0xDB)이에요. 253번도 자주 쓰여요.
QUICK_IDS = list(range(0, 21)) + [219, 253]
# 1000000 은 0x02 계열(DRS-0102/0402/0602)만 써요. 이 속도의 서보도 찾을 수 있게 넣어 둬요.
BAUDS = [115200, 57600, 1000000, 666666, 500000, 400000, 250000, 200000]


def scan(port: str, baud: int, ids: List[int]) -> List[Tuple[int, str, List[str]]]:
    try:
        bus = SerialBus(port, baud)
    except BusError as exc:
        print(f'   ❌ {exc}')
        return []
    found = []
    try:
        buddy = Buddy(bus=bus, ids=[])
        for servo_id in ids:
            if buddy.ping(servo_id, timeout=0.02):
                buddy.add(servo_id)
                state = buddy.state(servo_id)
                found.append((servo_id, buddy.models[servo_id], problem_texts(state.status_error)))
    finally:
        bus.close()
    return found


def main(argv: List[str] = None) -> None:
    parser = argparse.ArgumentParser(description='서보 의사 선생님 🩺')
    parser.add_argument('--port', help='검사할 포트 (안 쓰면 모두)')
    parser.add_argument('--baud', type=int, help='검사할 속도 (안 쓰면 모두)')
    parser.add_argument('--all-ids', action='store_true', help='0~253 번을 모두 불러요 (느려요)')
    args = parser.parse_args(argv)

    ports = [args.port] if args.port else list_ports()
    if not ports:
        print('🔌 시리얼 포트가 하나도 없어요. USB 선을 꽂아 주세요.')
        return
    ids = list(range(0, p.MAX_ID + 1)) if args.all_ids else QUICK_IDS
    bauds = [args.baud] if args.baud else BAUDS
    print(f'🩺 서보 의사 선생님이 {len(ports)}개 포트를 살펴볼게요...\n')
    total = 0
    for port in ports:
        for baud in bauds:
            print(f'🔎 {port} @ {baud}bps ...')
            for servo_id, model, problems in scan(port, baud, ids):
                total += 1
                print(f'   🎉 찾았다! {servo_id}번 서보 ({model})')
                for text in problems:
                    print(f'      {text}')
                if not problems:
                    print('      😊 아픈 곳 없이 건강해요!')
    print()
    if total:
        print(f'✅ 모두 {total}개의 서보를 찾았어요. 찾은 포트와 속도를 config/buddy.yaml 에 적어 주세요.')
    else:
        print('😢 아무도 못 찾았어요. 확인해 볼 것:\n'
              '  1. 서보에 전원(7~12V)이 들어왔나요? 켜질 때 LED 가 한 번 깜빡여요.\n'
              '  2. 신호선(TX/RX)이 바뀌어 꽂히지 않았나요?\n'
              '  3. 다른 프로그램이 포트를 쓰고 있지 않나요?\n'
              '  4. --all-ids 로 모든 번호를 불러 보세요.')


if __name__ == '__main__':
    main()
