import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest
from aqe.cli import FIELDS, ROOT, generate_diff, make_run_id, parser, run_once
from aqe.runtimes.common import execute, redact
from aqe.runtimes import codex, hermes


def args():
    return parser().parse_args(['run', '--task', str(ROOT / 'tasks/w2a-001'),
                                '--runtime', 'codex', '--condition', 'base'])


def test_parser():
    a = args()
    assert (a.repeat, a.timeout, a.budget_usd) == (1, 900, 1.0)
    for value in ('0', '-1', 'nan', 'inf'):
        with pytest.raises(SystemExit):
            parser().parse_args(['run', '--task', 'x', '--runtime', 'codex',
                                 '--condition', 'base', '--timeout', value])


def test_ids():
    first = make_run_id('w2a-001', 'codex', 'base')
    assert first.startswith('w2a-001-codex-base-')
    assert first != make_run_id('w2a-001', 'codex', 'base')
    assert '/' not in first


def test_diff(tmp_path):
    before, after = tmp_path / 'a', tmp_path / 'b'
    before.mkdir(); after.mkdir()
    (before / 'changed').write_text('old')
    (after / 'changed').write_text('new')
    (before / 'removed').write_text('bye\n')
    (after / 'added').write_text('hi\n')
    patch = generate_diff(before, after)
    assert b'No newline at end of file' in patch
    path = tmp_path / 'patch'; path.write_bytes(patch)
    subprocess.run(['git', 'apply', '--no-index', str(path)], cwd=before, check=True)
    assert generate_diff(before, after) == b''


def fake_script(tmp_path, body):
    script = tmp_path / 'fake'
    script.write_text('#!' + sys.executable + '\n' + body)
    script.chmod(0o755)
    return str(script)


def test_record_and_budget(tmp_path, monkeypatch):
    script = fake_script(tmp_path, "print('tokens used 20')\n")
    def adapter(prompt, workspace, directory, timeout):
        result = execute([script], workspace, timeout, prompt)
        result.update(tokens_in=10, tokens_out=10, cost_estimate_usd=2)
        return result
    record = run_once(args(), tmp_path / 'runs', adapter)
    assert set(record) == set(FIELDS)
    assert record['over_budget'] is True
    assert record['runtime_version'] is None
    assert record['provider'] is None
    assert record['diff_bytes'] == 0
    assert record['judge_passed'] is False
    saved = json.loads((tmp_path / 'runs/index.jsonl').read_text())
    assert saved == record
    second = run_once(args(), tmp_path / 'runs', adapter)
    assert second['run_id'] != record['run_id']
    assert len((tmp_path / 'runs/index.jsonl').read_text().splitlines()) == 2


def test_timeout_process_group_and_record(tmp_path):
    pidfile = tmp_path / 'child.pid'
    script = fake_script(tmp_path, 'import subprocess, time\n'
        "p = subprocess.Popen(['sleep', '60'])\n"
        f"open({str(pidfile)!r}, 'w').write(str(p.pid))\n"
        "print('started', flush=True)\ntime.sleep(60)\n")
    a = args(); a.timeout = 0.2
    record = run_once(a, tmp_path / 'runs',
                      lambda prompt, workspace, directory, timeout: execute([script], workspace, timeout))
    assert record['timed_out'] is True
    assert 'runtime_timeout' in record['error']
    assert record['duration_s'] < 5
    pid = int(pidfile.read_text())
    # A reparented zombie is dead but may await PID 1 reaping it.
    status = Path(f'/proc/{pid}/stat')
    assert not status.exists() or status.read_text().split()[2] == 'Z'
    assert record['tokens_in'] is None


def test_codex_adapter(tmp_path, monkeypatch):
    fake_script(tmp_path, "import sys\n"
                "if '--version' in sys.argv: print('codex fake'); raise SystemExit\n"
                "assert sys.argv[-1] == '-'\nassert sys.stdin.read() == 'hello'\n"
                "print('model: fake-model\\ntokens used\\n1,234')\n")
    (tmp_path / 'fake').rename(tmp_path / 'codex')
    monkeypatch.setenv('PATH', str(tmp_path) + os.pathsep + os.environ['PATH'])
    result = codex.run('hello', tmp_path, tmp_path, 2)
    assert result['tokens_total'] == 1234
    assert result['runtime_version'] == 'codex fake'
    assert result['model'] == 'fake-model'
    assert result['provider'] == 'openai'
    assert 'tokens_in' not in result


def test_hermes_adapter(tmp_path, monkeypatch):
    script = fake_script(tmp_path, "import sys, json\n"
        "if '--version' in sys.argv: print('hermes fake'); raise SystemExit\n"
        "if '--help' in sys.argv: print('--usage-file'); raise SystemExit\n"
        "assert sys.argv[1:3] == ['-z', 'hello']\n"
        "p = sys.argv[sys.argv.index('--usage-file') + 1]\n"
        "json.dump({'input_tokens': 12, 'output_tokens': 3, 'estimated_cost_usd': 0.1, 'model': 'fake'}, open(p, 'w'))\n")
    monkeypatch.setattr(hermes, 'BINARY', script)
    result = hermes.run('hello', tmp_path, tmp_path, 2)
    assert result['tokens_in'] == 12
    assert 'cost_estimate_usd' not in result
    assert 'tokens_total' not in result
    assert not (tmp_path / 'usage.json').exists()


@pytest.mark.parametrize('provider', [None, 'openai-codex', ''])
def test_hermes_provider_override(tmp_path, monkeypatch, provider):
    if provider is None:
        monkeypatch.delenv('AQE_HERMES_PROVIDER', raising=False)
    else:
        monkeypatch.setenv('AQE_HERMES_PROVIDER', provider)
    commands = []
    def fake_execute(command, *args, **kwargs):
        commands.append(command)
        return dict(exit_code=0, timed_out=False, output='')
    monkeypatch.setattr(hermes, 'execute', fake_execute)
    monkeypatch.setattr(hermes, 'version', lambda *args, **kwargs: 'fake')
    result = hermes.run('hello', tmp_path, tmp_path, 2)
    command = next(c for c in commands if '-z' in c)
    if provider is None:
        assert '--provider' not in command
    else:
        assert command[command.index('--provider') + 1] == provider
    assert result['provider'] == provider


def test_redact(monkeypatch):
    monkeypatch.setenv('TEST_API_KEY', 'a-private-value')
    assert 'a-private-value' not in redact('error a-private-value')
    assert 'secret-value' not in redact('Authorization: Bearer secret-value')


def test_cli_failure_exit(monkeypatch, capsys):
    from aqe import cli
    monkeypatch.setattr(cli, 'run_once', lambda a: {'error': 'over_budget'})
    assert cli.main(['run', '--task', str(ROOT / 'tasks/w2a-001'), '--runtime', 'codex',
                     '--condition', 'base', '--repeat', '2']) == 2
    assert len(capsys.readouterr().out.splitlines()) == 2


def test_startup_failure_record(tmp_path):
    def missing(*unused):
        raise FileNotFoundError('missing runtime')
    record = run_once(args(), tmp_path / 'runs', missing)
    assert record['exit_code'] is None and record['timed_out'] is None
    assert record['over_budget'] is None and record['cost_usd'] is None
    assert 'runtime_error' in record['error']
    assert (tmp_path / 'runs' / record['run_id'] / 'agent.log').exists()


def test_explicit_total_price(tmp_path, monkeypatch):
    monkeypatch.setenv('AQE_CODEX_TOTAL_USD_PER_MILLION', '100000')
    record = run_once(args(), tmp_path / 'runs', lambda *unused: dict(
        output='', exit_code=0, timed_out=False, tokens_total=20))
    assert record['cost_estimate_usd'] == 2
    assert record['cost_usd'] is None
    assert record['over_budget'] is True


@pytest.mark.parametrize('contaminate', [False, True])
def test_workspace_isolation(tmp_path, monkeypatch, contaminate):
    from aqe import cli
    repo = tmp_path / 'repo'
    task = repo / 'tasks/example'
    (task / 'workspace').mkdir(parents=True)
    (task / 'tests').mkdir()
    (task / 'workspace/value.py').write_text('VALUE = 0\n')
    (task / 'tests/test_value.py').write_text('from value import VALUE\ndef test_value(): assert VALUE == 1\n')
    (task / 'task.yaml').write_text('id: example\nrunner: pytest\ntimeout_s: 10\n')
    (task / 'prompt.md').write_text('Set VALUE to 1.')
    subprocess.run(['git', 'init', str(repo)], check=True, capture_output=True)
    subprocess.run(['git', '-C', str(repo), 'add', '.'], check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-m', 'fixture'], check=True, capture_output=True)
    monkeypatch.setattr(cli, 'ROOT', repo)
    monkeypatch.setenv('AQE_RUN_ROOT', str(tmp_path / 'external-runs'))
    a = args(); a.task = task
    source = task / 'workspace/value.py'
    script = fake_script(tmp_path, "from pathlib import Path\nimport sys\n"
                         "assert str(Path.cwd()) in sys.stdin.read()\n"
                         "Path('value.py').write_text('VALUE = 1\\n')\n" +
                         (f"Path({str(source)!r}).write_text('VALUE = 1\\n')\n" if contaminate else ''))
    def adapter(prompt, workspace, directory, timeout):
        assert workspace.is_absolute() and repo not in workspace.parents
        return execute([script], workspace, timeout, prompt)
    record = run_once(a, adapter=adapter)
    assert record['contaminated'] is contaminate
    assert record['judge_passed'] is (not contaminate)
    assert record['tests_failed'] == 0
    assert record['diff_bytes'] > 0
    assert record['tokens_total'] is None
    assert record['cost_estimate_usd'] is None
    assert record['contaminated_paths'] == (['tasks/example/workspace/value.py'] if contaminate else [])
    directory = tmp_path / 'external-runs' / record['run_id']
    assert (directory / 'baseline/value.py').read_text() == 'VALUE = 0\n'
    assert (directory / 'baseline/value.py').stat().st_mode & 0o222 == 0
    if not contaminate:
        assert source.read_text() == 'VALUE = 0\n'


def test_version_first_line(tmp_path):
    from aqe.runtimes.common import version
    script = fake_script(tmp_path, "print('hermes 1.2.3\\nUp to date')\n")
    assert version(script, tmp_path) == 'hermes 1.2.3'
    script = fake_script(tmp_path, "print('Up to date')\n")
    assert version(script, tmp_path) is None


def test_reject_repository_run_root():
    with pytest.raises(ValueError, match='outside'):
        run_once(args(), ROOT / 'runs')


@pytest.mark.parametrize('fail', [False, True])
def test_hermes_fault_provider(tmp_path, monkeypatch, fail):
    config = 'providers:\n  aqe-fault:\n    base_url: http://127.0.0.1:17863/v1\n'
    (tmp_path / 'config.yaml').write_text(config)
    monkeypatch.setenv('HERMES_HOME', str(tmp_path))
    monkeypatch.setenv('AQE_HERMES_MODEL', 'test-model')
    commands = []
    def fake_execute(command, cwd, timeout, **kwargs):
        assert kwargs.get('env') is None
        assert os.environ['HERMES_HOME'] == str(tmp_path)
        assert '--base-url' not in command
        commands.append(command)
        if fail and '-z' in command:
            raise OSError('fake launch failure')
        return dict(exit_code=0, timed_out=False, output='fake')
    monkeypatch.setattr(hermes, 'execute', fake_execute)
    monkeypatch.setattr('aqe.runtimes.common.execute', fake_execute)
    if fail:
        with pytest.raises(OSError):
            hermes.run('hello', tmp_path, tmp_path, 2, hermes.FAULT_URL)
    else:
        hermes.run('hello', tmp_path, tmp_path, 2, hermes.FAULT_URL)
    command = next(c for c in commands if '-z' in c)
    assert command == [hermes.BINARY, '-z', 'hello', '--in', str(tmp_path),
                       '--provider', 'aqe-fault', '--model', 'test-model']
    assert (tmp_path / 'config.yaml').read_text() == config


@pytest.mark.parametrize('config', [None, 'providers:\n  workbuddy2api-la:\n    name: aqe-fault\n'])
def test_hermes_missing_provider(tmp_path, monkeypatch, config):
    monkeypatch.setenv('HERMES_HOME', str(tmp_path))
    if config is not None:
        (tmp_path / 'config.yaml').write_text(config)
    monkeypatch.setattr(hermes, 'execute', lambda *a, **k: pytest.fail('must not launch Hermes'))
    with pytest.raises(ValueError, match='manually add.*docs/W5-FEASIBILITY.md'):
        hermes.run('hello', tmp_path, tmp_path, 2, hermes.FAULT_URL)
    assert (tmp_path / 'config.yaml').exists() is (config is not None)
    if config is not None:
        assert (tmp_path / 'config.yaml').read_text() == config


@pytest.mark.parametrize('count', [0, 2])
def test_missing_injection_cli_exit(tmp_path, monkeypatch, count):
    from aqe import cli
    original = cli.run_once
    class Proxy:
        def __init__(self, *args, **kwargs):
            assert kwargs['port'] == 17863
            self.faults = [{}] * count
            self.url = 'http://127.0.0.1:17863'
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def summary(self):
            return dict(fault_injected=bool(count), fault_retries_observed=0, streaming_requests=0)
    monkeypatch.setattr('aqe.faults.proxy.FaultProxy', Proxy)
    monkeypatch.setattr(cli, 'judge', lambda *args: dict(passed=True, tests_total=11, tests_failed=0))
    def adapter(prompt, workspace, directory, timeout, fault_url=None):
        return dict(exit_code=0, timed_out=False, output='')
    records = []
    def run(a):
        record = original(a, tmp_path / 'runs', adapter)
        records.append(record)
        return record
    monkeypatch.setattr(cli, 'run_once', run)
    assert cli.main(['run', '--task', str(ROOT / 'tasks/w2a-001'), '--runtime', 'hermes',
                     '--condition', 'rate_limit', '--inject-at', '100', '--inject-target', 'stream']) == 2
    assert 'fault_injection_count_mismatch' in records[0]['error']
    assert records[0]['streaming_requests'] == 0
    if count == 0:
        assert 'fault_not_injected' in records[0]['error']
