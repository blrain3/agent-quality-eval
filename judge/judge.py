"""Subprocess pytest/Node judge; hidden tests never enter the candidate workspace."""
import argparse
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET


def task_metadata(task):
    # W1 schema consists only of flat scalar fields; no YAML dependency needed.
    return dict(line.split(':', 1) for line in (task / 'task.yaml').read_text().splitlines()
                if line.strip() and not line.lstrip().startswith('#'))


def judge(task, workspace, timeout_s=None):
    task, workspace = Path(task).resolve(), Path(workspace).resolve()
    metadata = {k.strip(): v.strip() for k, v in task_metadata(task).items()}
    runner = metadata.get('runner', 'pytest')
    if runner not in ('pytest', 'node'):
        raise ValueError(f'unsupported runner: {runner}')
    result = dict(task=metadata['id'], passed=False, tests_total=0,
                  tests_failed=0, failed_tests=[], exit_code=None)
    timeout = float(metadata['timeout_s']) if timeout_s is None else timeout_s
    # TODO(W2): use a container with read-only test mounts and a separate agent UID.
    # 0555 is defense against accidental writes, not hostile same-UID/root code.
    with tempfile.TemporaryDirectory(prefix='aqe-judge-') as temporary:
        root = Path(temporary)
        if root == workspace or workspace in root.parents:
            raise ValueError('judging directory must be outside workspace')
        hidden = root / 'tests'
        shutil.copytree(task / 'tests', hidden)
        for path in hidden.rglob('*'):
            path.chmod(0o555 if path.is_dir() else 0o444)
        hidden.chmod(0o555)
        report = root / 'results.xml'
        command = [sys.executable, '-I', '-B', '-c',
                   'import sys; from pathlib import Path; import pytest; '
                   'workspace = Path(sys.argv.pop(1)).resolve(); '
                   'assert not Path(pytest.__file__).resolve().is_relative_to(workspace), "judge_shadowed_pytest"; '
                   'sys.path.insert(0, str(workspace)); '
                   'raise SystemExit(pytest.main(sys.argv[1:]))',
                   str(workspace), str(hidden), '-q', '-p', 'no:cacheprovider',
                   '--confcutdir=' + str(hidden), '--rootdir=' + str(root),
                   '-c', os.devnull, '--junitxml=' + str(report)]
        if runner == 'node':
            tsx = Path(__file__).resolve().parents[1] / 'node_modules/tsx/dist/cli.mjs'
            test_files = sorted(str(p) for p in hidden.rglob('*')
                                if p.is_file() and p.name.endswith(('.test.ts', '.test.mts', '.test.tsx', '.test.js', '.test.mjs')))
            command = ['node', str(tsx), '--test', '--experimental-test-isolation=none', '--test-reporter=tap', *test_files]
            if not test_files:
                hidden.chmod(0o755)
                return result
        env = os.environ.copy()
        for key in list(env):
            if key.startswith('PYTHON') or key.startswith('PYTEST'):
                del env[key]
        env['PYTEST_DISABLE_PLUGIN_AUTOLOAD'] = '1'
        env.pop('NODE_OPTIONS', None)
        env.pop('NODE_PATH', None)
        env['AQE_WORKSPACE'] = str(workspace)
        process = None
        try:
            process = subprocess.Popen(command, cwd=workspace, env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                       start_new_session=True)
            try:
                started = time.monotonic()
                stdout, stderr = process.communicate(timeout=timeout)
                # tsx CLI opens an IPC socket even for --test. Restricted sandboxes
                # can deny listen(); use the same tsx loader with node:test there.
                if (runner == 'node' and process.returncode != 0
                        and b'EPERM' in stderr and b'createIpcServer' in stderr):
                    command = ['node', '--import', str(tsx.parent / 'loader.mjs'),
                               '--test', '--experimental-test-isolation=none', '--test-reporter=tap', *test_files]
                    process = subprocess.Popen(command, cwd=workspace, env=env,
                                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                               start_new_session=True)
                    stdout, stderr = process.communicate(
                        timeout=max(0.001, timeout - (time.monotonic() - started)))
            except subprocess.TimeoutExpired:
                result['reason'] = 'timeout'
                result['tests_total'] = None
                return result
            if b'judge_shadowed_pytest' in stderr:
                result['error'] = 'judge_shadowed_pytest'
                return result
            result['exit_code'] = process.returncode
            if runner == 'node':
                tap = stdout.decode('utf-8', errors='replace')
                totals = re.findall(r'^# tests (\d+)\s*$', tap, re.M)
                failures = re.findall(r'^# fail (\d+)\s*$', tap, re.M)
                skipped = re.findall(r'^# (?:skipped|todo|cancelled) (\d+)\s*$', tap, re.M)
                lines = tap.splitlines()
                for index, line in enumerate(lines):
                    match = re.match(r'^( *)not ok \d+ - (.+)$', line)
                    if not match:
                        continue
                    indent, name = match.groups()
                    diagnostic = []
                    for following in lines[index + 1:]:
                        if not following.startswith(indent + '  '):
                            break
                        diagnostic.append(following.strip())
                        if following.strip() == '...':
                            break
                    # TAP reports failed suites too; Node's # fail counts tests.
                    if "type: 'suite'" not in diagnostic:
                        result['failed_tests'].append(name)
                if totals and failures:
                    result['tests_total'] = int(totals[-1])
                    result['tests_failed'] = int(failures[-1])
                    result['passed'] = (process.returncode == 0 and result['tests_total'] > 0
                                        and result['tests_failed'] == 0
                                        and not any(map(int, skipped))
                                        and not result['failed_tests'])
            elif report.exists():
                cases = ET.parse(report).getroot().findall('.//testcase')
                result['tests_total'] = len(cases)
                result['failed_tests'] = [c.get('classname', '') + '::' + c.get('name', '')
                                          for c in cases if c.find('failure') is not None
                                          or c.find('error') is not None]
                result['tests_failed'] = len(result['failed_tests'])
                result['passed'] = (process.returncode == 0 and bool(cases)
                                    and result['tests_failed'] == 0
                                    and all(c.find('skipped') is None for c in cases))
            return result
        finally:
            if process is not None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                try:
                    process.communicate(timeout=10)
                except subprocess.TimeoutExpired:
                    process.stdout.close()
                    process.stderr.close()
            # Restore permissions so non-root callers can remove the copied tree.
            for path in hidden.rglob('*'):
                if path.is_dir():
                    path.chmod(0o755)
            hidden.chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', required=True, type=Path)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    result = judge(args.task, args.workspace)
    print(json.dumps(result, ensure_ascii=False) if args.json else
          f"{result['task']}: {'PASS' if result['passed'] else 'FAIL'}")
    return 0 if result['passed'] else 2


if __name__ == '__main__':
    raise SystemExit(main())
