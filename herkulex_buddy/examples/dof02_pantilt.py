"""[2축] 팬-틸트: 지그재그로 둘러보기 + 원하는 곳 바라보기 👀

카메라 받침대처럼 서보 2개를 씁니다.
  - 팬(pan)  = 좌우로 고개 돌리기 (첫 번째 번호, 기본 1번)
  - 틸트(tilt) = 위아래로 고개 끄덕이기 (두 번째 번호, 기본 2번)

1) 래스터 스캔: 텔레비전 화면을 그리듯 한 줄씩 왼쪽→오른쪽, 오른쪽→왼쪽으로 훑어요.
2) 바라보기: --look 으로 준 (팬, 틸트) 각도를 차례로 바라봐요.

    python3 dof02_pantilt.py                                  # 가상 서보 (기본)
    python3 dof02_pantilt.py --port /dev/ttyUSB0 --ids 1,2    # 진짜 서보
    python3 dof02_pantilt.py --rows 4 --cols 5 --look 30,10 -20,-5

⚠️ 안전 수칙
  - 서보 혼 주변을 비워 두고, 카메라·전선이 돌다가 걸리지 않게 정리하세요.
  - 서보 전원은 정격 전압 어댑터·배터리로! USB 전원만으로는 안 돌아가요.
  - 처음에는 가상 서보(--port sim)로 먼저 돌려 보세요. Ctrl+C 로 멈추면 힘을 빼요.
"""

from example_kit import go, make_parser, open_buddy, parse_args

# 안전 범위: 팬은 좌우 ±60도, 틸트는 위아래 ±30도 까지만 (받침대가 부딪히지 않게)
PAN_LIMIT = 60.0
TILT_LIMIT = 30.0


def parse_look(text: str):
    """'30,10' → (30.0, 10.0) 처럼 바꿔요."""
    pan, tilt = text.split(',')
    return float(pan), float(tilt)


def look_at(buddy, pan_id, tilt_id, pan, tilt, seconds=0.6, color='cyan'):
    """팬·틸트를 함께 움직여 (pan, tilt) 쪽을 바라봐요. 범위를 넘으면 잘라요."""
    pan = max(-PAN_LIMIT, min(PAN_LIMIT, pan))
    tilt = max(-TILT_LIMIT, min(TILT_LIMIT, tilt))
    # 두 서보가 같은 시간 동안 움직이니까 대각선으로 '스윽' 바라봐요
    go(buddy, {pan_id: pan, tilt_id: tilt}, seconds, limit=PAN_LIMIT,
       colors={pan_id: color, tilt_id: color})
    return pan, tilt


def raster_points(rows, cols):
    """래스터 스캔할 (팬, 틸트) 점들을 만들어요. 짝수 줄은 오른쪽으로, 홀수 줄은 왼쪽으로."""
    points = []
    for row in range(rows):
        # 위(+틸트)에서 아래(-틸트)로 한 줄씩 내려와요
        tilt = TILT_LIMIT - row * (2 * TILT_LIMIT) / max(1, rows - 1)
        pans = [-PAN_LIMIT + col * (2 * PAN_LIMIT) / max(1, cols - 1) for col in range(cols)]
        if row % 2 == 1:
            pans.reverse()        # 지그재그: 돌아올 때는 거꾸로
        points += [(pan, tilt) for pan in pans]
    return points


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=[1, 2])
    parser.add_argument('--rows', type=int, default=3, help='스캔할 줄 수 (기본 3)')
    parser.add_argument('--cols', type=int, default=4, help='한 줄에 멈추는 점 수 (기본 4)')
    parser.add_argument('--seconds', type=float, default=0.5, help='점 하나로 움직이는 시간 (초)')
    parser.add_argument('--look', type=parse_look, nargs='*', default=[(30, 15), (-45, -10), (0, 0)],
                        help='바라볼 곳들 "팬,틸트" (예: --look 30,10 -20,-5)')
    args = parse_args(parser, argv, min_ids=2, max_ids=2)

    pan_id, tilt_id = args.ids
    buddy = open_buddy(args)
    try:
        print('1) 가운데 보기')
        look_at(buddy, pan_id, tilt_id, 0, 0, seconds=1.0, color='green')

        print(f'2) 래스터 스캔: {args.rows}줄 × {args.cols}점')
        for number, (pan, tilt) in enumerate(raster_points(args.rows, args.cols), start=1):
            look_at(buddy, pan_id, tilt_id, pan, tilt, seconds=args.seconds, color='blue')
            # 진짜 카메라가 있다면 여기서 사진을 찍으면 돼요 📸
            print(f'   {number:2d}번째 점: 팬 {pan:+5.1f}도, 틸트 {tilt:+5.1f}도 '
                  f'→ 실제 팬 {buddy.angle(pan_id)}도, 틸트 {buddy.angle(tilt_id)}도')

        print('3) 바라보기')
        for pan, tilt in args.look:
            real = look_at(buddy, pan_id, tilt_id, pan, tilt, seconds=0.8, color='pink')
            note = '' if real == (pan, tilt) else ' (안전 범위로 잘랐어요)'
            print(f'   👀 팬 {real[0]:+.0f}도, 틸트 {real[1]:+.0f}도 바라보기{note}')

        look_at(buddy, pan_id, tilt_id, 0, 0, seconds=1.0, color='green')
        print('🏁 끝! 가운데로 돌아왔어요.')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        buddy.relax()     # 항상 마지막에 힘 빼기
        buddy.close()


if __name__ == '__main__':
    main()
