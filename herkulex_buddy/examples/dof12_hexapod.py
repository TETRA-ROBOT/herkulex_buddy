"""[12축] 여섯 발 로봇: 삼각(tripod) 걸음 🐜

다리 6개 × 서보 2개(엉덩이, 무릎) = 12개 (기본 1~12번).
   1, 2 = 왼쪽 앞(L1)     7, 8 = 오른쪽 앞(R1)
   3, 4 = 왼쪽 가운데(L2)  9,10 = 오른쪽 가운데(R2)
   5, 6 = 왼쪽 뒤(L3)    11,12 = 오른쪽 뒤(R3)
  (각 다리의 앞 번호가 엉덩이, 뒤 번호가 무릎)

삼각 걸음: 다리 3개씩 '삼각형' 두 묶음으로 나눠 번갈아 걸어요.
  A 묶음 = L1 + R2 + L3,  B 묶음 = R1 + L2 + R3
  언제나 다리 3개가 바닥에 삼각형으로 서 있어서 넘어지지 않아요. 개미랑 같은 걸음이에요!

    python3 dof12_hexapod.py                               # 가상 서보 (기본)
    python3 dof12_hexapod.py --port /dev/ttyUSB0 --ids 1-12
    python3 dof12_hexapod.py --steps 6 --direction right   # 오른쪽으로 돌기

⚠️ 안전 수칙
  - 처음에는 로봇을 상자 위에 올려서 다리가 허공에서 움직이게 해 보세요.
  - 다리 사이에 손가락을 넣지 마세요. 걷는 길에 떨어질 곳(책상 끝)이 없게!
  - 서보 12개는 전류를 아주 많이 써요. 충분한 배터리·어댑터를 쓰세요.
  - 끝나면 힘을 빼서(relax) 로봇이 주저앉아요. 미리 받쳐 주세요.
"""

from example_kit import go, make_parser, open_buddy, parse_args

LIMIT = 45.0   # 다리 서보의 안전 범위 (±도)

LEGS = ['L1', 'L2', 'L3', 'R1', 'R2', 'R3']   # --ids 순서대로 (엉덩이, 무릎) 두 개씩
TRIPOD_A = {'L1', 'R2', 'L3'}                 # 삼각형 A (나머지는 B)

# 오른쪽 다리 서보는 거울처럼 반대로 달려 있어서 각도 부호가 반대예요.
MOUNT = {'L': +1, 'R': -1}

# 방향별로 왼쪽/오른쪽 다리가 미는 방향: 같은 방향이면 직진, 반대면 제자리 돌기
DIRECTIONS = {
    'forward':  (+1, +1),
    'backward': (-1, -1),
    'left':     (-1, +1),
    'right':    (+1, -1),
}

STAND = (0, 0)   # 서 있기 (엉덩이, 무릎)
REST = (0, 40)   # 배를 바닥에 대고 쉬기

# 걸음 표 (삼각 걸음 한 걸음 = 4칸): ((A 엉덩이, A 무릎), (B 엉덩이, B 무릎))
#   엉덩이 + = 다리를 앞으로,  무릎 + = 다리를 들기
TRIPOD = [
    ((+15, 25), (-15, 0)),   # A: 들고 앞으로  / B: 바닥을 뒤로 밀기
    ((+15, 0),  (-15, 0)),   # A: 내려놓기
    ((-15, 0),  (+15, 25)),  # A: 바닥을 뒤로 밀기 / B: 들고 앞으로
    ((-15, 0),  (+15, 0)),   # B: 내려놓기
]


def leg_ids(ids):
    """[1..12] → {'L1': (1, 2), 'L2': (3, 4), ...}"""
    return {leg: (ids[2 * i], ids[2 * i + 1]) for i, leg in enumerate(LEGS)}


def frame_angles(legs, pose_a, pose_b, direction):
    """걸음 표 한 칸 → {서보 번호: 각도}. 묶음, 방향, 좌우 거울을 모두 계산해요."""
    left_dir, right_dir = DIRECTIONS[direction]
    angles = {}
    for leg, (hip, knee) in legs.items():
        hip_angle, knee_angle = pose_a if leg in TRIPOD_A else pose_b
        side = leg[0]                       # 'L' 또는 'R'
        walk = left_dir if side == 'L' else right_dir
        angles[hip] = MOUNT[side] * walk * hip_angle
        angles[knee] = MOUNT[side] * knee_angle
    return angles


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=list(range(1, 13)))
    parser.add_argument('--steps', type=int, default=3, help='몇 걸음 걸을까요 (기본 3)')
    parser.add_argument('--seconds', type=float, default=0.3, help='걸음 표 한 칸의 시간 (초)')
    parser.add_argument('--direction', choices=sorted(DIRECTIONS), default='forward', help='방향')
    args = parse_args(parser, argv, min_ids=12, max_ids=12)

    legs = leg_ids(args.ids)
    buddy = open_buddy(args)
    try:
        print('🐜 일어나기')
        go(buddy, frame_angles(legs, REST, REST, 'forward'), 1.0, limit=LIMIT)
        go(buddy, frame_angles(legs, STAND, STAND, 'forward'), 1.5, limit=LIMIT,
           colors={sid: 'green' for sid in args.ids})

        for step in range(1, args.steps + 1):
            for pose_a, pose_b in TRIPOD:
                # 삼각형 A 는 파란 불, B 는 분홍 불 → 어느 다리가 한 묶음인지 보여요
                colors = {}
                for leg, (hip, knee) in legs.items():
                    colors[hip] = colors[knee] = 'blue' if leg in TRIPOD_A else 'pink'
                go(buddy, frame_angles(legs, pose_a, pose_b, args.direction),
                   args.seconds, limit=LIMIT, colors=colors)
            print(f'   👣 {step}걸음 ({args.direction})')

        print('🐜 쉬기')
        go(buddy, frame_angles(legs, STAND, STAND, 'forward'), 0.8, limit=LIMIT)
        go(buddy, frame_angles(legs, REST, REST, 'forward'), 1.2, limit=LIMIT,
           colors={sid: 'yellow' for sid in args.ids})
        print('🏁 끝!')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        buddy.relax()     # 항상 마지막에 힘 빼기 (로봇을 받쳐 주세요)
        buddy.close()


if __name__ == '__main__':
    main()
