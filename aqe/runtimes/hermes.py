import json
import os
from .common import execute, version

BINARY = '/root/.hermes/hermes-agent/.hermes/bin/hermes'


def run(prompt, workspace, run_dir, timeout):
    runtime_version = version(BINARY, workspace)
    model = os.environ.get('AQE_HERMES_MODEL') or None
    help_result = execute([BINARY, '--help'], workspace, min(timeout, 10))
    command = [BINARY, '-z', prompt, '--in', str(workspace)]
    if model:
        command += ['--model', model]
    usage = run_dir / 'usage.json'
    if '--usage-file' in help_result['output']:
        command += ['--usage-file', str(usage)]
    result = execute(command, workspace, timeout)
    result.update(runtime_version=runtime_version, model=model)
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
