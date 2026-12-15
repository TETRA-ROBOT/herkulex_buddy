"""[3축] 2관절 팔 + 집게: 열고 닫기, 물건 집어서 옮기기 🦾

서보 3개를 씁니다 (기본 번호 1, 2, 3).
  - 어깨 (첫 번째 번호): 팔 전체를 위아래로
  - 팔꿈치 (두 번째 번호): 팔 끝을 굽혔다 폈다
  - 집게 (세 번째 번호): 열기(+) / 닫기(-)

자세(각도 묶음)에 이름을 붙여 두고, 이름 순서대로 움직이면 '집어서 옮기기'가 돼요.

    python3 dof03_gripper_arm.py                                # 가상 서보 (기본)
    python3 dof03_gripper_arm.py --port /dev/ttyUSB0 --ids 1,2,3
    python3 dof03_gripper_arm.py --times 2 --seconds 1.2

⚠️ 안전 수칙
  - 집게 사이에 손가락을 넣지 마세요! 집게는 생각보다 힘이 세요.
  - 팔이 휘두르는 범위(팔 길이만큼 둥글게)를 비워 두세요.
  - 집게로 너무 단단한 물건을 꽉 오래 잡으면 서보가 뜨거워져요 (과부하).
    CLOSE 각도를 물건 크기에 맞게 조금씩 바꿔 보세요.
  - 서보 전원은 정격 전압으로. 처음엔 가상 서보(--port sim)로 연습하세요.
"""

from example_kit import go, make_parser, open_buddy, parse_args

# 관절마다 안전 범위 (최소, 최대). 내 로봇 모양에 맞게 고쳐 쓰세요.
LIMITS = {
    'shoulder': (-60.0, 60.0),
    'elbow': (-90.0, 90.0),
    'gripper': (-30.0, 40.0),
}
OPEN = 40.0      # 집게를 벌린 각도
CLOSE = -10.0    # 집게를 오므린 각도 (물건을 잡았을 때). 너무 작게 하면 꽉 끼어요!

# 이름 붙인 자세: (어깨, 팔꿈치) 각도
POSES = {
    'home':        (0, 0),       # 차렷
    'above_pick':  (30, -40),    # 집을 물건 위
    'down_pick':   (45, -70),    # 물건 높이로 내려가기
    'above_place': (-30, -40),   # 놓을 곳 위
    'down_place':  (-45, -70),   # 놓을 곳 높이로 내려가기
}

# 집어서 옮기기 순서: (설명, 자세 이름, 집게 각도)
PICK_AND_PLACE = [
    ('집게 벌리기',         'home',        OPEN),
    ('물건 위로 가기',      'above_pick',  OPEN),
    ('내려가기',            'down_pick',   OPEN),
    ('집게 닫기 (잡기!)',   'down_pick',   CLOSE),
    ('들어 올리기',         'above_pick',  CLOSE),
    ('놓을 곳 위로 가기',   'above_place', CLOSE),
    ('내려가기',            'down_place',  CLOSE),
    ('집게 벌리기 (놓기!)', 'down_place',  OPEN),
    ('올라오기',            'above_place', OPEN),
    ('차렷',                'home',        0),
]


def safe(joint: str, angle: float) -> float:
    """관절의 안전 범위 안으로 각도를 잘라요."""
    low, high = LIMITS[joint]
    return max(low, min(high, float(angle)))


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=[1, 2, 3])
    parser.add_argument('--times', type=int, default=1, help='집어서 옮기기를 몇 번 할까요')
    parser.add_argument('--seconds', type=float, default=1.0, help='한 단계에 걸리는 시간 (초)')
    args = parse_args(parser, argv, min_ids=3, max_ids=3)

    shoulder, elbow, gripper = args.ids
    buddy = open_buddy(args)
    try:
        # 1) 집게만 열고 닫아 보기
        print('1) 집게 연습: 열기 → 닫기 → 열기')
        for name, angle, color in [('열기', OPEN, 'green'), ('닫기', CLOSE, 'red'), ('열기', OPEN, 'green')]:
            go(buddy, {gripper: safe('gripper', angle)}, 0.6, colors={gripper: color})
            print(f'   ✋ {name}: 집게 {buddy.angle(gripper)}도')

        # 2) 자세 표를 따라 집어서 옮기기
        for round_number in range(1, args.times + 1):
            print(f'2) 집어서 옮기기 {round_number}번째')
            for step, (text, pose, grip) in enumerate(PICK_AND_PLACE, start=1):
                shoulder_angle, elbow_angle = POSES[pose]
                angles = {
                    shoulder: safe('shoulder', shoulder_angle),
                    elbow: safe('elbow', elbow_angle),
                    gripper: safe('gripper', grip),
                }
                # 잡고 있는 동안은 빨간 불, 아니면 파란 불
                color = 'red' if grip == CLOSE else 'blue'
                go(buddy, angles, args.seconds, limit=150, colors={sid: color for sid in angles})
                print(f'   {step:2d}. {text:12s} 어깨 {angles[shoulder]:+4.0f}도, '
                      f'팔꿈치 {angles[elbow]:+4.0f}도, 집게 {angles[gripper]:+4.0f}도')

        # 3) 집게 상태 확인: 힘(effort)이 크면 무언가를 꽉 잡고 있다는 뜻이에요
        s = buddy.state(gripper)
        print(f'🏁 끝! 집게 {s.angle}도, 힘 {s.effort}, 온도 {s.heat_percent}%, 기분 {s.mood}')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        buddy.relax()     # 항상 마지막에 힘 빼기 (팔이 아래로 처질 수 있으니 손으로 받쳐 주세요)
        buddy.close()


if __name__ == '__main__':
    main()
