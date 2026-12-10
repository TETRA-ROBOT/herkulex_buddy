"""말로 명령하기: "move 1 45", "색 1 빨강", "춤" 같은 짧은 문장을 알아들어요.

/buddy/say 토픽에 이런 문장을 보내면 서보가 따라 해요.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

from .friendly import color_name
from .motions import BUILTIN_EMOJI

# 같은 뜻을 가진 여러 낱말 -> 명령 이름
WORDS: Dict[str, str] = {
    'move': 'move', 'go': 'move', 'turn': 'move', '움직여': 'move', '가': 'move', '돌려': 'move',
    'color': 'color', 'colour': 'color', 'led': 'color', 'light': 'color', '색': 'color',
    '불': 'color', '색깔': 'color',
    'relax': 'relax', 'rest': 'relax', 'free': 'relax', '쉬어': 'relax', '힘빼': 'relax',
    'strong': 'strong', 'hold': 'strong', '힘줘': 'strong', '힘': 'strong',
    'spin': 'spin', 'wheel': 'spin', 'roll': 'spin', '돌아': 'spin', '굴러': 'spin',
    'stop': 'stop', 'freeze': 'stop', '멈춰': 'stop', '그만': 'stop', '얼음': 'stop',
    'center': 'center', 'home': 'center', '가운데': 'center', '차렷': 'center',
    'fix': 'fix', 'heal': 'fix', '고쳐': 'fix', '괜찮아': 'fix',
    'play': 'play', 'dance': 'play', '춤': 'play', '해': 'play', '동작': 'play',
    'find': 'find', 'hello': 'find', '찾아': 'find', '안녕': 'find',
    'help': 'help', '도움': 'help', '도와줘': 'help', '?': 'help',
}

# 낱말 하나만 말해도 되는 기본 동작 이름 (한국어 포함)
MOTION_WORDS: Dict[str, str] = {
    **{name: name for name in BUILTIN_EMOJI},
    '인사': 'wave', '안녕히': 'wave', '손흔들기': 'wave', '끄덕': 'nod', '끄덕끄덕': 'nod',
    '댄스': 'dance', '꿈틀': 'wiggle', '꿈틀꿈틀': 'wiggle', '무지개': 'rainbow',
}

HELP = (
    '이렇게 말해 보세요 / Try these:\n'
    '  move 1 45 (1번을 45도로)   move 1 -30 2 (2초 동안)\n'
    '  color 1 red / 색 1 빨강     relax / 쉬어     strong / 힘줘\n'
    '  spin 1 300 / 돌아 1 300     stop / 멈춰       center / 가운데\n'
    '  wave · nod · dance · wiggle · rainbow / 인사 · 끄덕 · 춤\n'
    '  fix / 고쳐 (에러 지우기)    find / 찾아 (서보 찾기)'
)


class CommandError(ValueError):
    pass


@dataclass
class Command:
    action: str
    servo_id: int = 0          # 0 이면 '모두'
    number: float = 0.0        # 각도 또는 속도
    seconds: float = 1.0
    text: str = ''             # 색 이름 또는 동작 이름


def _number(word: str, what: str) -> float:
    try:
        return float(word)
    except ValueError as exc:
        raise CommandError(f'"{word}" 은(는) 숫자가 아니에요. {what} 자리에는 숫자를 써 주세요.') from exc


def _servo_id(word: str) -> int:
    value = _number(word.rstrip('번'), '서보 번호')
    if not value.is_integer() or not 0 <= value <= 253:
        raise CommandError(f'서보 번호는 0 ~ 253 사이의 정수예요. ("{word}")')
    return int(value)


def parse(sentence: str) -> Command:
    """문장을 Command 로 바꿔요. 모르는 말이면 CommandError (도움말 포함)."""
    words: List[str] = sentence.strip().lower().replace(',', ' ').split()
    if not words:
        raise CommandError(HELP)
    head, args = words[0], words[1:]
    if head in MOTION_WORDS and not args:
        return Command('play', text=MOTION_WORDS[head])
    action = WORDS.get(head)
    if action is None:
        raise CommandError(f'"{head}" 은(는) 모르는 말이에요.\n{HELP}')
    if action == 'help':
        raise CommandError(HELP)
    if action in ('stop', 'center', 'find'):
        return Command(action)
    if action in ('relax', 'strong', 'fix'):
        return Command(action, servo_id=_servo_id(args[0]) if args else 0)
    if action == 'play':
        if not args:
            return Command('play', text='dance')
        return Command('play', text=MOTION_WORDS.get(args[0], args[0]))
    if action == 'color':
        return _parse_color(args)
    if len(args) < 2:
        example = 'move 1 45' if action == 'move' else 'spin 1 300'
        raise CommandError(f'서보 번호와 숫자가 필요해요. 예: {example}')
    command = Command(action, servo_id=_servo_id(args[0]), number=_number(args[1], '각도/속도'))
    if action == 'move' and len(args) >= 3:
        command.seconds = max(0.0, min(_number(args[2], '시간'), 2.85))
    return command


def _parse_color(args: List[str]) -> Command:
    if not args:
        raise CommandError('어떤 색으로 할까요? 예: color 1 red / 색 빨강')
    servo_id: Optional[int] = None
    if len(args) >= 2:
        servo_id, name = _servo_id(args[0]), args[1]
    else:
        name = args[0]
    color = color_name(name)
    if color is None:
        raise CommandError(f'"{name}" 은(는) 모르는 색이에요. red, green, blue, yellow, cyan, pink, white, off')
    return Command('color', servo_id=servo_id or 0, text=color)
