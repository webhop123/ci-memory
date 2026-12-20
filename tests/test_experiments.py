import copy
import json

import pytest

from ci_memory.compare import assemble, match, page, read, stability
from ci_memory.control import inputs, verify_control
from ci_memory.engine import ROOT, format_prompt
from ci_memory.pipeline import REVIEW_TASK
from ci_memory.probes import CANONICAL, ROTATION, check_probes, question
from ci_memory.report import validate

RESULTS = ROOT / "results"


def recorded(name):
    path = RESULTS / name
    if not path.exists():
        pytest.skip(f"Reference file not installed: {name}")
    return read(path)


def test_identical_model_replay_preserves_exact_prompt():
    doc = recorded("paired.json")
    rerun = recorded("large-replay.json")
    replayed = match(doc, rerun, "1.5b", CANONICAL)
    for source, probe in zip(doc["results"], replayed, strict=True):
        assert probe["prompt"] == source["shared"]["steps"][1]["prompt"]
        assert probe["mapped"] == probe["output"]


def test_rotation_maps_displayed_position_back_to_edit():
    row = recorded("paired.json")["results"][0]
    assert question(row, CANONICAL) == row["shared"]["steps"][1]["prompt"]
    rotated = question(row, ROTATION)
    assert rotated != question(row, CANONICAL)
    for index, option in enumerate(row["candidates"]):
        slot = ROTATION.index(option["id"])
        assert slot != index
        assert f"{CANONICAL[slot]}. Replace {option['old']!r} with {option['new']!r}" in rotated


@pytest.mark.parametrize("field,bad", [
    ("id", "wrong"), ("mapped", "X"), ("order", "ABCD"), ("output", "AB"),
    ("prompt", "modified"), ("prompt_tokens", 0), ("completion_tokens", 0), ("latency_ms", 0),
])
def test_misleading_rotation_is_rejected(field, bad):
    doc = recorded("paired.json")
    results = recorded("original-rotated.json")["probes"]
    results[0][field] = bad
    with pytest.raises(ValueError):
        check_probes(doc["results"], results)


def test_length_mismatch_never_truncates():
    doc = recorded("paired.json")
    results = recorded("original-rotated.json")["probes"]
    with pytest.raises(ValueError):
        check_probes(doc["results"], results[:-1])


def test_same_edit_and_same_letter_are_different():
    rows = [{"expected": "A"}, {"expected": "B"}]
    replays = [{"output": "D", "mapped": "A"}, {"output": "B", "mapped": "C"}]
    assert stability(rows, ["A", "B"], replays) == {
        "tasks": 2, "original_correct": 2, "rotated_correct": 1,
        "same_edit": 1, "correct_both": 1, "same_letter": 1,
    }


def test_advanced_integrity():
    doc = recorded("advanced.json")
    validate(doc)
    assert doc["suite"] == "advanced" and len(doc["probes"]) == 10
    for row in doc["results"]:
        assert row["original_failure"].endswith("1 failed, 2 passed")
        body, edit = inputs(row)
        compact = format_prompt("Review", REVIEW_TASK, body, row["tests"])
        assert all(s in compact for s in row["shared"]["steps"][2]["retrieved"])
        assert edit["id"] == row["shared"]["selected"]


def test_no_counterfactual_oracle_leak():
    row = recorded("paired.json")["results"][0]
    changed = copy.deepcopy(row)
    changed["expected"] = "X"
    changed["shared"]["witness_passed"] = False
    assert inputs(changed) == inputs(row)
    assert question(changed, ROTATION) == question(row, ROTATION)


def test_control_cannot_be_substituted():
    doc = recorded("advanced.json")
    replay = recorded("review-control.json")
    verify_control(doc, replay)
    replay["reviews"][0]["decision"] = "test_uncounted"
    with pytest.raises(ValueError, match="output mismatch"):
        verify_control(doc, replay)


def test_portable_comparison():
    recorded("review-control.json")
    recorded("large-rotated.json")
    data, stats = assemble(RESULTS)
    assert stats["advanced_1.5b"]["tasks"] == 10
    html = page(data)
    blob = html.split('id="data">', 1)[1].split("</script>", 1)[0]
    assert json.loads(blob) == data
    assert len(data["original"]) == len(data["large_rotated"]) == 10
