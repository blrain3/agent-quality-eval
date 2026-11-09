"""Verify W2b patches and run the Node judge in disposable workspaces."""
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
    tasks = sorted((ROOT / 'tasks').glob('w2b-*'))
    assert len(tasks) == 4
    for task in tasks:
        for variant in ('solution', 'baseline_fail', 'original'):
            patch = task / f'{variant}.patch'
            with tempfile.TemporaryDirectory(prefix='w2b-verify-') as tmp:
                workspace = Path(tmp) / 'workspace'
                shutil.copytree(task / 'workspace', workspace)
                if variant != 'original':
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
                assert not list(workspace.rglob('*.test.*'))
                assert len(result['failed_tests']) == result['tests_failed'], row
                assert result['tests_total'] > 1 and result['exit_code'] in (0, 1), row
                assert result['passed'] == (variant == 'solution'), row
    print('W2b: 4 solution PASS; 4 baseline_fail FAIL; 4 original FAIL', flush=True)
    print(f"Judge elapsed: {min(r['elapsed_s'] for r in rows):.4f}–"
          f"{max(r['elapsed_s'] for r in rows):.4f}s", flush=True)
    return rows


if __name__ == '__main__':
    main()
