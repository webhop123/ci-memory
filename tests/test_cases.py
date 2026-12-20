import json
from collections import Counter
from pathlib import Path

import pytest

CASES = Path(__file__).resolve().parents[1] / "cases"
MANIFESTS = sorted(CASES.glob("*/case.json"))


def test_answer_positions_are_balanced():
    counts = Counter(
        json.loads(path.read_text(encoding="utf-8"))["expected"] for path in MANIFESTS
    )
    assert len(MANIFESTS) >= 10
    assert set(counts) == set("ABCD")
    assert max(counts.values()) - min(counts.values()) <= 1


@pytest.mark.parametrize("path", MANIFESTS, ids=lambda path: path.parent.name)
def test_case_edits(path):
    case = json.loads(path.read_text(encoding="utf-8"))
    assert case.keys() == {"id", "title", "issue", "file", "candidates", "expected"}
    assert case["id"] == path.parent.name
    assert case["title"].strip() and case["issue"].strip()
    assert [edit["id"] for edit in case["candidates"]] == list("ABCD")
    assert list(path.parent.glob("test_*.py"))

    target = path.with_name(case["file"])
    source = target.read_text(encoding="utf-8")
    variants = {source}
    for edit in case["candidates"]:
        assert edit.keys() == {"id", "old", "new"}
        assert source.count(edit["old"]) == 1
        patched = source.replace(edit["old"], edit["new"])
        assert patched not in variants
        compile(patched, str(target), "exec")
        variants.add(patched)
