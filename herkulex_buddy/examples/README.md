# 🧩 서보 개수별 예제 (1축 → 12축)

서보 1개부터 12개까지, 개수(자유도, DOF)가 늘어나는 순서로 배우는 예제예요.
모두 **가상 서보(`--port sim`)가 기본값**이라 서보가 없어도 바로 돌려 볼 수 있어요.

| 파일 | 서보 | 하는 일 | 실행 |
|---|---|---|---|
| `dof01_wave.py` | 1 | 좌우로 손 흔들기 + LED 색 바꾸기, 위치·전압·온도 읽기 | `python3 dof01_wave.py` |
| `dof02_pantilt.py` | 2 | 팬-틸트 지그재그(래스터) 스캔, 원하는 각도 바라보기 | `python3 dof02_pantilt.py --look 30,10 -20,-5` |
| `dof02_wheels.py` | 2 | 바퀴 모드(계속 돌기)로 두 바퀴 자동차 운전 | `python3 dof02_wheels.py --speed 200` |
| `dof03_gripper_arm.py` | 3 | 2관절 팔 + 집게: 열고 닫기, 집어서 옮기기 | `python3 dof03_gripper_arm.py` |
| `dof06_arm.py` | 4~6 | 자세 표를 따라 여러 서보를 동시에(한 패킷) 움직이는 로봇 팔 | `python3 dof06_arm.py --ids 1-4` |
| `dof07_master_slave.py` | 7+7 | 손으로 움직인 마스터 팔을 슬레이브 팔이 따라 하기 | `python3 dof07_master_slave.py --slave-port sim2` |
| `dof08_quadruped.py` | 8 | 네 발 로봇 트롯 걸음 (대각선 다리 짝) | `python3 dof08_quadruped.py --direction left` |
| `dof12_hexapod.py` | 12 | 여섯 발 로봇 삼각(tripod) 걸음 | `python3 dof12_hexapod.py --steps 6` |

`example_kit.py` 는 예제들이 함께 쓰는 도우미예요 (명령줄 옵션, 가상/진짜 서보 열기, 안전 각도).
예제와 **같은 폴더**에 두고 쓰세요.

## 공통 옵션

| 옵션 | 뜻 | 예 |
|---|---|---|
| `--port` | 시리얼 포트. 기본 `sim` = 가상 서보 | `--port COM3`, `--port /dev/ttyUSB0` |
| `--baud` | 통신 속도 (기본 115200) | `--baud 1000000` |
| `--ids` | 서보 번호 | `--ids 1,2,3`, `--ids 1-7`, `--ids 1-3,10` |
| `--model` | 서보 모델 (기본 `auto` = 서보에게 물어보기) | `--model 0602` |
| `--fast` | 기다리지 않고 바로 끝까지 실행 (가상 서보 전용, 테스트용) | `--fast` |

`sim`, `sim2` 처럼 `sim` 으로 시작하는 포트는 모두 가상 체인이고, 이름이 다르면 서로 다른 체인이에요.
각 예제만의 옵션은 `python3 dof06_arm.py --help` 로 볼 수 있어요.

## 실행하기

```bash
# 워크스페이스에서 (colcon build 후 source install/setup.bash)
python3 src/herkulex_buddy/herkulex_buddy/examples/dof01_wave.py                      # 가상 서보
python3 src/herkulex_buddy/herkulex_buddy/examples/dof01_wave.py --port /dev/ttyUSB0 --ids 1

# 설치된 복사본도 있어요
python3 install/herkulex_buddy/share/herkulex_buddy/examples/dof06_arm.py
```

마스터-슬레이브(`dof07`)는 두 가지로 연결할 수 있어요.
- 한 체인에 번호 두 묶음: `--port /dev/ttyUSB0 --ids 1-7 --slave-ids 11-17` (기본값)
- 체인 두 개: `--port /dev/ttyUSB0 --slave-port /dev/ttyUSB1` (번호는 같아도 돼요)

## ⚠️ 안전 수칙
- 서보 혼(돌아가는 부분)과 팔·다리가 움직이는 범위를 비워 두세요. 손가락·전선이 끼지 않게!
- 서보 전원은 설명서의 정격 전압과 충분한 전류를 주는 어댑터·배터리로. USB 전원만으로는 안 돌아가요.
- 처음에는 꼭 가상 서보로 먼저 돌려 보고, 진짜 로봇은 상자 위에 올려서(다리·바퀴가 허공에) 시작하세요.
- 예제마다 안전 각도 범위(`LIMIT`, `LIMITS`)가 있어요. 내 로봇에 맞게 **줄이는 쪽으로** 고쳐 쓰세요.
- Ctrl+C 를 누르면 멈추고, 마지막에 항상 힘을 빼요(relax). 팔·다리가 처지니 손으로 받쳐 주세요.
- 바퀴 모드(`dof02_wheels.py`)는 끝없이 돌아요. 각도가 정해진 기구에 달린 서보에는 쓰지 마세요.

## 🧪 해보기
- `dof06_arm.py` 의 `POSES` 표에 나만의 자세를 넣고 `SEQUENCE` 순서를 바꿔 보세요.
- `dof08_quadruped.py` 의 `TROT` 표에서 무릎 각도(30)를 바꾸면 다리를 더 높이 들어요.
- `dof07_master_slave.py` 의 `MIRROR` 를 `-1` 로 바꾸면 거울처럼 반대로 따라 해요.
