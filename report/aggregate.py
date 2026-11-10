"""Generate a descriptive Markdown report without running agents or judging."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
from statistics import median

from aqe.cli import FIELDS


def read_rows(path):
    rows = []
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if line.strip():
            try:
                row = json.loads(line)
                if not isinstance(row, dict) or not isinstance(row.get('run_id'), str):
                    raise ValueError('record requires run_id')
                if Path(row['run_id']).name != row['run_id'] or row['run_id'] in ('.', '..', ''):
                    raise ValueError('unsafe run_id')
                rows.append(row)
            except ValueError as exc:
                raise ValueError(f'{path}:{n}: {exc}') from exc
    if len({r['run_id'] for r in rows}) != len(rows):
        raise ValueError('duplicate run_id; refusing double-counting')
    return rows


def cell(value):
    return str(value).replace('|', '\\|').replace('\n', ' ')


def table(headers, rows):
    return ['| ' + ' | '.join(map(cell, row)) + ' |' for row in
            [headers, ['---'] * len(headers), *rows]]


def ratio(yes, total):
    return f'{yes}/{total} ({yes / total:.1%})' if total else 'null (0/0)'


def numeric(rows, field):
    return [r[field] for r in rows if type(r.get(field)) in (int, float) and math.isfinite(r[field])]


def stat(rows, field, p90=False):
    values = sorted(numeric(rows, field))
    if not values:
        return 'null (n=0)'
    value = values[math.ceil(.9 * len(values)) - 1] if p90 else median(values)
    return f'{value:.2f} (n={len(values)})'


def artifact(directory, name, jsonl=False):
    try:
        source = (directory / name).read_text()
        return [json.loads(line) for line in source.splitlines() if line.strip()] if jsonl else json.loads(source)
    except (OSError, ValueError):
        return None


def render(index, runs=None):
    index = Path(index).resolve()
    runs = Path(runs).resolve() if runs else index.parent
    rows = read_rows(index)
    ids = sorted(r['run_id'] for r in rows)
    lines = ['# W6 汇总报告', '', f'生成时间（UTC）：{datetime.now(timezone.utc).isoformat()}',
             f'数据来源：{index}；artifacts：{runs}；记录数：{len(rows)}',
             f'run_id 区间（字典序）：{ids[0] if ids else "无"} → {ids[-1] if ids else "无"}', '',
             '## 总表', '', '通过率为 judge_passed=true / 非 null 判分数；另列运行失败。数值统计排除 null，括号为有效分母；P90 使用 nearest-rank。', '']
    groups = defaultdict(list)
    for row in rows:
        groups[(str(row.get('runtime')), str(row.get('condition')))].append(row)
    summary = []
    for (runtime, condition), group in sorted(groups.items()):
        known = [r for r in group if type(r.get('judge_passed')) is bool]
        summary.append([runtime, condition, len(group), ratio(sum(r['judge_passed'] for r in known), len(known)),
                        stat(group, 'duration_s'), stat(group, 'duration_s', True),
                        stat(group, 'tokens_total'), stat(group, 'diff_bytes')])
    lines += table(['runtime', 'condition', '样本数', '通过率', '耗时中位数(s)', '耗时P90(s)', 'tokens中位数', 'diff中位数(B)'], summary)
    lines += ['', '## 失败清单', '', '判分失败、判分未知或 error 非空均列出；无测试名不代表测试通过。', '']
    failures = []
    fault_groups = defaultdict(list)
    missing_artifacts = []
    for row in rows:
        directory = runs / row['run_id']
        if row.get('judge_passed') is not True or row.get('error'):
            judged = artifact(directory, 'judge.json')
            names = judged.get('failed_tests') if isinstance(judged, dict) else None
            failures.append([row['run_id'], row.get('task'), row.get('runtime'), row.get('condition'),
                             ', '.join(names) if names else 'null / 无可用失败测试名', row.get('error')])
            if judged is None:
                missing_artifacts.append(row['run_id'] + '/judge.json')
        if row.get('condition') != 'base':
            faults = artifact(directory, 'faults.jsonl', True)
            key = (str(row.get('runtime')), str(row.get('condition')))
            fault_groups[key]  # Include missing groups explicitly.
            if faults is None:
                missing_artifacts.append(row['run_id'] + '/faults.jsonl')
            else:
                fault_groups[key].extend(faults)
    lines += table(['run_id', 'task', 'runtime', 'condition', '失败测试名', 'error'], failures)
    lines += ['', '## 注入统计', '', '注入次数来自 faults.jsonl 行数；retry_same_request 表示相同请求签名再次出现；retry_any 仅表示后续请求，不等同重试。CONNECT 的 retry 字段不可观测，保持 null。', '']
    injection = []
    for key, faults in sorted(fault_groups.items()):
        group = groups[key]
        rates = []
        for field in ('retry_same_request', 'retry_any'):
            known = [f[field] for f in faults if type(f.get(field)) is bool]
            rates.append(ratio(sum(known), len(known)))
        streams = numeric(group, 'streaming_requests')
        injection.append([*key, len(faults), *rates,
                          f'{sum(streams):g} (n={len(streams)}/{len(group)})' if streams else 'null (n=0)',
                          *[ratio(sum(f.get(field) is None for f in faults), len(faults))
                            for field in ('retry_same_request', 'retry_any')]])
    lines += table(['runtime', 'condition', '已知注入次数', 'retry_same_request', 'retry_any（后续请求）', 'streaming_requests合计', 'same null比例', 'any null比例'], injection)
    lines += ['', '## 缺失数据', '', '字段缺席与显式 null 均计为缺失；null 不按 0 填补。error=null 通常表示无错误，不是遥测故障。按 runtime × condition 展示，避免掩盖不可观测字段。', '']
    missing = []
    fields = sorted(set(FIELDS) | {k for r in rows for k in r})
    for key, group in sorted(groups.items()):
        for field in fields:
            missing.append([*key, field, ratio(sum(r.get(field) is None for r in group), len(group))])
    lines += table(['runtime', 'condition', '字段', 'null / 样本数'], missing)
    lines += ['', '### 缺失或不可解析的 artifacts', '', *['- ' + cell(p) for p in missing_artifacts]]
    if not missing_artifacts:
        lines.append('无。')
    lines += ['', '## 解读边界', '', '本报告仅描述当前样本；不得从单次样本推因果，不得把后续请求称为重试，不得声称成本结论。tokens 仅使用 tokens_total；缺失时不推算。缺少 artifacts 时注入数仅为已知下界。', '']
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--runs', type=Path, help='artifact root, defaults to index parent')
    args = parser.parse_args(argv)
    try:
        output = render(args.index, args.runs)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
