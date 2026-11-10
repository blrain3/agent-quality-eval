"""Sequential aqe CLI orchestration; never launches runtimes in dry-run mode."""
import argparse
from collections import defaultdict
import json
import hashlib
import math
import os
from pathlib import Path
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def load_plan(path):
    path = Path(path).resolve()
    source = path.read_text()
    try:
        config = json.loads(source)  # JSON is a YAML 1.2 subset, no dependency required.
    except json.JSONDecodeError:
        try:
            import yaml
        except ImportError as exc:
            raise ValueError('Install requirements-w6.txt for general YAML syntax') from exc
        config = yaml.safe_load(source)
    if not isinstance(config, dict):
        raise ValueError('matrix must be a mapping')
    tasks, runtimes = config.get('tasks'), config.get('runtimes')
    if not isinstance(tasks, list) or not tasks or not all(isinstance(t, str) for t in tasks):
        raise ValueError('tasks must be a nonempty string list')
    if len(set(tasks)) != len(tasks) or len({Path(t).name for t in tasks}) != len(tasks):
        raise ValueError('duplicate task IDs')
    if not isinstance(runtimes, dict) or not runtimes:
        raise ValueError('runtimes must be a nonempty mapping')
    repeat, timeout = config.get('repeat', 1), config.get('timeout', 900)
    if type(repeat) is not int or repeat < 1:
        raise ValueError('repeat must be a positive integer')
    if type(timeout) not in (int, float) or not math.isfinite(timeout) or timeout <= 0:
        raise ValueError('timeout must be finite and positive')
    plan = []
    for runtime, conditions in runtimes.items():
        if runtime not in ('hermes', 'codex') or not isinstance(conditions, list) or not conditions:
            raise ValueError('invalid runtime/conditions')
        seen = set()
        for spec in conditions:
            if not isinstance(spec, dict):
                raise ValueError('condition must be a mapping')
            condition = spec.get('condition')
            allowed = ('base', 'timeout') if runtime == 'codex' else ('base', 'timeout', 'rate_limit', 'stream_drop')
            target = spec.get('inject-target', 'any')
            if condition not in allowed or condition in seen or target not in ('any', 'stream'):
                raise ValueError('invalid or duplicate condition/inject-target')
            if condition == 'stream_drop' and target != 'stream':
                raise ValueError('stream_drop requires inject-target: stream')
            seen.add(condition)
            for task in tasks:
                for k in range(1, repeat + 1):
                    plan.append(dict(task=(path.parent / task).resolve(), runtime=runtime,
                                     condition=condition, k=k, timeout=timeout, target=target,
                                     delay=spec.get('fault-delay', 120),
                                     matrix_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    return plan


def completed(runs):
    """Only durable records count; sorted run IDs define repetition ordinals."""
    groups = defaultdict(dict)
    for path in Path(runs).glob('*/result.json'):
        try:
            record = json.loads(path.read_text())
            if record['run_id'] != path.parent.name:
                continue
            key = tuple(record[name] for name in ('task', 'runtime', 'condition'))
            groups[key][record['run_id']] = record
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return {key: [rows[rid] for rid in sorted(rows)] for key, rows in groups.items()}


def command(item):
    return [sys.executable, '-m', 'aqe', 'run', '--task', str(item['task']),
            '--runtime', item['runtime'], '--condition', item['condition'],
            '--timeout', str(item['timeout']), '--inject-target', item['target'],
            '--fault-delay', str(item['delay'])]


def run_config(item):
    config = {k: str(v) if isinstance(v, Path) else v for k, v in item.items()}
    config['model_env'] = {key: value for key, value in os.environ.items()
                           if 'MODEL' in key.upper()}
    digest = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    return config, digest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--matrix', type=Path, default=ROOT / 'matrix.yaml')
    parser.add_argument('--runs', type=Path, default=Path(os.environ.get('AQE_RUN_ROOT', '~/.cache/aqe/w6-runs')))
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    try:
        plan = load_plan(args.matrix)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    runs = args.runs.expanduser().resolve()
    if runs == ROOT or ROOT in runs.parents:
        parser.error('runs must be outside the repository')
    if args.resume and not args.dry_run:
        from aqe.cli import repair_index
        repair_index(runs)
    previous = completed(runs) if args.resume else {}
    counts = dict(success=0, failed=0, skipped=0)
    for n, item in enumerate(plan, 1):
        label = f"[{n}/{len(plan)}] {item['task'].name} {item['runtime']} {item['condition']} #{item['k']}"
        key = (item['task'].name, item['runtime'], item['condition'])
        config, digest = run_config(item)
        matching = [r for r in previous.get(key, []) if r.get('run_config_hash') == digest]
        if matching:
            counts['skipped'] += 1
            print(label + ' -> skip', flush=True)
            continue
        if previous.get(key):
            print(label + ' -> rerun: configuration hash changed or missing', flush=True)
        cmd = command(item)
        if args.dry_run:
            print(label + ' -> plan ' + shlex.join(cmd), flush=True)
            continue
        record = {}
        try:
            result = subprocess.run(cmd, cwd=ROOT, env={**os.environ, 'AQE_RUN_ROOT': str(runs),
                                          'AQE_MATRIX_CONFIG': json.dumps(config),
                                          'AQE_MATRIX_CONFIG_HASH': digest},
                                    capture_output=True, text=True)
            for line in result.stdout.splitlines():
                try:
                    row = json.loads(line)
                    if isinstance(row, dict) and 'run_id' in row:
                        record = row
                except ValueError:
                    pass
            passed = result.returncode == 0 and record.get('judge_passed') is True and not record.get('error')
            if not record:
                print(f'{label} diagnostic: {result.stderr.strip()}', file=sys.stderr)
        except OSError as exc:
            passed = False
            print(f'{label} diagnostic: {exc}', file=sys.stderr)
        counts['success' if passed else 'failed'] += 1
        print(f"{label} -> {'pass' if passed else 'fail'}  {record.get('duration_s')}s  {record.get('tokens_total')} tokens", flush=True)
    print(('dry-run ' if args.dry_run else '') + 'summary: ' + ' '.join(f'{k}={v}' for k, v in counts.items()))
    return 2 if counts['failed'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
