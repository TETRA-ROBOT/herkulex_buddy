# 걷기 모션 하나의 설정 (HOVIS Studio 에서 보정해요)
string walk       # forward, backward, turn_left, turn_right, side_left, side_right
int16 motion      # 로봇에 저장된 모션 번호 (-1 이면 안 써요)
float32 dx        # 한 번에 앞(+)/뒤(-)로 가는 거리 (m)
float32 dy        # 한 번에 왼쪽(+)/오른쪽(-)으로 가는 거리 (m)
float32 turn      # 한 번에 왼쪽(+)/오른쪽(-)으로 도는 각도 (도)
float32 seconds   # 한 번에 걸리는 시간 (초)
