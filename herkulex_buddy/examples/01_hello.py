"""미션 1: 서보에게 인사하기 👋  (ROS 없이 파이썬만으로!)

    python3 01_hello.py            # 가상 서보
    python3 01_hello.py /dev/ttyUSB0
"""

import sys

from herkulex_buddy import Buddy

port = sys.argv[1] if len(sys.argv) > 1 else 'sim'
buddy = Buddy(port)
print('찾은 서보:', buddy.ids)

first = buddy.ids[0]
buddy.color(first, 'green')      # 초록 불 켜기
buddy.move(first, 45)            # 45도로 돌리기 (1초 동안)
buddy.wait(1.2)
buddy.move(first, -45, seconds=0.5)  # 이번엔 빠르게!
buddy.wait(0.7)
buddy.move(first, 0)
buddy.wait(1.2)

state = buddy.state(first)
print(f'지금 각도: {state.angle}도, 기분: {state.mood}')
# 🧪 해보기: 각도를 90 으로 바꾸면? seconds 를 2 로 바꾸면?
buddy.close()
