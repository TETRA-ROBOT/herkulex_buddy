"""미션 2: 무지개 신호등 🌈

모든 서보의 LED 를 차례로 바꿔요. for 반복문을 배워 봐요!
"""

import sys

from herkulex_buddy import Buddy

buddy = Buddy(sys.argv[1] if len(sys.argv) > 1 else 'sim')

colors = ['red', 'yellow', 'green', 'cyan', 'blue', 'pink', 'white']
for round_number in range(2):          # 두 바퀴 반복
    for color in colors:
        print(f'{round_number + 1}바퀴: {color}')
        buddy.color(None, color)        # None = 모든 서보
        buddy.wait(0.3)

buddy.color(None, 'off')
# 🧪 해보기: colors 목록 순서를 바꿔서 나만의 신호등을 만들어 봐요.
buddy.close()
