import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("subject", Path.cwd() / "agent/cache_bounds.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def test_shrink_and_siblings():
    cache = {"newest":9,"oldest":1,"middle":4,"tie":4}
    sibling = dict.fromkeys([*cache,"unrelated"],42)
    other = {"oldest":0}
    assert m.evict_oldest(cache,"incoming",lambda x:x,2,sibling,other) is None
    assert cache == {"newest":9}
    assert sibling == {"newest":42,"unrelated":42}
    assert other == {}

def test_existing_and_room():
    c = {"a":1,"b":2}
    m.evict_oldest(c,"a",lambda x:x,1)
    assert c == {"a":1,"b":2}
    m.evict_oldest(c,"c",lambda x:x,3)
    assert len(c)==2
    m.evict_oldest({},"a",lambda x:x,1)

def test_ties():
    c={"b":1,"a":1,"c":2}
    m.evict_oldest(c,"d",lambda x:x,3)
    assert list(c)==["a","c"]

@pytest.mark.parametrize("limit", [0,-1])
def test_invalid_atomic(limit):
    c={"a":1}; s={"a":2}
    with pytest.raises(ValueError): m.evict_oldest(c,"a",lambda x:x,limit,s)
    assert c=={"a":1} and s=={"a":2}
