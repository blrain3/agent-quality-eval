"""Verify both the accepted and rejected demo patches."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from judge.judge import judge
from scripts.prepare_run import prepare


def main():
    task = ROOT / 'tasks/demo-000'
    for patch, expected in [('solution.patch', True), ('baseline_fail.patch', False)]:
        workspace = prepare(task, patch=task / patch)
        print(f'{patch}: {workspace}', flush=True)
        result = judge(task, workspace)
        print(json.dumps(result), flush=True)
        # A broken judge or collection failure must not count as a valid rejection.
        if (result['passed'] is not expected or result['tests_total'] != 2
                or result['tests_failed'] != (0 if expected else 1)
                or result['exit_code'] != (0 if expected else 1)):
            return 1
        print('PASS' if expected else 'FAIL (expected)', flush=True)
    print('DEMO OK')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
