import json
from pathlib import Path

import pytest

from herkulex_buddy import protocol as p
from herkulex_buddy.models import angle_to_position, get_spec, model_from_eep, \
    normalize_model_name, position_to_angle

VECTORS = json.loads((Path(__file__).parent / 'protocol_vectors.json').read_text())['vectors']


def build(vector):
    call = vector['call']
    if call == 'jog':
        targets = [p.JogTarget(t['id'], t['value'], t['led'], t['spin']) for t in vector['targets']]
        return p.build_jog(targets, vector['playtime_ms'])
    return getattr(p, call)(*vector['args'])


@pytest.mark.parametrize('vector', VECTORS, ids=[v['name'] for v in VECTORS])
def test_matches_cpp_driver(vector):
    assert build(vector).hex() == vector['hex']


def test_parse_skips_garbage_and_keeps_partial():
    good = p.build_packet(3, p.CMD_STAT | p.ACK_FLAG, [0, 0x42])
    broken = bytearray(good)
    broken[5] ^= 0x02  # 검사값을 망가뜨려요
    buffer = bytearray(b'\x00\x13' + bytes(broken) + good + good[:4])
    packets = p.parse_packets(buffer)
    assert len(packets) == 1
    assert packets[0].servo_id == 3 and packets[0].is_ack
    assert packets[0].status() == (0, 0x42)
    assert bytes(buffer) == good[:4]  # 덜 온 편지는 남아 있어요


def test_parse_ignores_bad_size():
    buffer = bytearray(b'\xff\xff\x03\xff\xff') + p.stat(1)
    assert [pk.servo_id for pk in p.parse_packets(buffer)] == [1]


def test_register_bytes():
    reply = p.Packet(1, p.CMD_RAM_READ | p.ACK_FLAG, bytes([58, 2, 0x34, 0x02, 0, 0x42]))
    assert reply.register_bytes() == bytes([0x34, 0x02])


def test_playtime_clamps():
    assert p.ms_to_playtime(0) == 0
    assert p.ms_to_playtime(10_000) == 255
    assert p.ms_to_playtime(1000) == 89


def test_models():
    assert normalize_model_name('602') == 'DRS-0602'
    assert normalize_model_name('drs-0101') == 'DRS-0101'
    assert normalize_model_name('9999') is None
    assert model_from_eep(6, 2) == 'DRS-0602'
    spec = get_spec('0101')
    assert angle_to_position(spec, 0) == 512
    assert angle_to_position(spec, 999) == angle_to_position(spec, 150)
    assert position_to_angle(spec, angle_to_position(spec, 45)) == pytest.approx(45, abs=0.4)


def test_voltage_scale_per_model():
    """01xx/02xx 는 ADC × 0.074V, 04xx/06xx 는 0.1V 단위 (각 설명서)."""
    from herkulex_buddy.models import volt_per_count
    assert volt_per_count('DRS-0101') == 0.074
    assert volt_per_count('DRS-0201') == 0.074
    assert volt_per_count('DRS-0402') == 0.1
    assert volt_per_count('0602') == 0.1
    assert round(117 * volt_per_count('DRS-0602'), 1) == 11.7
