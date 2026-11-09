"""Node runner integration checks, using the installed tsx and system Node."""
import pytest

from judge.judge import judge


def node_task(tmp_path, body):
    task = tmp_path / 'task'
    hidden = task / 'tests'
    hidden.mkdir(parents=True)
    (task / 'task.yaml').write_text('id: node-custom\nrunner: node\ntimeout_s: 4\n')
    (hidden / 'custom.test.mts').write_text(body)
    workspace = tmp_path / 'workspace'
    workspace.mkdir()
    return task, workspace


def test_node_counts_names_and_hidden_permissions(tmp_path):
    task, workspace = node_task(tmp_path, '''
import test from 'node:test'
import assert from 'node:assert/strict'
import { statSync, readdirSync } from 'node:fs'
test('isolation', () => {
 assert.equal(statSync(new URL(import.meta.url)).mode & 0o777, 0o444)
 assert.equal(statSync(new URL('.', import.meta.url)).mode & 0o777, 0o555)
 assert.ok(!new URL(import.meta.url).pathname.startsWith(process.env.AQE_WORKSPACE + '/'))
 assert.deepEqual(readdirSync(process.env.AQE_WORKSPACE!), [])
})
test('deliberate failure', () => assert.equal(1, 2))
''')
    result = judge(task, workspace)
    assert result == dict(task='node-custom', passed=False, tests_total=2,
                         tests_failed=1, failed_tests=['deliberate failure'], exit_code=1)
    assert list(workspace.iterdir()) == []


@pytest.mark.parametrize('body,passed,total,failed', [
    ("import test from 'node:test'; test('works', () => {})", True, 1, 0),
    ("import test from 'node:test'; test.skip('skip', () => {})", False, 1, 0),
    ("import test from 'node:test'; test.todo('todo')", False, 1, 0),
    ('throw new Error("cannot collect")', False, 1, 1),
])
def test_node_verdicts(tmp_path, body, passed, total, failed):
    task, workspace = node_task(tmp_path, body)
    result = judge(task, workspace)
    assert result['passed'] is passed
    assert result['tests_total'] == total
    assert result['tests_failed'] == failed


def test_node_timeout(tmp_path):
    task, workspace = node_task(tmp_path, 'await new Promise(resolve => setTimeout(resolve, 10000))')
    result = judge(task, workspace, timeout_s=0.3)
    assert result['passed'] is False
    assert result['reason'] == 'timeout'
    assert result['exit_code'] is None


def test_unknown_runner(tmp_path):
    task, workspace = node_task(tmp_path, '')
    (task / 'task.yaml').write_text('id: custom\nrunner: invalid\ntimeout_s: 4\n')
    with pytest.raises(ValueError, match='unsupported runner'):
        judge(task, workspace)


def test_node_missing_tests(tmp_path):
    task, workspace = node_task(tmp_path, '')
    (task / 'tests/custom.test.mts').unlink()
    result = judge(task, workspace)
    assert not result['passed']
    assert result['tests_total'] == 0


def test_node_nested_suite_counts(tmp_path):
    task, workspace = node_task(tmp_path, """
import { describe, it } from 'node:test'
describe('suite', () => {
 it('works', () => {})
 it('broken', () => { throw new Error('bad') })
})
""")
    result = judge(task, workspace)
    assert not result['passed']
    assert result['tests_total'] == 2
    assert result['tests_failed'] == 1
    assert result['failed_tests'] == ['broken']
