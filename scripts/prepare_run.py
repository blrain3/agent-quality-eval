"""Copy a task snapshot and optionally apply a unified diff with git apply."""
import argparse
from pathlib import Path
import shutil
import subprocess
import uuid

ROOT = Path(__file__).resolve().parents[1]


def prepare(task, run_id=None, patch=None, runs_root=None):
    task = Path(task).resolve()
    run_id = run_id or uuid.uuid4().hex
    if not run_id or Path(run_id).name != run_id or run_id in {'.', '..'}:
        raise ValueError('run-id must be a single directory name')
    destination = (Path(runs_root) if runs_root else ROOT / 'runs') / run_id
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(task / 'workspace', destination)
    if patch:
        subprocess.run(['git', 'apply', '--check', str(Path(patch).resolve())], cwd=destination, check=True)
        subprocess.run(['git', 'apply', str(Path(patch).resolve())], cwd=destination, check=True)
    return destination.resolve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', required=True, type=Path)
    parser.add_argument('--run-id')
    parser.add_argument('--apply', type=Path)
    args = parser.parse_args()
    print(prepare(args.task, args.run_id, args.apply))


if __name__ == '__main__':
    main()
