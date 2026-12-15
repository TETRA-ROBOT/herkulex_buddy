"""[7축] 마스터-슬레이브 팔: 손으로 움직인 팔을 다른 팔이 그대로 따라 해요 🤝

두 팔을 씁니다.
  - 마스터 팔: 힘을 빼요(토크 OFF). 사람이 손으로 자세를 만들어요.
  - 슬레이브 팔: 마스터의 각도를 계속 읽어서 그대로 따라가요.

연결 방법 두 가지
  A) 한 체인에 두 번호 묶음:  마스터 1~7번, 슬레이브 11~17번 (기본값)
       python3 dof07_master_slave.py --port /dev/ttyUSB0 --ids 1-7 --slave-ids 11-17
  B) 체인(포트) 두 개:  마스터는 --port, 슬레이브는 --slave-port (번호는 같아도 돼요)
       python3 dof07_master_slave.py --port /dev/ttyUSB0 --slave-port /dev/ttyUSB1
       python3 dof07_master_slave.py --port sim --slave-port sim2     # 가상 체인 두 개

가상 서보에서는 '가상 손'이 마스터 팔을 천천히 흔들어 줘요.

    python3 dof07_master_slave.py                     # 가상 서보 (기본, 10초 동안)
    python3 dof07_master_slave.py --duration 0        # Ctrl+C 를 누를 때까지 계속

⚠️ 안전 수칙
  - 슬레이브 팔은 마스터를 '바로' 따라와요. 슬레이브 팔 주변을 꼭 비워 두세요!
  - 시작할 때 슬레이브가 마스터 자세로 천천히(2초) 이동해요. 그동안 마스터를 잡고 기다리세요.
  - 두 팔 모양(관절 방향)이 같아야 해요. 다르면 MIRROR 표로 방향을 바꿔 주세요.
  - 서보 전원은 정격 전압으로. 처음엔 가상 서보로 연습하세요.
"""

import math

from example_kit import clamp, go, hand_turn, is_sim, make_parser, open_buddy, parse_args, parse_ids

SAFE_LIMIT = 120.0   # 슬레이브가 갈 수 있는 가장 큰 각도 (±)
# 관절 방향: 슬레이브 서보가 거꾸로 달렸으면 그 관절을 -1 로 바꿔요 (7개)
MIRROR = [1, 1, 1, 1, 1, 1, 1]


def read_master(master, ids):
    """마스터 팔의 각도들을 읽어요. 대답이 없는 서보는 빼요."""
    angles = {}
    for sid in ids:
        angle = master.angle(sid)
        if angle is not None:
            angles[sid] = angle
    return angles


def to_slave(master_angles, master_ids, slave_ids):
    """마스터 번호 → 슬레이브 번호로 바꾸고, 방향(MIRROR)과 안전 범위를 적용해요."""
    targets = {}
    for joint, (m_id, s_id) in enumerate(zip(master_ids, slave_ids)):
        if m_id in master_angles:
            sign = MIRROR[joint % len(MIRROR)]
            targets[s_id] = clamp(sign * master_angles[m_id], -SAFE_LIMIT, SAFE_LIMIT)
    return targets


def virtual_hand(master, ids, t):
    """가상 서보 전용: 사람 손 대신 마스터 관절을 사인파로 천천히 돌려요."""
    for joint, sid in enumerate(ids):
        hand_turn(master, sid, 40 * math.sin(2 * math.pi * t / 4.0 + joint * 0.7))


def main(argv=None) -> None:
    parser = make_parser(__doc__, default_ids=list(range(1, 8)))
    parser.add_argument('--slave-port', default=None,
                        help='슬레이브 팔의 포트. 안 주면 마스터와 같은 체인 (예: sim2, /dev/ttyUSB1)')
    parser.add_argument('--slave-ids', type=parse_ids, default=None,
                        help='슬레이브 번호. 기본: 같은 체인이면 마스터 번호+10, 다른 체인이면 같은 번호')
    parser.add_argument('--slave-baud', type=int, default=None, help='슬레이브 체인 속도 (기본 --baud 와 같게)')
    parser.add_argument('--period', type=float, default=0.03, help='몇 초마다 읽고 보낼까요 (기본 0.03초)')
    parser.add_argument('--duration', type=float, default=10.0, help='몇 초 동안 따라 할까요 (0 = 계속)')
    args = parse_args(parser, argv, min_ids=1, max_ids=7)

    same_chain = args.slave_port is None or args.slave_port == args.port
    slave_ids = args.slave_ids or ([sid + 10 for sid in args.ids] if same_chain else list(args.ids))
    if len(slave_ids) != len(args.ids):
        parser.error(f'마스터({len(args.ids)}개)와 슬레이브({len(slave_ids)}개) 서보 개수가 같아야 해요.')
    if same_chain and set(slave_ids) & set(args.ids):
        parser.error('같은 체인에서는 마스터와 슬레이브 번호가 겹치면 안 돼요. --slave-ids 를 바꿔 주세요.')
    period = max(0.01, args.period)

    # 같은 체인이면 Buddy 하나, 다른 체인이면 Buddy 두 개
    if same_chain:
        master = slave = open_buddy(args, ids=list(args.ids) + slave_ids)
    else:
        master = open_buddy(args)
        try:
            slave = open_buddy(args, port=args.slave_port, ids=slave_ids, baud=args.slave_baud)
        except BaseException:
            master.close()
            raise
    print(f'🧑 마스터 {args.ids} → 🤖 슬레이브 {slave_ids}'
          f' ({"한 체인" if same_chain else f"{args.port} → {args.slave_port}"})')
    clock = args.clock
    try:
        for sid in args.ids:
            master.relax(sid)            # 마스터: 힘 빼기 → 손으로 움직여요
            master.color(sid, 'yellow')  # 노란 불 = 손으로 움직이는 팔
        for sid in slave_ids:            # 초록 불 = 따라 하는 팔
            slave.color(sid, 'green')

        # 처음 한 번: 슬레이브를 마스터 자세로 천천히 데려가요 (갑자기 휙 움직이면 위험!)
        start = read_master(master, args.ids)
        go(slave, to_slave(start, args.ids, slave_ids), 2.0, limit=SAFE_LIMIT)
        print('▶️  따라 하기 시작! (Ctrl+C 로 멈춰요)')

        t0 = clock()
        loops = 0
        while args.duration <= 0 or clock() - t0 < args.duration:
            if is_sim(args.port):
                virtual_hand(master, args.ids, clock() - t0)
            angles = read_master(master, args.ids)
            # 서보마다 따로 보내지 않고 move_many 로 한 번에! 짧은 시간(period×3)으로 부드럽게
            slave.move_many(to_slave(angles, args.ids, slave_ids), period * 3)
            loops += 1
            if loops % max(1, int(1.0 / period)) == 0:      # 1초에 한 번쯤 화면에 보여줘요
                pretty = ' '.join(f'{angles.get(sid, 0):+5.0f}' for sid in args.ids)
                print(f'   {clock() - t0:5.1f}초  마스터 [{pretty}]')
            slave.wait(period)

        # 마지막에 비교: 슬레이브가 잘 따라왔나요?
        slave.wait(period * 3 + 0.1)
        final = read_master(master, args.ids)
        error = 0.0
        for target_id, angle in to_slave(final, args.ids, slave_ids).items():
            now = slave.angle(target_id)
            if now is not None:
                error = max(error, abs(now - angle))
        print(f'🏁 끝! {loops}번 따라 했어요. 마지막 최대 차이 {error:.1f}도')
    except KeyboardInterrupt:
        print('\n✋ Ctrl+C: 멈출게요.')
    finally:
        master.relax()
        master.close()
        if slave is not master:
            slave.relax()
            slave.close()


if __name__ == '__main__':
    main()
