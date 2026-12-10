"""미션 3: 나만의 춤 만들기 💃

자세(각도)를 목록으로 적고 차례대로 움직여요.
"""

import sys

from herkulex_buddy import Buddy

buddy = Buddy(sys.argv[1] if len(sys.argv) > 1 else 'sim')
ids = buddy.ids

# 자세 목록: (각도, 걸리는 시간)
my_dance = [(30, 0.5), (-30, 0.5), (60, 0.3), (-60, 0.3), (0, 1.0)]

for angle, seconds in my_dance:
    # 짝수 번째 서보는 반대로 움직이면 더 신나요!
    poses = {sid: angle if i % 2 == 0 else -angle for i, sid in enumerate(ids)}
    buddy.move_many(poses, seconds)
    buddy.wait(seconds + 0.1)

# 기본 동작도 있어요: wave, nod, dance, wiggle, rainbow
buddy.play('dance')
buddy.close()
