import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from scripts import run_matrix as matrix
from report.aggregate import render, read_rows, main as report_main


def config(tmp_path, **changes):
    data = dict(tasks=['tasks/example'], repeat=2, timeout=12,
                runtimes={'hermes': [{'condition': 'base'}]})
    data.update(changes)
    path = tmp_path / 'matrix.yaml'
    path.write_text(json.dumps(data))
    return path


def test_shipped_matrix():
    plan = matrix.load_plan(matrix.ROOT / 'matrix.yaml')
    assert len(plan) == 96
    assert sum(r['runtime'] == 'hermes' for r in plan) == 64
    assert sum(r['runtime'] == 'codex' for r in plan) == 32
    assert all(r['target'] == 'stream' for r in plan if r['condition'] == 'stream_drop')


@pytest.mark.parametrize('changes', [dict(repeat=0), dict(repeat=True), dict(timeout=float('nan')),
    dict(tasks=['x', 'x']), dict(runtimes={'codex': [{'condition': 'rate_limit'}]}),
    dict(runtimes={'codex': [{'condition': 'stream_drop'}]}),
    dict(runtimes={'hermes': [{'condition': 'stream_drop'}]})])
def test_invalid_config(tmp_path, changes):
    with pytest.raises(ValueError):
        matrix.load_plan(config(tmp_path, **changes))


def save(runs, rid, **changes):
    row = dict(run_id=rid, task='example', runtime='hermes', condition='base',
               judge_passed=True, error=None, duration_s=10, tokens_total=20, diff_bytes=4)
    row.update(changes)
    directory = runs / rid
    directory.mkdir(parents=True)
    (directory / 'result.json').write_text(json.dumps(row))
    return row


def test_resume_and_continue(tmp_path, monkeypatch, capsys):
    runs = tmp_path / 'runs'
    plan_path = config(tmp_path, repeat=3)
    digest = matrix.run_config(matrix.load_plan(plan_path)[0])[1]
    save(runs, 'example-hermes-base-001', judge_passed=False, error='judge_failed', run_config_hash=digest)
    (runs / 'incomplete').mkdir()
    calls = []
    def fake(cmd, **kwargs):
        calls.append(cmd)
        assert kwargs['env']['AQE_RUN_ROOT'] == str(runs)
        return SimpleNamespace(returncode=2, stdout=json.dumps(dict(judge_passed=False)), stderr='')
    monkeypatch.setattr(matrix.subprocess, 'run', fake)
    args = ['--matrix', str(config(tmp_path, repeat=3)), '--runs', str(runs), '--resume']
    assert matrix.main(args) == 2
    assert len(calls) == 2
    assert 'success=0 failed=2 skipped=1' in capsys.readouterr().out
    assert matrix.main(args + ['--dry-run']) == 0
    assert len(calls) == 2
    output = capsys.readouterr().out
    assert '#1 -> skip' in output and '#2 -> plan' in output


def test_launch_error_continues(tmp_path, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise OSError('fake launch error')
    monkeypatch.setattr(matrix.subprocess, 'run', fail)
    assert matrix.main(['--matrix', str(config(tmp_path)), '--runs', str(tmp_path / 'runs')]) == 2
    assert 'failed=2' in capsys.readouterr().out


def test_aggregate_null_failures_and_injection(tmp_path):
    rows = [save(tmp_path, 'a', condition='timeout', tokens_total=None, duration_s=None,
                 judge_passed=False, error='judge_failed'),
            save(tmp_path, 'b', condition='timeout', streaming_requests=3),
            save(tmp_path, 'c', runtime='codex', condition='timeout', judge_passed=None)]
    (tmp_path / 'a/judge.json').write_text(json.dumps({'failed_tests': ['test_edge']}))
    (tmp_path / 'a/faults.jsonl').write_text(json.dumps(dict(retry_same_request=False, retry_any=True)) + '\n')
    (tmp_path / 'b/faults.jsonl').write_text(json.dumps(dict(retry_same_request=True, retry_any=True)) + '\n')
    (tmp_path / 'c/faults.jsonl').write_text(json.dumps(dict(retry_same_request=None, retry_any=None)) + '\n')
    index = tmp_path / 'index.jsonl'
    index.write_text('\n'.join(map(json.dumps, rows)))
    report = render(index)
    assert 'a → c' in report and '生成时间（UTC）' in report
    assert '| hermes | None | timeout | 2 | 1/2 (50.0%) [Wilson 95% CI' in report
    assert '10.00 (n=1)' in report
    assert '20.00 (n=1)' in report and 'test_edge' in report
    assert '| hermes | timeout | tokens_total | 1/2 (50.0%) |' in report
    assert '| hermes | timeout | 2 | 1/2 (50.0%) | 2/2 (100.0%) | 3 (n=1/2)' in report
    assert 'null (0/0)' in report and 'c/judge.json' in report
    out = tmp_path / 'docs/report.md'
    assert report_main(['--index', str(index), '--out', str(out)]) == 0
    assert out.exists()
    index.write_text(json.dumps(rows[0]) + '\n' + json.dumps(rows[0]))
    with pytest.raises(ValueError, match='duplicate'):
        read_rows(index)


def test_empty_report(tmp_path):
    index = tmp_path / 'index.jsonl'
    index.touch()
    assert '记录数：0' in render(index)


def test_success_and_resume_by_run_id(tmp_path, monkeypatch, capsys):
    runs = tmp_path / 'runs'
    plan_path = config(tmp_path, repeat=3)
    plan = matrix.load_plan(plan_path)
    save(runs, 'z', run_config_hash=matrix.run_config(plan[1])[1])
    save(runs, 'a', run_config_hash=matrix.run_config(plan[0])[1])
    assert [r['run_id'] for r in matrix.completed(runs)[('example', 'hermes', 'base')]] == ['a', 'z']
    calls = []
    def fake(cmd, **kwargs):
        calls.append(cmd)
        return SimpleNamespace(returncode=0, stdout=json.dumps(dict(run_id='new', judge_passed=True,
                               error=None, duration_s=2, tokens_total=10)), stderr='')
    monkeypatch.setattr(matrix.subprocess, 'run', fake)
    assert matrix.main(['--matrix', str(config(tmp_path, repeat=3)), '--runs', str(runs), '--resume']) == 0
    assert len(calls) == 1
    assert 'success=1 failed=0 skipped=2' in capsys.readouterr().out
