import pytest

from herkulex_buddy.commands import CommandError, parse


@pytest.mark.parametrize('text, action, servo_id, number, extra', [
    ('move 1 45', 'move', 1, 45, ''),
    ('움직여 2번 -30', 'move', 2, -30, ''),
    ('색 1 빨강', 'color', 1, 0, 'red'),
    ('color blue', 'color', 0, 0, 'blue'),
    ('쉬어', 'relax', 0, 0, ''),
    ('strong 3', 'strong', 3, 0, ''),
    ('spin 1 -300', 'spin', 1, -300, ''),
    ('인사', 'play', 0, 0, 'wave'),
    ('춤', 'play', 0, 0, 'dance'),
    ('play my_dance', 'play', 0, 0, 'my_dance'),
    ('멈춰', 'stop', 0, 0, ''),
    ('Center', 'center', 0, 0, ''),
])
def test_parse(text, action, servo_id, number, extra):
    command = parse(text)
    assert (command.action, command.servo_id, command.number) == (action, servo_id, number)
    assert command.text == extra


def test_move_seconds_are_clamped():
    assert parse('move 1 10 9').seconds == 2.85


@pytest.mark.parametrize('text, hint', [
    ('', '이렇게'),
    ('jump', '모르는 말'),
    ('move 1', '서보 번호와 숫자'),
    ('move one 30', '숫자가 아니에요'),
    ('move 300 30', '0 ~ 253'),
    ('color 1 gold', '모르는 색'),
])
def test_errors_are_friendly(text, hint):
    with pytest.raises(CommandError, match=hint):
        parse(text)
