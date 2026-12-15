"""Run every dofXX_*.py beginner example against the virtual servos with --fast.

Each example runs in its own Python process, the way a learner starts it, so a broken
import, argument or motion table shows up here. --fast swaps sleeping for a virtual
clock, so the whole file takes a few seconds. No real serial port is ever opened.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = PACKAGE_ROOT / 'examples'
DOF_EXAMPLES = sorted(path.name for path in EXAMPLES.glob('dof*.py'))

# Extra runs that cover the other code paths of some examples.
VARIANTS = [
    ('dof06_arm.py', ['--ids', '1-4', '--model', '0602']),
    ('dof07_master_slave.py', ['--slave-port', 'sim2', '--duration', '2']),
    ('dof08_quadruped.py', ['--direction', 'left', '--steps', '1']),
    ('dof12_hexapod.py', ['--direction', 'backward', '--steps', '1']),
]


def run_example(name, *args):
    env = dict(os.environ)
    env['PYTHONPATH'] = os.pathsep.join(filter(None, [str(PACKAGE_ROOT), env.get('PYTHONPATH')]))
    env['PYTHONIOENCODING'] = 'utf-8'   # emoji output on Windows consoles and pipes
    return subprocess.run([sys.executable, str(EXAMPLES / name), *args], cwd=str(EXAMPLES),
                          env=env, capture_output=True, text=True, encoding='utf-8', timeout=60)


def test_examples_exist():
    assert len(DOF_EXAMPLES) >= 8, DOF_EXAMPLES


@pytest.mark.parametrize('name', DOF_EXAMPLES)
def test_example_runs_on_sim(name):
    result = run_example(name, '--fast')
    assert result.returncode == 0, result.stdout + result.stderr
    assert '가상 서보' in result.stdout
    assert '🏁' in result.stdout


@pytest.mark.parametrize('name, extra', VARIANTS)
def test_example_variants(name, extra):
    result = run_example(name, '--fast', *extra)
    assert result.returncode == 0, result.stdout + result.stderr
    assert '🏁' in result.stdout


def test_fast_is_refused_for_real_ports():
    # argparse stops before any port is opened, so this never touches hardware.
    result = run_example('dof01_wave.py', '--fast', '--port', 'NOT_A_REAL_PORT')
    assert result.returncode == 2
    assert '--fast' in result.stderr


def test_wrong_servo_count_is_refused():
    result = run_example('dof02_pantilt.py', '--fast', '--ids', '1-3')
    assert result.returncode == 2
    assert '2개' in result.stderr
