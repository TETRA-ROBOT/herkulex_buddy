"""[2축 바퀴] 바퀴 모드(계속 돌기)로 두 바퀴 자동차 운전하기 🚗

서보 2개를 바퀴로 씁니다 (기본 1번 = 왼쪽 바퀴, 2번 = 오른쪽 바퀴).
buddy.spin(번호, 속도) 를 쓰면 서보가 각도에서 멈추지 않고 바퀴처럼 계속 돌아요.
  속도: -1023 ~ 1023 (+ 와 - 는 도는 방향, 0 은 멈춤)

두 바퀴의 속도를 다르게 하면 방향을 바꿀 수 있어요 (차동 구동).
  같은 속도로 앞으로 → 직진,  한쪽만 느리게 → 커브,  서로 반대로 → 제자리 돌기

    python3 dof02_wheels.py                               # 가상 서보 (기본)
    python3 dof02_wheels.py --port /dev/ttyUSB0 --ids 1,2
    python3 dof02_wheels.py --speed 200 --seconds 1.5

⚠️ 안전 수칙
  - 바퀴 모드는 '끝없이' 돌아요! 팔·관절처럼 돌 수 있는 각도가 정해진 기구에 달린 서보에는
    절대 쓰지 마세요. 바퀴나 아무것도 안 달린 서보에만 쓰세요.
  - 처음에는 자동차를 상자 위에 올려서 바퀴가 허공에서 돌게 해 보세요.
  - 책상 위라면 떨어지지 않게 지켜봐 주세요. 서보 전원은 정격 전압으로.
"""

from example_kit import make_parser, open_buddy, parse_args

MAX_SPEED = 600    # 이 예제가 허용하는 가장 빠른 속도 (안전하게 1023 보다 작게)

# 오른쪽 바퀴 서보는 반대 방향으로 달려 있어서 같은 '앞으로' 도 부호가 반대예요.
RIGHT_MOUNT = -1

# 운전 순서: (설명, 왼쪽 바퀴 배율, 오른쪽 바퀴 배율, LED 색)
DRIVE = [
    ('앞으로',        1.0,  1.0, 'green'),
    ('왼쪽으로 커브',  0.4,  1.0, 'yellow'),
    ('오른쪽으로 커브', 1.0,  0.4, 'yellow'),
    ('제자리 돌기',    1.0, -1.0, 'pink'),
    ('뒤로',         -1.0, -1.0, 'red'),
]


def drive(buddy, left_id, right_id, left, right, color):
    """왼쪽/오른쪽 바퀴 속도를 정해요. 너무 빠르면 MAX_SPEED 로 잘라요."""
    left = int(max(-MAX_SPEED, min(MAX_SPEED, left)))
    right = int(max(-MAX_SPEED, min(MAX_SPEED, right)))
    buddy.color(left_id, color)
    buddy.color(right_id, color)
    buddy.spin(left_id, left)
    buddy.spin(right_id, RIGHT_MOUNT * right)
    return left, right


def brake(buddy, left_id, right_id):
    """멈추기: 지금 각도를 읽어 그 자리에 세우고(위치 모드),
    혹시 각도를 못 읽은 바퀴가 있어도 멈추도록 속도 0 도 한 번 더 보내요."""
    buddy.stop()
    buddy.spin(left_id, 0)
    buddy.spin(right_id, 0)


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=[1, 2])
    parser.add_argument('--speed', type=int, default=300, help=f'기본 속도 (최대 {MAX_SPEED})')
    parser.add_argument('--seconds', type=float, default=1.0, help='동작 하나를 몇 초 동안 할까요')
    args = parse_args(parser, argv, min_ids=2, max_ids=2)

    left_id, right_id = args.ids
    buddy = open_buddy(args)
    try:
        for text, left_rate, right_rate, color in DRIVE:
            left, right = drive(buddy, left_id, right_id,
                                args.speed * left_rate, args.speed * right_rate, color)
            buddy.wait(args.seconds)
            s = buddy.state(left_id)
            print(f'🚗 {text}: 왼쪽 {left:+4d}, 오른쪽 {right:+4d} '
                  f'| 왼쪽 바퀴 지금 {s.angle:+6.1f}도, 힘 {s.effort}')
            brake(buddy, left_id, right_id)
            buddy.wait(0.3)
        print('🏁 끝! 바퀴를 멈췄어요.')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        try:
            brake(buddy, left_id, right_id)   # 무슨 일이 있어도 먼저 바퀴를 멈추고
        finally:
            buddy.relax()              # 힘을 빼요
            buddy.close()


if __name__ == '__main__':
    main()
