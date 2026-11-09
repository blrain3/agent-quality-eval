import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("subject", Path.cwd() / "agent/message_content.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

from types import SimpleNamespace

@pytest.mark.parametrize("block", [{"type":"image_url","text":"hidden"},{"type":" AUDIO ","content":"hidden"},{"type":"text","text":""},{"unknown":3},{}])
def test_mapping(block):
    assert m.flatten_message_text(block)==""
    assert m.flatten_message_text([block])==""

@pytest.mark.parametrize("block", [SimpleNamespace(type="input_image",text="hidden"),SimpleNamespace(type="text",text=""),SimpleNamespace(type="other")])
def test_object(block):
    assert m.flatten_message_text(block)==""
    assert m.flatten_message_text([block])==""

def test_text_and_precedence():
    assert m.flatten_message_text({"text":"first","content":"second"})=="first"
    assert m.flatten_message_text({"text":"","content":"second"})==""
    assert m.flatten_message_text(SimpleNamespace(output_text="result"))=="result"
    assert m.flatten_message_text({"input_text":"ask"})=="ask"

def test_list():
    assert m.flatten_message_text([None,"a",{"text":"b"},{"type":"image"},SimpleNamespace(summary_text="c")],sep="|")=="a|b|c"

@pytest.mark.parametrize("value,expected", [(None,""),("plain","plain"),(7,"7"),(False,"False")])
def test_scalars(value,expected):
    assert m.flatten_message_text(value)==expected
