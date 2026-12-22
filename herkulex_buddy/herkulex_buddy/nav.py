"""nav2 로 목표점까지 걸어가기 (ROS 없이 테스트할 수 있는 부분).

nav2 설정은 설치된 nav2_bringup 의 기본 설정(params/nav2_params.yaml) 위에
config/hovis_nav2.yaml 의 값만 덮어써요. 그래서 nav2 버전이 바뀌어도 빠진 설정이 없어요.
"""

import copy
import math
import os
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def deep_merge(base: Any, override: Any) -> Any:
    """override 의 값을 base 에 덮어써요.

    둘 다 dict 이면 안쪽까지 합쳐요. 단 'plugin' 이 다르면(예: MPPI → Pure Pursuit)
    그 묶음은 통째로 바꿔요. 다른 플러그인의 설정이 남아 있으면 헷갈리니까요.
    """
    if not isinstance(base, dict) or not isinstance(override, dict):
        return copy.deepcopy(override)
    if 'plugin' in override and base.get('plugin') != override['plugin']:
        return copy.deepcopy(override)
    out = copy.deepcopy(base)
    for key, value in override.items():
        out[key] = deep_merge(out[key], value) if key in out else copy.deepcopy(value)
    return out


def write_params(default_file: Optional[str], override_file: str, out_dir: Optional[str] = None) -> str:
    """기본 nav2 설정 + HOVIS 설정을 합친 파일을 만들고 경로를 돌려줘요."""
    import yaml  # python3-yaml: ROS 가 있으면 늘 있어요
    base: Dict[str, Any] = {}
    if default_file and Path(default_file).is_file():
        base = yaml.safe_load(Path(default_file).read_text(encoding='utf-8')) or {}
    override = yaml.safe_load(Path(override_file).read_text(encoding='utf-8')) or {}
    merged = deep_merge(base, override)
    fd, path = tempfile.mkstemp(prefix='hovis_nav2_', suffix='.yaml', dir=out_dir)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        yaml.safe_dump(merged, f, allow_unicode=True, sort_keys=False)
    return path


def quaternion(yaw: float) -> List[float]:
    """[x, y, z, w]"""
    return [0.0, 0.0, math.sin(yaw / 2), math.cos(yaw / 2)]


def initial_covariance(xy_sigma: float = 0.3, yaw_sigma: float = 0.3) -> List[float]:
    """AMCL 에 알려줄 처음 자리의 흔들림 (6x6)."""
    cov = [0.0] * 36
    cov[0] = cov[7] = xy_sigma ** 2
    cov[35] = yaw_sigma ** 2
    return cov


GOAL_TEXT = {
    'moving': '🚶 목표점으로 가는 중',
    'reached': '🎯 목표점에 도착했어요!',
    'failed': '😥 목표점에 가지 못했어요. 길이 막혔거나 지도 밖이에요.',
    'canceled': '✋ 이동을 취소했어요.',
    'rejected': '😥 nav2 가 목표를 받지 않았어요. 길찾기를 켰는지 확인해 주세요.',
}
