# 🤖 herkulex_buddy — 서보 친구들과 ROS2 시작하기

HerkuleX 스마트 서보를 **어린이와 처음 배우는 사람도 쉽고 재밌게** 움직이는 ROS2 (Jazzy) 패키지예요.

- 🎮 **가상 서보** — 서보가 없어도 똑같이 연습해요 (`port: sim`)
- 🗣️ **말로 명령하기** — `move 1 45`, `색 1 빨강`, `춤` 처럼 짧은 문장으로
- 😊 **기분과 쉬운 에러 설명** — `🥵 너무 뜨거워요! 잠깐 쉬게 해 주세요.`
- 🐍 **ROS 없이도** — `from herkulex_buddy import Buddy` 로 파이썬만으로 시작
- 💃 **동작 파일** — [HerkuleX 놀이터 앱](https://github.com/TETRA-ROBOT/herkulex-playground)에서 만든 춤을 그대로 재생
- 🩺 **서보 의사 선생님** — 서보가 대답을 안 할 때 포트·속도·번호를 자동으로 찾아줘요

```
herkulex_buddy/                  ← 이 폴더를 워크스페이스 src/ 에 넣어요
├── herkulex_buddy_interfaces/   # 메시지·서비스 정의
└── herkulex_buddy/              # 파이썬 패키지 (노드, Buddy 클래스, 예제, 테스트)
```

## 준비하기

```bash
mkdir -p ~/buddy_ws/src && cd ~/buddy_ws/src
cp -r ~/Downloads/herkulex_buddy .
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

파라미터는 [`config/buddy.yaml`](herkulex_buddy/config/buddy.yaml) 에 설명과 함께 있어요
(`port`, `baud`, `ids`, `model`, `names`, `lang`, `rate`, `motion_dir`, `sim_servos`).

## 개발자용

- 프로토콜은 `tetra_dependency/herkulex_driver` (C++) 와 **바이트 단위로 같아요**.
  `test/protocol_vectors.json` 은 C++ 드라이버를 pty 에 연결해 캡처한 패킷이고, 앱(JS)도 같은 파일로 테스트해요.
- 가상 서보(`sim_bus.py`)는 패킷을 진짜로 해석해요 (체크섬, ACK 정책, EEP/RAM, S_JOG, 재부팅, 롤백).
- 테스트: `cd herkulex_buddy && python3 -m pytest test` 또는 `colcon test --packages-select herkulex_buddy`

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

## 함께 쓰면 좋은 것
- [HerkuleX 놀이터](https://github.com/TETRA-ROBOT/herkulex-playground) — 서보를 돌리고 춤을 가르치는 데스크톱 앱 (Windows · Ubuntu, [내려받기](https://github.com/TETRA-ROBOT/herkulex-playground/releases/latest)). 거기서 만든 동작 파일을 여기서 재생해요.
- [HYULIM A-TECH 자료실](http://www.hovis.co.kr) — HerkuleX 매뉴얼, 3D 데이터, HerkuleX Manager.

## 라이선스
[Apache License 2.0](LICENSE). 누구나 자유롭게 쓰고, 고치고, 다시 배포할 수 있어요 (상업적 이용 포함).
배포할 때는 라이선스 사본과 저작권 표시를 함께 넣어 주세요.
