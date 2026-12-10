"""서보의 에러 코드와 색 이름을 사람이 읽기 쉬운 말로 바꿔요."""

from typing import Dict, List, Optional, Tuple

# ─── LED 색 ───────────────────────────────────────────────────
# 서보 LED 는 초록(1), 파랑(2), 빨강(4) 세 개를 섞어서 색을 만들어요.
COLOR_BITS: Dict[str, int] = {
    'off': 0, 'green': 1, 'blue': 2, 'cyan': 3,
    'red': 4, 'yellow': 5, 'pink': 6, 'white': 7,
}

COLOR_ALIASES: Dict[str, str] = {
    '끄기': 'off', '꺼': 'off', '없음': 'off', 'black': 'off', 'none': 'off',
    '초록': 'green', '초록색': 'green', '녹색': 'green',
    '파랑': 'blue', '파란색': 'blue', '파랑색': 'blue',
    '하늘': 'cyan', '하늘색': 'cyan', 'sky': 'cyan', 'mint': 'cyan',
    '빨강': 'red', '빨간색': 'red', '빨강색': 'red',
    '노랑': 'yellow', '노란색': 'yellow', '노랑색': 'yellow',
    '분홍': 'pink', '분홍색': 'pink', '보라': 'pink', '보라색': 'pink', 'purple': 'pink',
    'magenta': 'pink',
    '하양': 'white', '흰색': 'white', '하얀색': 'white',
}

COLOR_EMOJI: Dict[str, str] = {
    'off': '⚫', 'green': '🟢', 'blue': '🔵', 'cyan': '🩵',
    'red': '🔴', 'yellow': '🟡', 'pink': '🟣', 'white': '⚪',
}


def color_name(text: str) -> Optional[str]:
    key = str(text).strip().lower()
    key = COLOR_ALIASES.get(key, key)
    return key if key in COLOR_BITS else None


def color_from_bits(bits: int) -> str:
    for name, value in COLOR_BITS.items():
        if value == (bits & 0x07):
            return name
    return 'off'


# ─── 에러 (서보가 아픈 곳) ─────────────────────────────────────
# (비트, 코드, 기분, 한국어, English)
PROBLEMS: List[Tuple[int, str, str, str, str]] = [
    (0x01, 'power', '🪫', '전원(전압)이 너무 낮거나 높아요. 배터리와 전원선을 확인해 주세요.',
     'The power voltage is too low or too high. Check the battery and cables.'),
    (0x02, 'too_far', '🙅', '갈 수 없는 곳까지 돌리라고 했어요. 각도를 줄여 주세요.',
     'It was asked to turn past its limit. Try a smaller angle.'),
    (0x04, 'too_hot', '🥵', '너무 뜨거워요! 힘을 빼고 잠깐 쉬게 해 주세요.',
     'Too hot! Let it rest for a while with the torque off.'),
    (0x08, 'confused', '🤔', '편지(명령)를 잘못 알아들었어요. 통신 속도와 선을 확인해 주세요.',
     'It could not understand a command. Check the baud rate and cable.'),
    (0x10, 'overload', '😫', '너무 무거워요! 걸린 곳이 없는지 보고 "고쳐"를 눌러 주세요.',
     'Overloaded! Make sure nothing is stuck, then press "fix".'),
    (0x20, 'driver', '🤒', '몸속 모터 회로가 아파요. 전원을 껐다 켜 보세요.',
     'The motor driver has a fault. Try turning the power off and on.'),
    (0x40, 'memory', '😵', '기억(EEP)이 뒤죽박죽이에요. 공장 초기화가 필요할 수 있어요.',
     'Its memory (EEP) looks corrupted. A factory reset may help.'),
]

DETAIL_MOVING = 0x01
DETAIL_IN_POSITION = 0x02
DETAIL_MOTOR_ON = 0x40


def problem_codes(status_error: int) -> List[str]:
    return [code for bit, code, *_ in PROBLEMS if status_error & bit]


def problem_texts(status_error: int, lang: str = 'ko') -> List[str]:
    index = 3 if lang == 'ko' else 4
    return [f'{row[2]} {row[index]}' for row in PROBLEMS if status_error & row[0]]


def mood(status_error: int, strong: bool, moving: bool, online: bool = True) -> str:
    """지금 기분을 이모지 하나로 골라요."""
    if not online:
        return '💤'
    for bit, _code, emoji, *_ in PROBLEMS:
        if status_error & bit:
            return emoji
    if not strong:
        return '😴'
    if moving:
        return '🤸'
    return '😊'
