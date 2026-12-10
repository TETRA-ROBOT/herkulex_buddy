"""미션 4: 손으로 가르치기 🖐️ (진짜 서보에서 해 보세요)

1. 서보가 힘을 빼면 손으로 자세를 만들고 Enter 를 눌러요.
2. 다 만들었으면 q 를 누르면, 서보가 배운 동작을 따라 해요!
3. 동작은 my_motion.json 으로 저장돼요 (Playground 앱에서도 열 수 있어요).
"""

import sys

from herkulex_buddy import Buddy
from herkulex_buddy.motions import play_motion, save_motion, validate_motion

buddy = Buddy(sys.argv[1] if len(sys.argv) > 1 else 'sim')
buddy.relax()
buddy.color(None, 'yellow')
print('😴 힘을 뺐어요. 손으로 자세를 만들고 Enter! (끝내려면 q + Enter)')

frames = []
while input(f'📸 {len(frames) + 1}번째 자세 > ').strip().lower() != 'q':
    angles = {str(sid): buddy.angle(sid) for sid in buddy.ids}
    frames.append({'seconds': 0.8, 'angles': angles})
    print('   찰칵!', angles)

if frames:
    motion = {'name': 'my motion', 'emoji': '🖐️', 'frames': frames}
    save_motion(motion, 'my_motion.json')
    print('💾 my_motion.json 에 저장했어요. 이제 따라 해 볼게요!')
    buddy.strong()
    play_motion(buddy, validate_motion(motion))
buddy.close()
