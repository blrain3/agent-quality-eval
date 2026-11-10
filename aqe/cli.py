"""Run one fixed task in an independent candidate workspace."""
import argparse
from datetime import datetime, timezone
import difflib
import hashlib
import fcntl
import stat
import subprocess
import importlib
import json
import math
import os
from pathlib import Path
import shutil
import time
import uuid
from judge.judge import judge
from aqe.runtimes.common import redact

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('run_id task runtime runtime_version model provider condition started_at duration_s exit_code '
          'timed_out tokens_in tokens_out tokens_total cost_usd judge_passed tests_total tests_failed '
          'orphan_pipes run_config run_config_hash diff_bytes error over_budget cost_estimate_usd contaminated contaminated_paths '
          'repo_head_before repo_head_after fault_injected fault_retries_observed streaming_requests').split()


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('must be finite and positive')
    return number


def parser():
    p = argparse.ArgumentParser(prog='aqe')
    sub = p.add_subparsers(dest='command', required=True)
    run = sub.add_parser('run')
    run.add_argument('--task', type=Path, required=True)
    run.add_argument('--runtime', choices=('hermes', 'codex'), required=True)
    run.add_argument('--condition', choices=('base', 'rate_limit', 'timeout', 'stream_drop'), required=True)
    run.add_argument('--inject-at', type=int, default=1)
    run.add_argument('--inject-target', choices=('any', 'stream'), default='any')
    run.add_argument('--fault-delay', type=positive, default=120)
    run.add_argument('--fault-upstream', default='http://127.0.0.1:7863/v1')
    run.add_argument('--repeat', type=int, default=1)
    run.add_argument('--timeout', type=positive, default=900)
    run.add_argument('--budget-usd', type=positive, default=1.0)
    return p


def make_run_id(task, runtime, condition):
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    return f'{task}-{runtime}-{condition}-{stamp}-{uuid.uuid4().hex[:8]}'


def generate_diff(before, after, before_modes=None):
    def files(root):
        return {p.relative_to(root): p for p in root.rglob('*')
                if (p.is_file() or p.is_symlink()) and not any(
                    part in ('.git', '__pycache__', '.pytest_cache') for part in p.relative_to(root).parts)}
    old, new = files(before), files(after)
    chunks = []
    for name in sorted(old.keys() | new.keys()):
        for label, entries in (('old', old), ('new', new)):
            if name in entries:
                path = entries[name]
                mode = (before_modes[name] if label == 'old' and before_modes is not None
                        else stat.S_IMODE(path.lstat().st_mode))
                other = new if label == 'old' else old
                other_mode = (before_modes[name] if label == 'new' and before_modes is not None and name in other
                              else stat.S_IMODE(other[name].lstat().st_mode) if name in other else None)
                if mode != other_mode:
                    chunks.append(f'{label} mode {mode:06o} {name}\n')
        if any(name in entries and entries[name].is_symlink() for entries in (old, new)):
            if (name in old and name in new and old[name].is_symlink() and new[name].is_symlink()
                    and os.readlink(old[name]) == os.readlink(new[name])):
                continue
            for label, entries in (('a', old), ('b', new)):
                if name in entries:
                    path = entries[name]
                    value = 'symlink -> ' + os.readlink(path) if path.is_symlink() else 'regular file'
                    chunks.append(f'{label}/{name}: {value}\n')
            continue
        a = old[name].read_bytes() if name in old else b''
        b = new[name].read_bytes() if name in new else b''
        if a == b:
            if (name in old) != (name in new):
                chunks.append(f'empty file {"deleted" if name in old else "added"}: {name}\n')
            continue
        if b'\0' in a or b'\0' in b:
            chunks.append(f'Binary files a/{name} and b/{name} differ\n')
            continue
        # Preserve arbitrary byte content and the no-final-newline marker.
        lines = difflib.unified_diff(a.decode('utf-8', 'surrogateescape').splitlines(True),
                                    b.decode('utf-8', 'surrogateescape').splitlines(True),
                                    fromfile=f'a/{name}' if name in old else '/dev/null',
                                    tofile=f'b/{name}' if name in new else '/dev/null')
        for line in lines:
            chunks.append(line if line.endswith('\n') else line + '\n\\ No newline at end of file\n')
    return ''.join(chunks).encode('utf-8', 'surrogateescape')


def repository_snapshot():
    """Read-only Git state and tracked content, including already-dirty files."""
    def git(*args):
        return subprocess.check_output(['git', '-C', str(ROOT), *args])
    status = git('status', '--porcelain=v1', '-z', '--untracked-files=all')
    entries = status.split(b'\0')
    states = {}
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if not entry:
            continue
        states[os.fsdecode(entry[3:])] = entry[:2].decode('ascii')
        if b'R' in entry[:2] or b'C' in entry[:2]:
            states[os.fsdecode(entries[i])] = entry[:2].decode('ascii')
            i += 1
    contents = {}
    for raw in git('ls-files', '-z').split(b'\0'):
        if not raw:
            continue
        name = os.fsdecode(raw)
        path = ROOT / name
        if path.is_symlink():
            contents[name] = ('link', os.readlink(path))
        elif path.is_file():
            contents[name] = (path.stat().st_mode, hashlib.sha256(path.read_bytes()).hexdigest())
        else:
            contents[name] = None
    for raw in git('ls-files', '--others', '--exclude-standard', '-z').split(b'\0'):
        if not raw:
            continue
        name = os.fsdecode(raw)
        path = ROOT / name
        if path.is_symlink():
            contents[name] = ('link', os.readlink(path))
        elif path.is_file():
            contents[name] = (path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())
    return dict(head=git('rev-parse', 'HEAD').decode().strip(),
                status=os.fsdecode(status), states=states, contents=contents)


def contamination_paths(before, after):
    paths = set()
    for key in ('states', 'contents'):
        paths.update(name for name in before[key].keys() | after[key].keys()
                     if before[key].get(name) != after[key].get(name))
    if before['head'] != after['head']:
        paths.add('.git/HEAD')
    return sorted(paths)


def run_once(args, runs=None, adapter=None):
    task = args.task.resolve()
    runs = Path(os.environ.get('AQE_RUN_ROOT', '~/.cache/aqe/runs')) if runs is None else Path(runs)
    runs = runs.expanduser().resolve()
    if runs == ROOT or ROOT in runs.parents:
        raise ValueError('run root must be outside the repository')
    before = repository_snapshot()
    run_id = make_run_id(task.name, args.runtime, args.condition)
    directory = runs / run_id
    directory.mkdir(parents=True)
    workspace = directory / 'workspace'
    shutil.copytree(task / 'workspace', workspace, symlinks=True)
    baseline = directory / 'baseline'
    shutil.copytree(workspace, baseline, symlinks=True)
    before_modes = {p.relative_to(baseline): stat.S_IMODE(p.lstat().st_mode)
                    for p in baseline.rglob('*')}
    for path in baseline.rglob('*'):
        if not path.is_symlink():
            path.chmod(0o555 if path.is_dir() else 0o444)
    baseline.chmod(0o555)
    (directory / 'repo-before.json').write_text(json.dumps(before, ensure_ascii=True) + '\n')
    record = dict.fromkeys(FIELDS)
    record.update(run_id=run_id, task=task.name, runtime=args.runtime, condition=args.condition,
                  started_at=datetime.now(timezone.utc).isoformat())
    record['run_config'] = json.loads(os.environ['AQE_MATRIX_CONFIG']) if 'AQE_MATRIX_CONFIG' in os.environ else dict(
        timeout=args.timeout, target=args.inject_target, delay=args.fault_delay, inject_at=args.inject_at,
        upstream=args.fault_upstream, model_env={k: v for k, v in os.environ.items() if 'MODEL' in k.upper()})
    record['run_config_hash'] = os.environ.get('AQE_MATRIX_CONFIG_HASH') or hashlib.sha256(
        json.dumps(record['run_config'], sort_keys=True).encode()).hexdigest()
    (directory / 'faults.jsonl').touch()
    started = time.monotonic()
    errors = []
    try:
        adapter = adapter or importlib.import_module('aqe.runtimes.' + args.runtime).run
        prompt = (f'Working directory: {workspace}\n'
                  'You may modify files only inside this directory. Do not access any other paths.\n\n'
                  + (task / 'prompt.md').read_text())
        if args.condition == 'base':
            result = adapter(prompt, workspace, directory, args.timeout)
        else:
            from aqe.faults.proxy import FaultProxy
            if args.runtime == 'codex' and args.condition != 'timeout':
                raise ValueError('Codex ChatGPT requires MITM for ' + args.condition)
            with FaultProxy(directory, args.condition, args.inject_at,
                            args.fault_upstream if args.runtime == 'hermes' else None,
                            args.fault_delay, port=17863 if args.runtime == 'hermes' else 0,
                            inject_target=args.inject_target) as proxy:
                try:
                    result = adapter(prompt, workspace, directory, args.timeout, fault_url=proxy.url)
                finally:
                    record.update(proxy.summary())
                    if len(proxy.faults) != 1:
                        errors.append('fault_injection_count_mismatch')
                    if not record['fault_injected']:
                        errors.append('fault_not_injected')
        (directory / 'agent.log').write_text(redact(result.pop('output', '')))
        record.update({k: v for k, v in result.items() if k in record})
        if record['timed_out']:
            errors.append('runtime_timeout')
        elif record['exit_code'] != 0:
            errors.append('runtime_exit')
    except Exception as exc:
        errors.append('runtime_error: ' + redact(str(exc)))
        (directory / 'agent.log').touch(exist_ok=True)
    record['duration_s'] = round(time.monotonic() - started, 3)
    # Capture the candidate before judge imports can create artifacts.
    patch = generate_diff(baseline, workspace, before_modes)
    (directory / 'diff.patch').write_bytes(patch)
    record['diff_bytes'] = len(patch)
    try:
        judged = judge(task, workspace)
        (directory / 'judge.json').write_text(json.dumps(judged, ensure_ascii=False) + '\n')
        record.update(judge_passed=judged['passed'], tests_total=judged['tests_total'],
                      tests_failed=judged['tests_failed'])
        if not judged['passed']:
            errors.append(judged.get('error') or 'judge_' + judged.get('reason', 'failed'))
    except Exception as exc:
        errors.append('judge_error: ' + redact(str(exc)))
    after = repository_snapshot()
    (directory / 'repo-after.json').write_text(json.dumps(after, ensure_ascii=True) + '\n')
    changed = contamination_paths(before, after)
    record.update(contaminated=bool(changed or before['status'] != after['status']),
                  contaminated_paths=changed, repo_head_before=before['head'], repo_head_after=after['head'])
    if record['contaminated']:
        record['judge_passed'] = False
        errors.append('repository_contaminated')
    # Optional explicit rates, USD per million tokens. Never invent prices.
    rates = [os.environ.get('AQE_' + args.runtime.upper() + '_' + side + '_USD_PER_MILLION')
             for side in ('INPUT', 'OUTPUT')]
    if all(x is not None for x in rates) and all(record[k] is not None for k in ('tokens_in', 'tokens_out')):
        try:
            prices = [float(x) for x in rates]
            if not all(math.isfinite(x) and x >= 0 for x in prices):
                raise ValueError('invalid token prices')
            record['cost_estimate_usd'] = sum(record[k] * price / 1e6 for k, price in zip(('tokens_in', 'tokens_out'), prices))
        except ValueError:
            errors.append('invalid_cost_rates')
    total_rate = os.environ.get('AQE_' + args.runtime.upper() + '_TOTAL_USD_PER_MILLION')
    if record['cost_estimate_usd'] is None and total_rate is not None and record['tokens_total'] is not None:
        try:
            rate = float(total_rate)
            if not math.isfinite(rate) or rate < 0:
                raise ValueError('invalid total rate')
            record['cost_estimate_usd'] = record['tokens_total'] * rate / 1e6
        except ValueError:
            errors.append('invalid_cost_rates')
    cost = record['cost_usd'] if record['cost_usd'] is not None else record['cost_estimate_usd']
    if cost is not None:
        record['over_budget'] = cost > args.budget_usd
        if record['over_budget']:
            errors.append('over_budget')
    record['error'] = '; '.join(errors) or None
    (directory / 'result.json').write_text(json.dumps(record, ensure_ascii=False) + '\n')
    append_index(runs, [record])
    return record


def append_index(runs, records):
    runs = Path(runs)
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / 'index.jsonl').open('a+') as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        stream.seek(0)
        known = {json.loads(line)['run_id'] for line in stream if line.strip()}
        stream.seek(0, 2)
        for record in records:
            if record['run_id'] not in known:
                stream.write(json.dumps(record, ensure_ascii=False) + '\n')
                known.add(record['run_id'])
        stream.flush()
        os.fsync(stream.fileno())


def repair_index(runs):
    records = []
    for path in Path(runs).glob('*/result.json'):
        try:
            record = json.loads(path.read_text())
            if record['run_id'] == path.parent.name:
                records.append(record)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    append_index(runs, records)


def main(argv=None):
    p = parser()
    args = p.parse_args(argv)
    if args.inject_at < 1:
        p.error('--inject-at must be >= 1')
    if args.runtime == 'codex' and args.condition in ('rate_limit', 'stream_drop'):
        p.error('Codex ChatGPT requires MITM for this condition')
    if args.repeat < 1:
        p.error('--repeat must be >= 1')
    if not all((args.task / name).exists() for name in ('workspace', 'prompt.md', 'task.yaml')):
        p.error('task requires workspace/, prompt.md and task.yaml')
    failed = False
    for _ in range(args.repeat):
        record = run_once(args)
        print(json.dumps(record, ensure_ascii=False), flush=True)
        failed |= record['error'] is not None
    return 2 if failed else 0
