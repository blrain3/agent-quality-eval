import json
from pathlib import Path
import subprocess
import sys

import pytest

from judge.judge import judge
from scripts.prepare_run import prepare

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT / 'tasks/demo-000'


@pytest.mark.parametrize('patch,passed,failed', [
    ('solution.patch', True, 0), ('baseline_fail.patch', False, 1),
])
def test_patch_verdict(tmp_path, patch, passed, failed):
    workspace = prepare(TASK, patch=TASK / patch, runs_root=tmp_path)
    result = judge(TASK, workspace)
    assert result['passed'] is passed
    assert result['tests_total'] == 2
    assert result['tests_failed'] == failed
    assert len(result['failed_tests']) == failed
    assert result['exit_code'] == (0 if passed else 1)


def custom_task(tmp_path, body):
    task = tmp_path / 'task'
    (task / 'tests').mkdir(parents=True)
    (task / 'task.yaml').write_text('id: custom\ntimeout_s: 5\n')
    (task / 'tests/test_custom.py').write_text(body)
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    return task, workspace


def test_hidden_tests_outside_workspace_and_readonly(tmp_path):
    task, workspace = custom_task(tmp_path, '''from pathlib import Path
import stat

def test_location():
    hidden = Path(__file__).resolve()
    workspace = Path.cwd().resolve()
    assert workspace not in hidden.parents
    assert stat.S_IMODE(hidden.parent.stat().st_mode) == 0o555
    assert stat.S_IMODE(hidden.stat().st_mode) == 0o444
    assert not (workspace / 'tests').exists()
''')
    assert judge(task, workspace)['passed']
    assert list(workspace.iterdir()) == []


def test_timeout(tmp_path):
    task, workspace = custom_task(tmp_path, 'import time\ntime.sleep(10)\n')
    result = judge(task, workspace, timeout_s=0.2)
    assert result['passed'] is False
    assert result['reason'] == 'timeout'
    assert result['exit_code'] is None


def test_cli_json(tmp_path):
    workspace = prepare(TASK, patch=TASK / 'solution.patch', runs_root=tmp_path)
    completed = subprocess.run([sys.executable, str(ROOT / 'judge/judge.py'),
                                '--task', str(TASK), '--workspace', str(workspace), '--json'],
                               capture_output=True, text=True)
    assert completed.returncode == 0
    assert json.loads(completed.stdout)['passed'] is True


def test_collection_error_rejected(tmp_path):
    task, workspace = custom_task(tmp_path, 'raise RuntimeError("collection failed")\n')
    result = judge(task, workspace)
    assert result['passed'] is False
    assert result['exit_code'] != 0
