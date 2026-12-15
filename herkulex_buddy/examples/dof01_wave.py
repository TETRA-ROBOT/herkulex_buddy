"""[1축] 손 흔들기 + LED 색 + 상태 읽기 👋

서보 1개를 좌우로 흔들면서 LED 색을 바꾸고,
움직일 때마다 위치·전압·온도를 읽어서 화면에 보여줘요.

    python3 dof01_wave.py                               # 가상 서보 (기본)
    python3 dof01_wave.py --port /dev/ttyUSB0 --ids 1   # 진짜 서보 (리눅스)
    python3 dof01_wave.py --port COM3 --ids 10          # 진짜 서보 (윈도우)
    python3 dof01_wave.py --angle 30 --times 5 --seconds 0.5

⚠️ 안전 수칙
  - 서보 혼(돌아가는 부분) 주변을 비워 두세요. 손가락·전선이 끼지 않게!
  - 서보 전원은 설명서의 정격 전압(보통 7.4V ~ 12V)과 충분한 전류를 주는 어댑터·배터리를 쓰세요.
    USB 전원만으로는 서보를 돌릴 수 없어요.
  - 처음에는 꼭 가상 서보(--port sim)로 먼저 돌려 보세요.
  - Ctrl+C 를 누르면 멈추고, 마지막에 항상 힘을 빼요(relax).
"""

from example_kit import make_parser, open_buddy, parse_args

SAFE_LIMIT = 90.0   # 이 예제가 허용하는 가장 큰 각도 (±90도). 더 크게 주어도 여기서 잘라요.
COLORS = ['red', 'yellow', 'green', 'cyan', 'blue', 'pink']   # 차례로 바뀌는 LED 색


def print_state(buddy, servo_id: int) -> None:
    """서보 상태를 한 줄로 보여줘요."""
    s = buddy.state(servo_id)
    if not s.online:
        print('   (서보가 대답하지 않아요 😢)')
        return
    problems = ', '.join(s.problem_texts) or '없음'
    # heat_percent: 서보에 설정된 '최고 온도'에 비해 지금 몇 % 인지 (100% 가 되면 서보가 쉬어요)
    print(f'   📍 각도 {s.angle:+6.1f}도 (위치값 {s.position}) | 🔋 {s.voltage:.1f}V | '
          f'🌡️ 온도 {s.heat_percent}% | 기분 {s.mood} | 문제: {problems}')


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=[1])
    parser.add_argument('--angle', type=float, default=45.0, help='흔드는 각도 (±, 최대 90)')
    parser.add_argument('--times', type=int, default=3, help='몇 번 왕복할까요')
    parser.add_argument('--seconds', type=float, default=0.8, help='한 번 움직이는 시간 (초)')
    args = parse_args(parser, argv, min_ids=1, max_ids=1)

    angle = min(abs(args.angle), SAFE_LIMIT)       # 안전한 각도로 자르기
    seconds = max(0.2, args.seconds)               # 너무 빠르면 위험해요. 최소 0.2초
    buddy = open_buddy(args)
    sid = args.ids[0]
    try:
        print('처음 상태:')
        print_state(buddy, sid)

        step = 0
        for round_number in range(1, args.times + 1):
            for target in (angle, -angle):          # 오른쪽 → 왼쪽
                color = COLORS[step % len(COLORS)]
                step += 1
                # move(번호, 각도, 걸리는 시간, LED 색)
                buddy.move(sid, target, seconds=seconds, color=color)
                buddy.wait(seconds + 0.1)            # 도착할 때까지 조금 더 기다려요
                print(f'{round_number}번째 왕복: {target:+.0f}도로 이동 ({color})')
                print_state(buddy, sid)

        buddy.move(sid, 0, seconds=1.0, color='green')   # 가운데로 돌아오기
        buddy.wait(1.1)
        print('🏁 가운데로 돌아왔어요.')
        print_state(buddy, sid)
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        buddy.relax()     # 항상 마지막에 힘 빼기 (손으로 돌릴 수 있어요)
        buddy.close()


if __name__ == '__main__':
    main()
