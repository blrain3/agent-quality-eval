import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("subject", Path.cwd() / "tools/environments/path_utils.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

import hashlib
import re

@pytest.mark.parametrize("value", ["CON","con.txt","NUL.log","pRn","AUX","COM1","com9.txt","LPT1","lpt9.tar.gz"])
def test_devices(value):
    expected = value.strip("._") + "-" + hashlib.sha256(value.encode()).hexdigest()[:12]
    assert m.sanitize_task_id_for_path(value)==expected

@pytest.mark.parametrize("value", ["normal","COM0","COM10","LPT0","console","x.nul","task-1_2"])
def test_safe(value):
    assert m.sanitize_task_id_for_path(value)==value

@pytest.mark.parametrize("value", ["a:b","a/b",".","..","x.","字"*200,"a"*129])
def test_existing_rewrites(value):
    actual=m.sanitize_task_id_for_path(value)
    assert len(actual)<=128
    assert re.fullmatch(r"[A-Za-z0-9._-]+",actual)
    assert actual.endswith("-"+hashlib.sha256(value.encode()).hexdigest()[:12])
    assert not actual.endswith(".")

def test_empty_and_collision():
    assert m.sanitize_task_id_for_path("")=="default"
    assert m.sanitize_task_id_for_path(None)=="default"
    assert m.sanitize_task_id_for_path("a:b")!=m.sanitize_task_id_for_path("a_b")
