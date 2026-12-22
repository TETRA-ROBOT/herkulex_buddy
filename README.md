# 🤖 herkulex_buddy — 서보 친구들과 ROS2 시작하기

HerkuleX 스마트 서보를 **어린이와 처음 배우는 사람도 쉽고 재밌게** 움직이는 ROS2 (Jazzy) 패키지예요.

- 🎮 **가상 서보** — 서보가 없어도 똑같이 연습해요 (`port: sim`)
- 🗣️ **말로 명령하기** — `move 1 45`, `색 1 빨강`, `춤` 처럼 짧은 문장으로
- 😊 **기분과 쉬운 에러 설명** — `🥵 너무 뜨거워요! 잠깐 쉬게 해 주세요.`
- 🐍 **ROS 없이도** — `from herkulex_buddy import Buddy` 로 파이썬만으로 시작
- 💃 **동작 파일** — [HerkuleX 놀이터 앱](https://github.com/TETRA-ROBOT/herkulex-playground)에서 만든 춤을 그대로 재생
- 🩺 **서보 의사 선생님** — 서보가 대답을 안 할 때 포트·속도·번호를 자동으로 찾아줘요
- 🛰️ **HOVIS 관제** — HOVIS Lite·Fighter 를 걷게 하고, 라이다로 지도를 그리고, 지도에서 찍은 곳으로 걸어가요 ([HOVIS Studio](https://github.com/TETRA-ROBOT/hovis-studio) 와 함께, 아래 미션 9)

![HOVIS Studio 관제 탭에서 본 herkulex_buddy: 가상 HOVIS 가 그린 지도 위로 목표점까지 걸어가요](docs/images/studio-fleet-goal.png)

```
herkulex_buddy/                  ← 이 폴더를 워크스페이스 src/ 에 넣어요
├── herkulex_buddy_interfaces/   # 메시지·서비스 정의
└── herkulex_buddy/              # 파이썬 패키지 (노드, Buddy 클래스, 예제, 테스트)
```

## 준비하기

[릴리즈](https://github.com/TETRA-ROBOT/herkulex_buddy/releases/latest)에서 버전을 골라 받아요 (아래 `v0.2.0` 을 원하는 버전으로).

```bash
mkdir -p ~/buddy_ws/src && cd ~/buddy_ws/src
git clone --branch v0.2.0 https://github.com/TETRA-ROBOT/herkulex_buddy.git
cd ~/buddy_ws
rosdep install --from-paths src -y --ignore-src     # python3-serial 등
colcon build
source install/setup.bash
```

진짜 서보를 쓸 때는 시리얼 포트 권한이 필요해요 (처음 한 번, 어른이):
```bash
sudo usermod -aG dialout $USER     # 그 다음 로그아웃 → 다시 로그인
```

---

## 🐍 미션 0~4: 파이썬만으로 놀기 (ROS 몰라도 OK)

예제는 `herkulex_buddy/examples/` 에 있어요. 복사해서 마음대로 고쳐 보세요!

| 미션 | 파일 | 배우는 것 |
|---|---|---|
| 1. 서보에게 인사하기 👋 | `01_hello.py` | 함수 부르기, 숫자 바꿔 보기 |
| 2. 무지개 신호등 🌈 | `02_colors.py` | `for` 반복문, 목록 |
| 3. 나만의 춤 💃 | `03_dance.py` | 목록 안의 묶음, 짝수/홀수 |
| 4. 손으로 가르치기 🖐️ | `04_teach.py` | 입력 받기, 파일 저장 |

```bash
python3 src/herkulex_buddy/herkulex_buddy/examples/01_hello.py              # 가상 서보
python3 src/herkulex_buddy/herkulex_buddy/examples/01_hello.py /dev/ttyUSB0 # 진짜 서보
```

`Buddy` 가 할 수 있는 일:
```python
from herkulex_buddy import Buddy

buddy = Buddy('sim')            # 또는 Buddy('/dev/ttyUSB0'), 번호를 알면 Buddy(port, ids=[1, 2])
buddy.ids                       # 찾은 서보 번호 [1, 2, 3]
buddy.move(1, 45)               # 1번을 45도로 (1초 동안)
buddy.move(1, -30, seconds=0.5, color='red')
buddy.move_many({1: 30, 2: -30})   # 여러 개를 동시에
buddy.spin(1, 300)              # 바퀴처럼 계속 돌기 (-1023 ~ 1023), stop() 으로 멈춤
buddy.color(None, 'pink')       # None = 모두
buddy.relax()                   # 힘 빼기 → 손으로 돌릴 수 있어요
buddy.strong()                  # 힘주기
buddy.state(1)                  # 각도, 전압, 온도(%), 기분, 아픈 곳
buddy.play('dance')             # wave, nod, dance, wiggle, rainbow 또는 .json 파일
buddy.fix()                     # 에러 지우고 다시 힘주기
buddy.change_id(219, 1)         # 이름표(ID) 바꾸기
```

### 🧩 서보 개수별 예제 (1축 → 12축)

서보가 늘어나는 순서로 더 큰 로봇을 만들어 봐요. 모두 가상 서보가 기본이고, `--port` 로 진짜 서보를 써요.
자세한 표와 옵션은 [examples/README.md](herkulex_buddy/examples/README.md) 에 있어요.

| 파일 | 서보 | 하는 일 |
|---|---|---|
| `dof01_wave.py` | 1 | 손 흔들기 + LED, 위치·전압·온도 읽기 |
| `dof02_pantilt.py` · `dof02_wheels.py` | 2 | 팬-틸트 스캔과 바라보기 · 바퀴 모드 자동차 |
| `dof03_gripper_arm.py` | 3 | 2관절 팔 + 집게로 집어서 옮기기 |
| `dof06_arm.py` | 4~6 | 자세 표를 따라 동시에 움직이는 로봇 팔 |
| `dof07_master_slave.py` | 7+7 | 손으로 움직인 팔을 다른 팔이 따라 하기 |
| `dof08_quadruped.py` · `dof12_hexapod.py` | 8 · 12 | 네 발 트롯 · 여섯 발 삼각 걸음 |

```bash
python3 src/herkulex_buddy/herkulex_buddy/examples/dof02_pantilt.py                              # 가상 서보
python3 src/herkulex_buddy/herkulex_buddy/examples/dof02_pantilt.py --port /dev/ttyUSB0 --ids 1,2 # 진짜 서보
```

---

## 🤖 미션 5~8: ROS2 로 놀기

### 미션 5. 노드 켜기
```bash
ros2 launch herkulex_buddy buddy.launch.py                       # 가상 서보 3개
ros2 launch herkulex_buddy buddy.launch.py port:=/dev/ttyUSB0    # 진짜 서보
ros2 launch herkulex_buddy buddy.launch.py port:=/dev/ttyUSB0 ids:=1,2 lang:=en
```

### 미션 6. 말로 명령하기 🗣️
새 터미널에서 대답을 들어 보고:
```bash
ros2 topic echo /buddy/reply
```
또 다른 터미널에서 말해 보세요:
```bash
ros2 topic pub --once /buddy/say std_msgs/msg/String "{data: 'move 1 45'}"
ros2 topic pub --once /buddy/say std_msgs/msg/String "{data: '색 빨강'}"
ros2 topic pub --once /buddy/say std_msgs/msg/String "{data: '춤'}"
```

| 말 | 뜻 |
|---|---|
| `move 1 45` / `움직여 1 45` / `move 1 -30 2` | 1번을 45도로 (2초 동안) |
| `color 1 red` / `색 1 빨강` / `색 파랑` | LED 색 (번호를 빼면 모두) |
| `relax` / `쉬어` · `strong` / `힘줘` | 힘 빼기 · 힘주기 |
| `spin 1 300` / `돌아 1 300` | 바퀴 모드 |
| `stop` / `멈춰` / `얼음` · `center` / `가운데` / `차렷` | 멈추기 · 가운데로 |
| `wave` `nod` `dance` `wiggle` `rainbow` / `인사` `끄덕` `춤` `꿈틀` `무지개` | 기본 동작 |
| `play 나의_춤` | 동작 파일 재생 (`~/buddy_motions/나의_춤.json`) |
| `fix` / `고쳐` · `find` / `찾아` · `help` / `도움` | 에러 지우기 · 서보 찾기 · 도움말 |

모르는 말을 하면 노드가 쓸 수 있는 말을 알려줘요 🤔

### 미션 7. 시몬 가라사대 (나의 첫 ROS 노드)
```bash
ros2 run herkulex_buddy simon_says
```
`herkulex_buddy/ros_examples/simon_says.py` 의 `COMMANDS` 목록만 바꾸면 나만의 공연이 돼요.

### 미션 8. 따라쟁이 (듣고 → 말하기)
1번 서보를 손으로 돌리면 2번이 따라 해요. `mirror:=true` 면 거울처럼 반대로!
```bash
ros2 run herkulex_buddy follow_me --ros-args -p leader:=1 -p follower:=2 -p mirror:=true
```

### 미션 9. HOVIS 로봇 관제 🛰️ (걷기 · 지도 그리기 · 길찾기 · 보정 · 상태 보기)
HOVIS Lite·Fighter(DRC-005T)를 ROS 2 로 걷게 하고, 라이다로 방 지도를 그려요.
[HOVIS Studio](https://github.com/TETRA-ROBOT/hovis-studio) 의 **🛰️ 관제** 탭에서 여러 대를 함께 보고 조종해요.

```mermaid
flowchart LR
  studio["💻 HOVIS Studio<br/>🛰️ 관제 탭"] -- "Wi-Fi · rosbridge 9090" --> node
  subgraph pc["🤖 로봇 컴퓨터 (Ubuntu 24.04 + ROS 2 Jazzy)"]
    node["hovis_node"]
    lidar["라이다 드라이버<br/>/scan"] --> slam["slam_toolbox<br/>지도 그리기"]
    slam --> nav["nav2<br/>길찾기"]
    nav -- "/cmd_vel" --> node
    node -- "/odom · TF" --> slam
  end
  node -- "USB" --> drc["DRC-005T 제어기"] --> servo["HerkuleX 서보<br/>(걷기 모션 실행)"]
```

![HOVIS Studio 에서 본 지도 그리기: 가상 HOVIS 가 가상 방을 걸으며 라이다로 지도를 그려요](docs/images/studio-fleet-map.png)

```bash
sudo apt install ros-jazzy-rosbridge-server ros-jazzy-slam-toolbox ros-jazzy-navigation2 ros-jazzy-nav2-bringup
ros2 launch herkulex_buddy hovis.launch.py                                 # 가상 로봇이 가상 방을 걸어요
ros2 launch herkulex_buddy hovis.launch.py robot:=lite port:=/dev/ttyUSB0  # 진짜 HOVIS Lite (fighter 도 돼요)
```

- 걷기는 **로봇에 넣어 둔 걷기 모션**을 하나씩 끝까지 실행해요. 모션 번호와 한 번에 가는 거리·도는 각도를
  [`config/hovis_lite.yaml`](herkulex_buddy/config/hovis_lite.yaml) 에 적어 주세요 (들어 있는 값은 예시예요).
  걸은 횟수로 자리(오도메트리)를 세고, 지도를 그리는 동안은 slam_toolbox 가 라이다로 바로잡아요.
- 진짜 로봇에서 지도를 그리려면 라이다 드라이버를 따로 켜 주세요 (`/scan`, frame `laser`).
  라이다 위치는 `laser_x:=0.0 laser_z:=0.35` 로 알려줘요.
- 가상 로봇(`port:=sim`)은 걸음마다 조금씩 덜 가거나 더 돌아요. 그래도 지도가 반듯하게 그려지는 걸 보면 SLAM 이 하는 일을 알 수 있어요.

```bash
ros2 topic pub -r 5 /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.1}}"            # 앞으로 걷기
ros2 service call /hovis/mapping std_srvs/srv/SetBool "{data: true}"                   # 지도 그리기 시작
ros2 service call /hovis/save_map herkulex_buddy_interfaces/srv/SaveMap "{name: 거실}"  # ~/hovis_maps/거실.yaml
```

**길찾기 (nav2)** — 지도를 그리는 동안에는 nav2 도 같이 켜져서(`nav_while_mapping`) 바로 목표점으로 걸어갈 수 있어요.
저장한 지도로 하려면 길찾기를 켜고, 로봇이 있는 곳을 알려 준 다음(AMCL) 목표점을 보내요.
HOVIS 는 한 걸음씩 걸어서 느리고 제자리에서 잘 돌아서, 이에 맞춘 nav2 설정
[`config/hovis_nav2.yaml`](herkulex_buddy/config/hovis_nav2.yaml) 을 nav2 기본 설정 위에 덮어써요.

```bash
ros2 service call /hovis/navigation herkulex_buddy_interfaces/srv/OpenMap "{name: 거실}"     # 저장한 지도로 길찾기 켜기 ("" 이면 끄기)
ros2 service call /hovis/set_pose herkulex_buddy_interfaces/srv/MapPose "{x: 0.0, y: 0.0, yaw: 0.0}"  # 로봇이 있는 곳
ros2 service call /hovis/goto herkulex_buddy_interfaces/srv/MapPose "{x: 1.5, y: 0.5, yaw: 1.57}"    # 목표점으로 걸어가기
ros2 service call /hovis/cancel_goal std_srvs/srv/Trigger
```

**걸음 보정** — 걷기 모션 한 번에 실제로 가는 거리·도는 각도·걸리는 시간을 재서 고쳐요.
`walk_steps` 로 같은 걸음을 여러 번 걷게 하면, 모션마다 제어기(DRC)가 정말 끝날 때까지 기다리면서 시간을 재요(`HovisStatus.measured_seconds`).
움직인 거리를 라이다 지도나 줄자로 재서 `set_walk` 로 보내면 `~/.hovis/<robot>_walks.json` 에 저장되고, 다음에 켤 때 설정 파일 값 대신 써요.
HOVIS Studio 의 **📏 걸음 보정** 이 이 과정을 버튼으로 해 줘요.

```bash
ros2 service call /hovis/walk_steps herkulex_buddy_interfaces/srv/WalkSteps "{walk: forward, count: 5}"
ros2 service call /hovis/set_walk herkulex_buddy_interfaces/srv/SetWalk \
  "{setting: {walk: forward, motion: 1, dx: 0.051, dy: 0.0, turn: 0.0, seconds: 1.27}}"   # dx·dy m, turn 도(°)
```

![HOVIS Studio 의 걸음 보정: 5걸음을 걷고 잰 거리로 한 걸음 길이를 계산해요](docs/images/studio-walk-calibration.png)

**서보 영점 보정** — 혼이 톱니 하나만큼 틀어진 관절을 고쳐요. 힘을 빼고 로봇을 기본 자세로 잡은 채,
서보마다 있어야 할 위치(`targets`)를 보내면 Calibration Difference 레지스터에 틀어진 만큼을 저장해요 (EEP 에도 저장돼서 꺼도 남아요).
값의 방향은 서보마다 써 보고 다시 읽어서 맞는 쪽으로 골라요. HOVIS Studio 의 **🎯 영점 보정** 탭이 3D 로봇의 기본 자세로 목표 위치를 채워 줘요.

```bash
ros2 service call /hovis/calibrate_servos herkulex_buddy_interfaces/srv/CalibrateServos "{ids: [3, 4]}"                          # 읽기만
ros2 service call /hovis/calibrate_servos herkulex_buddy_interfaces/srv/CalibrateServos "{ids: [3, 4], targets: [512, 512], apply: true}"
ros2 service call /hovis/calibrate_servos herkulex_buddy_interfaces/srv/CalibrateServos "{ids: [3, 4], clear: true}"            # 0 으로 되돌리기
```

![HOVIS Studio 의 영점 보정: 관제에 연결한 로봇의 서보 16개를 맞춰서 차이가 0 이 됐어요](docs/images/studio-servo-calibration.png)

---

## 🩺 서보가 대답을 안 해요!
```bash
ros2 run herkulex_buddy buddy_doctor                      # 모든 USB 포트 × 모든 속도
ros2 run herkulex_buddy buddy_doctor --port /dev/ttyUSB0 --all-ids
```
찾은 서보의 포트·속도·번호·모델과 아픈 곳을 알려줘요. 공장에서 나온 서보는 보통 **219번**이에요.

## 💃 동작 파일
```json
{
  "format": "herkulex-buddy-motion", "version": 1, "name": "my dance", "emoji": "💃",
  "frames": [
    { "seconds": 0.8, "hold": 0.2, "angles": { "1": 30, "2": -30 }, "colors": { "1": "red" } },
    { "seconds": 0.8, "angles": { "1": -30, "2": 30 } }
  ]
}
```
`~/buddy_motions/` (설정 `motion_dir`) 이나 패키지 `motions/` 에 넣고 `play my_dance` 또는
`ros2 service call /buddy/play_motion herkulex_buddy_interfaces/srv/PlayMotion "{name: my_dance, loop: true}"`.

---

## ROS 인터페이스 (참고)

| 종류 | 이름 | 타입 | 설명 |
|---|---|---|---|
| pub | `/buddy/states` | `BuddyStates` | 각도, 전압, 온도 %, 힘, 기분, 아픈 곳 (`rate` Hz) |
| pub | `/buddy/reply` | `std_msgs/String` | 노드의 대답 (이모지 포함) |
| pub | `/joint_states` | `sensor_msgs/JointState` | `buddy_<id>`, 라디안 — RViz 연결용 |
| sub | `/buddy/move` | `Move` | `{id, angle, seconds}` |
| sub | `/buddy/say` | `std_msgs/String` | 말로 명령하기 |
| srv | `/buddy/set_color` | `SetColor` | `{id(0=모두), color}` |
| srv | `/buddy/set_strong` | `SetStrong` | `{id(0=모두), strong}` |
| srv | `/buddy/play_motion` | `PlayMotion` | `{name, loop, speed}` |
| srv | `/buddy/find_buddies` | `FindBuddies` | `{first_id, last_id}` → ids, models |
| srv | `/buddy/change_id` | `ChangeId` | `{old_id, new_id}` |
| srv | `/buddy/fix_me`, `/buddy/stop` | `std_srvs/Trigger` | 에러 지우기, 그 자리에 멈추기 |

HOVIS 관제 (`hovis_node`, `hovis.launch.py` 가 rosbridge 9090번과 함께 켜요)

| 종류 | 이름 | 타입 | 설명 |
|---|---|---|---|
| sub | `/cmd_vel` | `geometry_msgs/Twist` | 걷기 (0.6초 동안 안 오면 다음 걸음을 멈춰요) |
| pub | `/odom`, TF `odom → base_footprint` | `nav_msgs/Odometry` | 걸은 만큼 센 자리 |
| pub | `/scan` | `sensor_msgs/LaserScan` | 가상 로봇일 때만 (가상 라이다) |
| pub | `/hovis/status` | `HovisStatus` | 배터리, 모드, 지도 위 자리, 저장한 지도, 서보 상태 (5Hz) |
| pub | `/hovis/reply` | `std_msgs/String` | 노드의 대답 |
| srv | `/hovis/motion` | `HovisMotion` | `{number(-1=멈춤), ready_only}` 로봇에 저장된 모션 실행 |
| srv | `/hovis/torque` · `/hovis/mapping` | `std_srvs/SetBool` | 힘주기/빼기 · 지도 그리기(slam_toolbox) 켜기/끄기 |
| srv | `/hovis/save_map` | `SaveMap` | `{name}` → `map_dir` 에 .pgm + .yaml (nav2 map_server 형식) |
| srv | `/hovis/stop` · `/hovis/reset_pose` | `std_srvs/Trigger` | 그 자리에 멈추기(목표점·걸음 보정도 취소) · 지금 자리를 (0, 0) 으로 |
| srv | `/hovis/navigation` | `OpenMap` | `{name}` 저장한 지도로 길찾기(nav2 + AMCL) 켜기, `""` 이면 끄기 |
| srv | `/hovis/goto` · `/hovis/set_pose` | `MapPose` | `{x, y, yaw}` 목표점으로 걸어가기 · 로봇이 있는 곳 알려주기(`/initialpose`) |
| srv | `/hovis/cancel_goal` | `std_srvs/Trigger` | 목표점 취소 |
| srv | `/hovis/walk_steps` · `/hovis/set_walk` | `WalkSteps` · `SetWalk` | 걸음 보정: `{walk, count}` 만큼 걷기 · 걷기 설정 저장 |
| srv | `/hovis/calibrate_servos` | `CalibrateServos` | `{ids, targets, apply, clear}` 서보 영점 읽기/맞추기/지우기 |
| sub | `/plan` | `nav_msgs/Path` | (nav2 가 내요) 찾은 길 — 앱이 지도에 그려요 |

파라미터는 [`config/buddy.yaml`](herkulex_buddy/config/buddy.yaml) 에 설명과 함께 있어요
(`port`, `baud`, `ids`, `model`, `names`, `lang`, `rate`, `motion_dir`, `sim_servos`).

## 개발자용

- 프로토콜은 `tetra_dependency/herkulex_driver` (C++) 와 **바이트 단위로 같아요**.
  `test/protocol_vectors.json` 은 C++ 드라이버를 pty 에 연결해 캡처한 패킷이고, 앱(JS)도 같은 파일로 테스트해요.
- 가상 서보(`sim_bus.py`)는 패킷을 진짜로 해석해요 (체크섬, ACK 정책, EEP/RAM, S_JOG, 재부팅, 롤백).
- 테스트: `cd herkulex_buddy && python3 -m pytest test` 또는 `colcon test --packages-select herkulex_buddy`
- GitHub Actions 가 push 마다 ROS 2 Jazzy 컨테이너에서 빌드·테스트하고, 가상 HOVIS 로 `hovis.launch.py` 를 켜서 서비스를 불러 봐요 (`.github/scripts/hovis_smoke.py`).
  `v*` 태그(예: `git tag -a v0.2.0 --cleanup=whitespace -F 바뀐점.md`)를 올리면 릴리즈를 만들어요. 태그는 `package.xml` 버전과 같아야 해요.

| 모듈 | 역할 |
|---|---|
| `protocol.py` | 패킷 만들기/읽기 |
| `models.py` | 모델별 각도 변환 (DRS-0101/0201/0102/0401/0402/0601/0602) |
| `bus.py` / `sim_bus.py` | 진짜 시리얼 / 가상 서보 (같은 `send` · `request` 모양) |
| `buddy.py` | 초보자용 높은 수준 API |
| `friendly.py` | 색 이름(한/영), 에러 → 기분·쉬운 문장 |
| `commands.py` | "말로 명령하기" 해석기 |
| `motions.py` | 기본 동작 생성(앱과 같은 규칙), 파일 읽기/검증/재생 |
| `buddy_node.py` | ROS2 노드 |
| `doctor.py` | 진단 CLI |
| `drc.py` / `sim_drc.py` | HOVIS 제어기 DRC-005T 편지 (HOVIS Studio 와 같은 바이트) / 가상 제어기 |
| `hovis.py` | Lite·Fighter 설정, 걷기 모션 고르기, 걸음으로 자리 세기, 걸음 보정 파일 |
| `sim_world.py` · `maps.py` | 가상 방과 가상 라이다 · 지도 파일 저장 |
| `calibration.py` | 서보 영점 보정 (Calibration Difference 레지스터, HOVIS Studio 의 `calibration.js` 와 같은 순서) |
| `nav.py` | nav2 설정 합치기, 자세 → 쿼터니언 |
| `hovis_node.py` | HOVIS 관제 ROS2 노드 |

## 함께 쓰면 좋은 것
- [HerkuleX 놀이터](https://github.com/TETRA-ROBOT/herkulex-playground) — 서보를 돌리고 춤을 가르치는 데스크톱 앱 (Windows · Ubuntu, [내려받기](https://github.com/TETRA-ROBOT/herkulex-playground/releases/latest)). 거기서 만든 동작 파일을 여기서 재생해요.
- [HYULIM A-TECH 자료실](http://www.hovis.co.kr) — HerkuleX 매뉴얼, 3D 데이터, HerkuleX Manager.

## 라이선스
[Apache License 2.0](LICENSE). 누구나 자유롭게 쓰고, 고치고, 다시 배포할 수 있어요 (상업적 이용 포함).
배포할 때는 라이선스 사본과 저작권 표시를 함께 넣어 주세요.
