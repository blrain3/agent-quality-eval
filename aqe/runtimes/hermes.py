import json
import os
from pathlib import Path
import re
from .common import execute, version

BINARY = '/root/.hermes/hermes-agent/.hermes/bin/hermes'


FAULT_URL = 'http://127.0.0.1:17863'


def require_fault_provider():
    """Read only: recognize the ordinary providers block; never rewrite config."""
    source = Path(os.environ.get('HERMES_HOME', '/root/.hermes')) / 'config.yaml'
    message = (f'Hermes requires providers.aqe-fault in {source}; manually add the '
               'provider from docs/W5-FEASIBILITY.md (base_url: '
               + FAULT_URL + '/v1). AQE does not modify Hermes configuration.')
    try:
        lines = source.read_text().splitlines()
    except OSError as exc:
        raise ValueError(message) from exc
    stack = []
    for line in lines:
        match = re.match(r"^( *)([A-Za-z_][A-Za-z_0-9-]*|'[^']+'|\"[^\"]+\"):[ \t]*(.*)$", line)
        if not match:
            continue
        indent, key, value = len(match[1]), match[2].strip("'\""), match[3].strip()
        while stack and stack[-1][0] >= indent:
            stack.pop()
        path = tuple(item[1] for item in stack) + (key,)
        if path == ('providers', 'aqe-fault') and (not value or value.startswith('#')):
            return
        if not value or value.startswith('#'):
            stack.append((indent, key))
    raise ValueError(message)


def run(prompt, workspace, run_dir, timeout, fault_url=None):
    if fault_url:
        if fault_url != FAULT_URL:
            raise ValueError('Hermes aqe-fault requires proxy at ' + FAULT_URL)
        require_fault_provider()
    return _run(prompt, workspace, run_dir, timeout, fault_url=fault_url)


def _run(prompt, workspace, run_dir, timeout, env=None, fault_url=None):
    runtime_version = version(BINARY, workspace, env=env)
    model = os.environ.get('AQE_HERMES_MODEL') or None
    provider = os.environ.get('AQE_HERMES_PROVIDER')
    help_result = execute([BINARY, '--help'], workspace, min(timeout, 10), env=env)
    command = [BINARY, '-z', prompt, '--in', str(workspace)]
    if fault_url:
        command += ['--provider', 'aqe-fault']
    if provider is not None:
        command += ['--provider', provider]
    if model:
        command += ['--model', model]
    usage = run_dir / 'usage.json'
    if '--usage-file' in help_result['output']:
        command += ['--usage-file', str(usage)]
    result = execute(command, workspace, timeout, env=env)
    result.update(runtime_version=runtime_version, model=model, provider=provider)
    if usage.exists():
        # Only persist allowlisted numeric usage, never arbitrary provider metadata.
        try:
            data = json.loads(usage.read_text())
            if isinstance(data.get('model'), str):
                result['model'] = data['model']
            for dest, source in [('tokens_in', 'input_tokens'), ('tokens_out', 'output_tokens'), ('tokens_total', 'total_tokens')]:
                value = data.get(source)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                    result[dest] = value
        except (ValueError, TypeError, AttributeError):
            pass
        finally:
            usage.unlink()
    return result
