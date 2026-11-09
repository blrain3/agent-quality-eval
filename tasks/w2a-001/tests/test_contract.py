import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("subject", Path.cwd() / "tools/tool_output_truncate.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

@pytest.mark.parametrize("text,budget", [("",0),("abc",3),("abc",4)])
def test_fits(text,budget):
    assert m.truncate_head_tail(text,budget) == text

@pytest.mark.parametrize("budget", [0,1,2,5,9])
def test_truncation(budget):
    text = "甲乙丙丁戊己庚辛壬癸"
    head = int(budget * .4)
    tail = budget-head
    expected = text[:head] + m.truncation_notice(10-budget,10,label="日志") + (text[-tail:] if tail else "")
    assert m.truncate_head_tail(text,budget,label="日志") == expected

@pytest.mark.parametrize("text", ["", "abc"])
def test_negative(text):
    with pytest.raises(ValueError): m.truncate_head_tail(text,-1)

def test_notice():
    assert m.truncation_notice(1000,2000) == "\n\n... [OUTPUT TRUNCATED - 1,000 chars omitted out of 2,000 total] ...\n\n"
