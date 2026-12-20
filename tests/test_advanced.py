import json
from collections import Counter

import pytest

from ci_memory.engine import ROOT, read_case

ADVANCED = sorted((ROOT / "advanced").glob("*/case.json"))


def test_combined_answer_balance():
    paths = [*(ROOT / "cases").glob("*/case.json"), *ADVANCED]
    assert len(ADVANCED) == 10
    assert len({p.parent.name for p in paths}) == len(paths)
    counts = Counter(read_case(p)["expected"] for p in paths)
    assert counts == {letter: 5 for letter in "ABCD"}


@pytest.mark.parametrize("path", ADVANCED, ids=lambda p: p.parent.name)
def test_advanced_case(path):
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest.keys() == {"id", "title", "issue", "file", "candidates", "expected"}
    case = read_case(path)
    assert case["id"] == path.parent.name
    assert case["title"].strip() and case["issue"].strip()
    assert len(set(case["tests"])) == len(case["tests"]) >= 3
    assert [edit["id"] for edit in case["candidates"]] == list("ABCD")

    versions = {case["source"]}
    for edit in case["candidates"]:
        assert edit.keys() == {"id", "old", "new"}
        patched = case["source"].replace(edit["old"], edit["new"], 1)
        assert patched not in versions
        compile(patched, case["file"], "exec")
        versions.add(patched)
