# 서보 친구 한 명의 지금 상태
uint8 id              # 서보 번호 (이름표)
string name           # 별명 (예: "뽀삐")
string model          # 모델 이름 (예: "DRS-0101")
bool online           # 대답을 했나요?
float32 angle         # 지금 각도 (도, 가운데가 0)
int32 position        # 지금 위치 (센서 원래 값)
float32 voltage       # 전원 전압 (V, 대략)
uint8 heat_percent    # 얼마나 뜨거운지 (100이면 너무 뜨거워서 멈춰요)
int32 effort          # 얼마나 힘쓰고 있는지 (PWM)
bool strong           # 힘주고 있나요? (토크 ON)
bool moving           # 움직이는 중인가요?
string mood           # 기분 이모지 (😊 🤸 😴 🥵 ...)
string[] problems     # 아픈 곳 코드 목록 (예: "too_hot", "overload")
string[] problem_texts  # 아픈 곳을 쉬운 말로
