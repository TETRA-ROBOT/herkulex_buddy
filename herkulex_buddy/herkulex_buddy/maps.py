"""그린 지도를 파일로 저장해요 (nav2 map_server 와 같은 .pgm + .yaml)."""

import re
from pathlib import Path
from typing import List, Sequence

FREE = 254
OCCUPIED = 0
UNKNOWN = 205


def safe_name(name: str) -> str:
    """파일 이름으로 쓸 수 있게 바꿔요. 한글은 그대로 둬요."""
    cleaned = re.sub(r'[^\w\-가-힣]+', '_', str(name).strip()).strip('_')
    if not cleaned:
        raise ValueError('지도 이름을 적어 주세요.')
    return cleaned[:60]


def to_pgm(width: int, height: int, data: Sequence[int],
           occupied: float = 0.65, free: float = 0.25) -> bytes:
    """OccupancyGrid(-1 모름, 0~100 막힘 정도)를 흑백 그림으로. 맨 위 줄이 지도의 위쪽(+y)이에요."""
    if len(data) != width * height:
        raise ValueError(f'지도 크기가 맞지 않아요: {width}x{height} != {len(data)}')
    pixels = bytearray(width * height)
    for row in range(height):
        src = (height - 1 - row) * width
        dst = row * width
        for col in range(width):
            v = data[src + col]
            if v < 0:
                pixels[dst + col] = UNKNOWN
            elif v >= occupied * 100:
                pixels[dst + col] = OCCUPIED
            elif v <= free * 100:
                pixels[dst + col] = FREE
            else:
                pixels[dst + col] = UNKNOWN
    return f'P5\n# CREATOR: herkulex_buddy\n{width} {height}\n255\n'.encode() + bytes(pixels)


def to_yaml(image: str, resolution: float, origin: Sequence[float]) -> str:
    return (f'image: {image}\n'
            'mode: trinary\n'
            f'resolution: {resolution:.6f}\n'
            f'origin: [{origin[0]:.6f}, {origin[1]:.6f}, {origin[2] if len(origin) > 2 else 0.0:.6f}]\n'
            'negate: 0\n'
            'occupied_thresh: 0.65\n'
            'free_thresh: 0.25\n')


def save_map(folder: str, name: str, width: int, height: int, resolution: float,
             origin: Sequence[float], data: Sequence[int]) -> Path:
    """folder/name.pgm 과 folder/name.yaml 을 쓰고 .yaml 경로를 돌려줘요."""
    base = safe_name(name)
    out = Path(folder).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{base}.pgm').write_bytes(to_pgm(width, height, data))
    yaml_path = out / f'{base}.yaml'
    yaml_path.write_text(to_yaml(f'{base}.pgm', resolution, origin), encoding='utf-8')
    return yaml_path


def list_maps(folder: str) -> List[str]:
    out = Path(folder).expanduser()
    if not out.is_dir():
        return []
    return sorted(p.stem for p in out.glob('*.yaml') if (out / f'{p.stem}.pgm').exists())
