"""[4~6축] 로봇 팔: 자세 표를 따라 여러 서보를 '동시에' 움직이기 🤖

서보 4~6개를 씁니다 (기본 1~6번). 4개나 5개면 표의 앞쪽 열만 써요.
  관절 순서: 1 허리, 2 어깨, 3 팔꿈치, 4 손목 위아래, 5 손목 돌리기, 6 집게

동시에 움직이기 (동기화)
  buddy.move_many({1: 10, 2: 20, ...}, seconds) 는 모든 서보 명령을 편지(S_JOG 패킷)
  한 장에 담아 보내요. 모든 서보가 같은 시간(seconds) 동안 움직이니까
  조금 움직이는 관절은 천천히, 많이 움직이는 관절은 빨리 돌아서 '동시에 출발, 동시에 도착'해요.

    python3 dof06_arm.py                                    # 가상 서보 6개 (기본)
    python3 dof06_arm.py --ids 1-4                          # 4축 팔
    python3 dof06_arm.py --port /dev/ttyUSB0 --ids 1-6 --model 0602
    python3 dof06_arm.py --speed 0.5                        # 반 속도로 (시간이 2배)

⚠️ 안전 수칙
  - 팔이 닿는 범위(팔 길이 + 집게)를 모두 비워 두세요. 얼굴을 가까이 대지 마세요.
  - 큰 팔은 힘이 세요. 처음에는 --speed 0.5 로 천천히 돌려 보세요.
  - 마지막에 힘을 빼면(relax) 팔이 아래로 처져요. 손으로 받쳐 주세요.
  - 서보 전원은 정격 전압 + 충분한 전류(서보 개수만큼)로. 처음엔 가상 서보로 연습하세요.
"""

from example_kit import go, make_parser, open_buddy, parse_args

JOINTS = ['허리', '어깨', '팔꿈치', '손목↕', '손목⟳', '집게']

# 관절마다 안전 범위 (최소, 최대). 내 팔에 맞게 고쳐 쓰세요.
LIMITS = [(-90, 90), (-60, 60), (-90, 90), (-90, 90), (-90, 90), (-30, 40)]

# 자세 표: 이름 → 관절 각도 6개 (허리, 어깨, 팔꿈치, 손목↕, 손목⟳, 집게)
POSES = {
    'home':    (0,    0,   0,   0,   0,   0),
    'ready':   (0,   20, -40,  20,   0,  30),
    'left':    (60,  35, -60,  25,   0,  30),
    'grab':    (60,  45, -75,  30,   0, -10),
    'lift':    (60,  20, -40,  20,  45, -10),
    'right':   (-60, 35, -60,  25,   0, -10),
    'release': (-60, 35, -60,  25,   0,  30),
    'wave1':   (0,  -20,  60, -40, -45,  30),
    'wave2':   (0,  -20,  60,  40,  45,  30),
}

# 공연 순서: (자세 이름, 걸리는 시간(초), LED 색)
SEQUENCE = [
    ('ready',   1.5, 'green'),
    ('left',    1.2, 'blue'),
    ('grab',    0.8, 'red'),
    ('lift',    1.0, 'red'),
    ('right',   1.8, 'red'),
    ('release', 0.6, 'blue'),
    ('wave1',   1.2, 'pink'),
    ('wave2',   0.6, 'yellow'),
    ('wave1',   0.6, 'pink'),
    ('home',    1.5, 'green'),
]


def pose_angles(ids, name):
    """자세 이름 → {서보 번호: 각도}. 서보가 6개보다 적으면 앞쪽 관절만 써요."""
    angles = {}
    for joint, sid in enumerate(ids):
        low, high = LIMITS[joint]
        angles[sid] = max(low, min(high, POSES[name][joint]))   # 관절별 안전 범위
    return angles


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=[1, 2, 3, 4, 5, 6])
    parser.add_argument('--speed', type=float, default=1.0,
                        help='빠르기 배율 (0.25 ~ 1.5, 기본 1). 0.5 면 시간이 2배')
    parser.add_argument('--times', type=int, default=1, help='공연을 몇 번 할까요')
    args = parse_args(parser, argv, min_ids=4, max_ids=6)

    speed = max(0.25, min(1.5, args.speed))
    buddy = open_buddy(args)
    try:
        print(f'관절: {", ".join(f"{sid}번={JOINTS[i]}" for i, sid in enumerate(args.ids))}')
        # 처음엔 아주 천천히 home 으로 (지금 자세가 어디인지 모르니까요)
        go(buddy, pose_angles(args.ids, 'home'), 2.5, limit=150)

        for round_number in range(1, args.times + 1):
            print(f'🎬 {round_number}번째 공연')
            for name, seconds, color in SEQUENCE:
                angles = pose_angles(args.ids, name)
                go(buddy, angles, seconds / speed, limit=150,
                   colors={sid: color for sid in angles})
                # 정말 동시에 도착했는지 확인: 목표와 실제 각도의 가장 큰 차이
                error = 0.0
                for sid, angle in angles.items():
                    now = buddy.angle(sid)          # 대답이 없으면 None
                    if now is not None:
                        error = max(error, abs(now - angle))
                pretty = ' '.join(f'{a:+4.0f}' for a in angles.values())
                print(f'   {name:8s} [{pretty}]  {seconds / speed:.1f}초, 최대 오차 {error:.1f}도')

        print('🏁 끝!')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        buddy.relax()     # 항상 마지막에 힘 빼기 (팔을 손으로 받쳐 주세요)
        buddy.close()


if __name__ == '__main__':
    main()
