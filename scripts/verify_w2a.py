"""Verify W2a patches and run the unchanged pytest judge in disposable workspaces."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from judge.judge import judge


def main():
    rows = []
    for task in sorted((ROOT / 'tasks').glob('w2a-*')):
        for variant in ('solution', 'baseline_fail'):
            patch = task / f'{variant}.patch'
            with tempfile.TemporaryDirectory(prefix='w2a-verify-') as tmp:
                workspace = Path(tmp) / 'workspace'
                shutil.copytree(task / 'workspace', workspace)
                subprocess.run(['git', 'apply', '--check', str(patch)], cwd=workspace, check=True)
                subprocess.run(['patch', '--batch', '-p1', '--dry-run', '-i', str(patch)],
                               cwd=workspace, check=True, capture_output=True)
                subprocess.run(['git', 'apply', str(patch)], cwd=workspace, check=True)
                start = time.perf_counter()
                result = judge(task, workspace)
                elapsed = time.perf_counter() - start
                row = dict(variant=variant, elapsed_s=round(elapsed, 4), **result)
                print(json.dumps(row, ensure_ascii=False), flush=True)
                rows.append(row)
                assert elapsed < 5, row
                assert result['tests_total'] > 0 and result['exit_code'] in (0, 1), row
                assert result['passed'] == (variant == 'solution'), row
    return rows


if __name__ == '__main__':
    main()
