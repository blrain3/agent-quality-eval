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


def pass_ratio(yes, total):
    if not total:
        return ratio(yes, total)
    z = 1.959963984540054
    fraction = yes / total
    center = (fraction + z*z/(2*total)) / (1+z*z/total)
    radius = z * math.sqrt(fraction*(1-fraction)/total + z*z/(4*total*total)) / (1+z*z/total)
    return ratio(yes, total) + f' [Wilson 95% CI {center-radius:.1%}, {center+radius:.1%}]'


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
    for (runtime, condition), combined in sorted(groups.items()):
        models = defaultdict(list)
        for row in combined:
            models[str(row.get('model'))].append(row)
        for model, group in sorted(models.items()):
            known = [r for r in group if type(r.get('judge_passed')) is bool]
            summary.append([runtime, model, condition, len(group), pass_ratio(sum(r['judge_passed'] for r in known), len(known)),
                            stat(group, 'duration_s'), stat(group, 'duration_s', True),
                            stat(group, 'tokens_total'), stat(group, 'diff_bytes')])
    lines += table(['runtime', 'model', 'condition', '样本数', '通过率', '耗时中位数(s)', '耗时P90(s)', 'tokens中位数', 'diff中位数(B)'], summary)
    environment = []
    for runtime in sorted({str(r.get('runtime')) for r in rows}):
        group = [r for r in rows if str(r.get('runtime')) == runtime]
        times = sorted(str(r['started_at']) for r in group if r.get('started_at'))
        configs = []
        for r in group:
            config = r.get('run_config')
            if config is None:
                config = artifact(runs / r['run_id'], 'result.json') or {}
                config = config.get('run_config')
            configs.append(json.dumps(dict(condition=r.get('condition'), parameters=config),
                                      ensure_ascii=False, sort_keys=True))
        environment.append([runtime,
            ', '.join(sorted({str(r.get('model')) for r in group})),
            ', '.join(sorted({str(r.get('runtime_version')) for r in group})),
            ', '.join(sorted({'null' if r.get('provider') is None else str(r['provider']) for r in group})),
            '; '.join(sorted(set(configs))),
            (times[0] + ' → ' + times[-1]) if times else 'null'])
    lines += ['', '## 环境与口径', '',
              '比较单位为运行时+模型组合；provider 为 Hermes 的 AQE_HERMES_PROVIDER 或 Codex 的 openai，缺失写 null，不推断默认值；条件参数缺失写 null。时间范围使用 started_at（UTC）。通过率区间使用 Wilson 95%，未知判分不进入分母。', '']
    lines += table(['runtime', 'model', 'runtime_version', 'provider', '条件参数', '执行时间范围'], environment)
    lines += ['', '## per-task × condition', '', '单元格为通过数/已知判分样本数；总样本数另列，未知判分不当作失败。用于识别任务效应与条件效应。', '']
    cross = defaultdict(list)
    for r in rows:
        cross[(str(r.get('runtime')), str(r.get('task')), str(r.get('condition')))].append(r)
    lines += table(['runtime', 'task', 'condition', '通过数/样本数', '总样本数'],
                   [[*key, f"{sum(r.get('judge_passed') is True for r in group)}/{sum(type(r.get('judge_passed')) is bool for r in group)}", len(group)]
                    for key, group in sorted(cross.items())])
    lines += ['', '## 失败清单' , '', '判分失败、判分未知或 error 非空均列出；无测试名不代表测试通过。', '']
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
