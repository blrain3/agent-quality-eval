import os
import re
from .common import execute, version


def run(prompt, workspace, run_dir, timeout, fault_url=None):
    runtime_version = version('codex', workspace)
    model = os.environ.get('AQE_CODEX_MODEL') or None
    command = ['codex', 'exec', '--skip-git-repo-check', '--sandbox', 'workspace-write']
    if model:
        command += ['-m', model]
    command += ['-C', str(workspace), '-']
    if fault_url:
        env = dict(os.environ)
        for key in ('HTTPS_PROXY', 'HTTP_PROXY', 'ALL_PROXY', 'https_proxy', 'http_proxy', 'all_proxy'):
            env[key] = fault_url
        env['NO_PROXY'] = env['no_proxy'] = ''
        result = execute(command, workspace, timeout, prompt, env=env)
    else:
        result = execute(command, workspace, timeout, prompt)
    result.update(runtime_version=runtime_version, model=model, provider='openai')
    matches = re.findall(r'tokens used\s*([\d,]+)', result['output'])
    result['tokens_total'] = int(matches[-1].replace(',', '')) if matches else None
    models = re.findall(r'^model:\s*(.+)$', result['output'], re.M)
    if model is None and models:
        result['model'] = models[-1].strip()
    # Codex's total is not an input/output split.
    return result
