"""서보 모델마다 다른 점(각도 계산법 등)을 모아둔 곳."""

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class ModelSpec:
    name: str
    max_position: int      # 위치 값의 최댓값
    center: int            # 가운데(0도) 위치 값
    deg_per_count: float   # 위치 값 1칸이 몇 도인지
    msb_mask: int          # 위치 값 윗바이트에서 쓰는 비트
    max_torque_kgcm: float
    has_velocity_gain: bool


# 기존 herkulex_driver 의 모델 표와 같은 값이에요.
MODELS: Dict[str, ModelSpec] = {
    'DRS-0101': ModelSpec('DRS-0101', 1023, 512, 0.325, 0x03, 1.6, False),
    'DRS-0201': ModelSpec('DRS-0201', 1023, 512, 0.325, 0x03, 3.17, False),
    'DRS-0102': ModelSpec('DRS-0102', 32767, 16384, 0.02778, 0x7F, 1.6, True),
    'DRS-0401': ModelSpec('DRS-0401', 2047, 1024, 0.163, 0x7F, 3.96, False),
    'DRS-0402': ModelSpec('DRS-0402', 32767, 16384, 0.02778, 0x7F, 3.96, True),
    'DRS-0601': ModelSpec('DRS-0601', 2047, 1024, 0.163, 0x7F, 7.4, False),
    'DRS-0602': ModelSpec('DRS-0602', 32767, 16384, 0.02778, 0x7F, 7.4, True),
}

DEFAULT_MODEL = 'DRS-0101'

# 아이들이 돌려도 기구가 부딪히지 않게 조금 여유를 둔 각도 범위
SAFE_ANGLE = 150.0

# 전압 레지스터 1칸 = 약 0.074V (DRS-0101/0201 설명서 기준, 다른 모델은 대략값)
VOLT_PER_COUNT = 0.074


def normalize_model_name(text: str) -> Optional[str]:
    """'0101', '101', 'drs-0101' 같은 여러 표기를 'DRS-0101' 로 맞춰요."""
    digits = ''.join(ch for ch in str(text) if ch.isdigit())
    if not digits:
        return None
    name = f'DRS-{digits.zfill(4)}'
    return name if name in MODELS else None


def model_from_eep(model1: int, model2: int) -> Optional[str]:
    """EEP 0, 1 번에 적힌 모델 번호로 이름을 맞혀봐요 (예: 6, 2 -> DRS-0602)."""
    return normalize_model_name(f'{model1:02d}{model2:02d}')


def get_spec(name: Optional[str]) -> ModelSpec:
    return MODELS.get(normalize_model_name(name or '') or DEFAULT_MODEL, MODELS[DEFAULT_MODEL])


def clamp_angle(angle: float) -> float:
    return max(-SAFE_ANGLE, min(SAFE_ANGLE, float(angle)))


def angle_to_position(spec: ModelSpec, angle: float) -> int:
    position = round(clamp_angle(angle) / spec.deg_per_count) + spec.center
    return max(0, min(spec.max_position, position))


def position_to_angle(spec: ModelSpec, position: int) -> float:
    return round((position - spec.center) * spec.deg_per_count, 1)
