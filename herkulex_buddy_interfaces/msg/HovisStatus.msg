# HOVIS 로봇(Lite·Fighter) 한 대의 지금 상태. /hovis/status 로 1초에 5번 나와요.
builtin_interfaces/Time stamp
string robot            # lite 또는 fighter
string name             # 보여 줄 이름 (예: "HOVIS Lite")
bool connected          # 제어기(DRC-005T)가 대답하나요?
bool simulated          # 가상 로봇(port: sim)인가요?
string mode             # idle(쉬는 중) | walking(걷는 중) | motion(모션 실행 중)
string walk             # 지금 걷기: forward, backward, turn_left, turn_right, side_left, side_right
int16 playing_motion    # 제어기가 실행 중인 모션 번호 (-1 이면 없음)
bool mapping            # 지도 그리는 중인가요? (SLAM 실행 중)
bool torque             # 힘주고 있나요?
float32 battery_voltage # 배터리 전압 (V, 서보들이 잰 값의 가운데 값, 모르면 0)
int8 battery_percent    # 배터리 % (모르면 -1)
string pose_frame       # 아래 자리가 어느 기준인지: map(지도) 또는 odom(걸은 만큼 센 값)
float64 x               # m
float64 y               # m
float64 yaw             # 라디안 (왼쪽으로 돌면 +)
uint32 steps            # 지금까지 실행한 걷기 모션 수
string[] maps           # 저장한 지도 이름
bool navigating         # 길찾기(nav2)가 켜져 있나요?
string nav_map          # 길찾기에 쓰는 지도 이름 (지도 그리는 중이면 빈 값)
string goal_state       # 목표점: "" | moving | reached | failed | canceled | rejected
float64 goal_x
float64 goal_y
float64 goal_yaw
float32 goal_distance   # 남은 거리 (m, 모르면 -1)
bool calibrating        # 걸음 보정 중인가요?
float32 measured_seconds  # 걸음 보정에서 잰 모션 한 번의 시간 (모르면 0)
WalkSetting[] walks     # 지금 걷기 모션 설정
string message          # 마지막으로 한 말
BuddyState[] servos     # 서보마다 각도, 전압, 온도, 아픈 곳
