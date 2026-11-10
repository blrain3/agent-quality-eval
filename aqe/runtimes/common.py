"""Bounded subprocesses and credential-safe persisted output."""
import os
import re
import signal
import subprocess


def redact(text):
    for key, value in os.environ.items():
        if re.search(r'KEY|TOKEN|SECRET|PASSWORD|COOKIE', key, re.I) and len(value) >= 6:
            text = text.replace(value, '[REDACTED]')
    return re.sub(r'(?i)(authorization\s*[:=]\s*(?:bearer\s+)?|(?:api[_-]?key|cookie)\s*[:=]\s*)[^\s,;]+',
                  r'\1[REDACTED]', text)


def execute(command, cwd, timeout, stdin=None, env=None):
    process = subprocess.Popen(command, cwd=cwd, stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               start_new_session=True, env=env)
    timed_out = False
    orphan_pipes = False
    try:
        try:
            output, _ = process.communicate(None if stdin is None else stdin.encode(), timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                output, _ = process.communicate(timeout=10)
            except subprocess.TimeoutExpired as exc:
                orphan_pipes = True
                output = exc.output or b''
                process.stdout.close()
                process.stdin.close()
    finally:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return dict(exit_code=None if orphan_pipes else process.returncode, timed_out=timed_out,
                orphan_pipes=orphan_pipes,
                output=redact(output.decode('utf-8', errors='replace')))


def version(binary, cwd, env=None):
    try:
        result = execute([binary, '--version'], cwd, 10, env=env)
        if result['exit_code'] != 0:
            return None
        lines = result['output'].strip().splitlines()
        first = lines[0] if lines else ''
        return first if first and not re.search(r'up[ -]to[ -]date', first, re.I) else None
    except OSError:
        return None
