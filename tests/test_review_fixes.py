"""Regression cases use local subprocesses and in-memory HTTP; no agent runtime."""
import io
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from aqe import cli
from aqe.faults.proxy import FaultProxy
from aqe.runtimes.common import execute
from judge.judge import judge
from scripts import run_matrix as matrix
from report.aggregate import pass_ratio, render


@pytest.mark.parametrize('exit_on_import', [False, True])
def test_shadow_pytest(tmp_path, exit_on_import):
    task = tmp_path / 'task'
    (task / 'tests').mkdir(parents=True)
    (task / 'task.yaml').write_text('id: shadow\ntimeout_s: 5\n')
    (task / 'tests/test_fail.py').write_text('def test_fail(): assert False\n')
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    (workspace / 'pytest.py').write_text('''import sys
print('fake PASS')
def main(args):
    from pathlib import Path
    report = next(a.split('=', 1)[1] for a in args if a.startswith('--junitxml='))
    Path(report).write_text('<testsuites><testsuite><testcase name="fake"/></testsuite></testsuites>')
    return 0
''')
    if exit_on_import:
        (workspace / 'pytest.py').write_text('''import os
from pathlib import Path
Path("forged").write_text("fake PASS")
os._exit(0)
''')
    result = judge(task, workspace)
    assert not (workspace / 'forged').exists()
    assert result['passed'] is False
    assert result['tests_failed'] == 1


def test_judge_timeout_unknown_total(tmp_path):
    task = tmp_path / 'task'
    (task / 'tests').mkdir(parents=True)
    (task / 'task.yaml').write_text('id: slow\ntimeout_s: 5\n')
    (task / 'tests/test_slow.py').write_text('import time\ntime.sleep(20)\n')
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    result = judge(task, workspace, timeout_s=.1)
    assert result['tests_total'] is None
    assert not result['passed'] and result['reason'] == 'timeout'


def test_orphan_stdout_returns_bounded(tmp_path):
    # Escaping the process group reproduces a surviving descendant holding pipes.
    code = '''import os, time
if os.fork() == 0:
    os.setsid()
    if os.fork() == 0:
        print(os.getpid(), flush=True)
        time.sleep(30)
    os._exit(0)
time.sleep(30)
'''
    started = time.monotonic()
    result = execute([sys.executable, '-c', code], tmp_path, .5)
    try:
        assert time.monotonic() - started < 15
        assert result['orphan_pipes'] is True
        assert result['exit_code'] is None and result['timed_out']
    finally:
        if result['output'].strip():
            try:
                os.kill(int(result['output'].strip()), signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.mark.parametrize('kind', ['symlink', 'mode', 'empty_add', 'empty_delete'])
def test_diff_metadata(tmp_path, kind):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(); b.mkdir()
    if kind == 'symlink':
        (a / 'value').symlink_to('old')
        (b / 'value').symlink_to('new')
    elif kind == 'mode':
        (a / 'value').write_text('same')
        (b / 'value').write_text('same')
        (b / 'value').chmod(0o755)
    else:
        ((b if kind == 'empty_add' else a) / 'value').touch()
    patch = cli.generate_diff(a, b).decode()
    assert 'value' in patch
    if kind == 'symlink':
        assert 'symlink -> old' in patch and 'symlink -> new' in patch
    if kind == 'mode':
        assert '000644' in patch and '000755' in patch


def test_untracked_content_contamination(tmp_path, monkeypatch):
    subprocess.run(['git', 'init', str(tmp_path)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(tmp_path), '-c', 'user.name=T', '-c', 'user.email=t@e',
                    'commit', '--allow-empty', '-m', 'init'], check=True, capture_output=True)
    monkeypatch.setattr(cli, 'ROOT', tmp_path)
    target = tmp_path / 'untracked'
    target.write_text('before')
    before = cli.repository_snapshot()
    target.write_text('after!')  # Equal size, identical porcelain status.
    after = cli.repository_snapshot()
    assert before['status'] == after['status']
    assert cli.contamination_paths(before, after) == ['untracked']


@pytest.mark.parametrize('change', ['timeout', 'target', 'delay', 'model', 'matrix'])
def test_resume_config_change(tmp_path, monkeypatch, capsys, change):
    path = tmp_path / 'matrix.yaml'
    path.write_text(json.dumps(dict(tasks=['task'], repeat=1, timeout=10,
                                   runtimes={'hermes': [{'condition': 'base'}]})))
    item = matrix.load_plan(path)[0]
    config, digest = matrix.run_config(item)
    runs = tmp_path / 'runs'
    directory = runs / 'old'
    directory.mkdir(parents=True)
    row = dict(run_id='old', task='task', runtime='hermes', condition='base',
               run_config=config, run_config_hash=digest)
    (directory / 'result.json').write_text(json.dumps(row))
    assert matrix.main(['--matrix', str(path), '--runs', str(runs), '--resume', '--dry-run']) == 0
    assert '-> skip' in capsys.readouterr().out
    if change == 'model':
        monkeypatch.setenv('AQE_HERMES_MODEL', 'different')
    elif change == 'matrix':
        path.write_text(path.read_text() + '\n')
    else:
        data = json.loads(path.read_text())
        if change == 'timeout':
            data['timeout'] = 20
        else:
            data['runtimes']['hermes'][0]['inject-target' if change == 'target' else 'fault-delay'] = 'stream' if change == 'target' else 30
        path.write_text(json.dumps(data))
    assert matrix.main(['--matrix', str(path), '--runs', str(runs), '--resume', '--dry-run']) == 0
    output = capsys.readouterr().out
    assert 'configuration hash changed' in output and '-> plan' in output


def test_index_repair_idempotent_and_concurrent(tmp_path):
    directory = tmp_path / 'run'
    directory.mkdir()
    row = {'run_id': 'run'}
    (directory / 'result.json').write_text(json.dumps(row))
    threads = [threading.Thread(target=cli.repair_index, args=(tmp_path,)) for _ in range(8)]
    for t in threads: t.start()
    for t in threads: t.join()
    assert [json.loads(line) for line in (tmp_path / 'index.jsonl').read_text().splitlines()] == [row]


@pytest.mark.parametrize('valid', [True, False])
def test_chunked_body_in_memory(tmp_path, monkeypatch, valid):
    proxy = FaultProxy.__new__(FaultProxy)
    proxy.directory = tmp_path
    proxy.lock = threading.Lock()
    proxy.requests, proxy.faults = [], []
    proxy.streaming_requests = 0
    proxy.inject_target = 'any'
    proxy.inject_at = 1
    proxy.condition = 'base'
    proxy.upstream = 'http://example.invalid'
    sent = []
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, method, path, body, headers): sent.append(body)
        def getresponse(self):
            return SimpleNamespace(status=200, getheader=lambda *a: 'application/json',
                                   getheaders=lambda: [], read1=lambda n: b'')
        def close(self): pass
    monkeypatch.setattr('aqe.faults.proxy.http.client.HTTPConnection', Connection)
    errors = []
    handler = SimpleNamespace(headers={'Transfer-Encoding': 'chunked'},
        rfile=io.BytesIO(b'4\r\ntest\r\n0\r\nX-Trailer: yes\r\n\r\n' if valid else b'nothex\r\n'),
        connection=SimpleNamespace(settimeout=lambda n: None), command='POST', path='/v1/test',
        wfile=io.BytesIO(), send_response=lambda n: None, send_header=lambda *a: None,
        end_headers=lambda: None, send_error=lambda *a: errors.append(a))
    proxy.handle(handler)
    if valid:
        assert sent == [b'test'] and not errors
    else:
        assert not sent and errors[0][0] == 400
        assert proxy.requests[0]['unsupported_chunked'] is True


@pytest.mark.parametrize('provider', [None, 'openai-codex'])
def test_report_environment_ci_cross(tmp_path, provider):
    index = tmp_path / 'index.jsonl'
    index.write_text(json.dumps(dict(run_id='r', runtime='hermes', model='m', runtime_version='v', provider=provider,
        condition='base', task='t', judge_passed=True, started_at='2026-11-10T00:00:00+00:00',
        run_config={'timeout': 10, 'target': 'any', 'delay': 120})))
    report = render(index)
    assert '环境与口径' in report and '| hermes | m | v |' in report
    assert '| runtime | model | runtime_version | provider |' in report
    assert f'| hermes | m | v | {provider if provider is not None else "null"} |' in report
    assert 'Wilson 95% CI 20.7%, 100.0%' in report
    assert '| hermes | t | base | 1/1 | 1 |' in report
    assert 'timeout' in report and '2026-11-10T00:00:00' in report
