import json

import pytest

from ci_memory.engine import ROOT, parse_response, read_case
from ci_memory.meko import Handoff
from ci_memory.report import aggregate, render, validate

RECORD = ROOT / "results" / "paired.json"


@pytest.fixture
def record():
    if not RECORD.is_file():
        pytest.skip("Run or restore the reference benchmark first")
    return json.loads(RECORD.read_text(encoding="utf-8"))


def test_reference_evidence(record):
    validate(record)
    assert record["task_count"] == len(list((ROOT / "cases").glob("*/case.json")))
    assert aggregate(record)["shared"]["tasks"] == record["task_count"]


def test_evidence_roundtrip(record):
    # No script injection, including when a real failing test prints HTML.
    record["results"][0]["title"] = "</script><script>bad()</script>"
    page = render(record)
    raw = page.split('id="data">', 1)[1].split("</script>", 1)[0]
    assert "<script>" not in raw
    assert json.loads(raw) == record


@pytest.mark.parametrize("field,value", [
    ("tokens", 0), ("witness_passed", None), ("passed", None), ("first_choice", "X"),
    ("selected", None), ("cost_usd", 1), ("latency_ms", 0),
])
def test_reject_changed_outcome(record, field, value):
    record["results"][0]["shared"][field] = value
    with pytest.raises(ValueError):
        validate(record)


def test_reject_partial_run(record):
    record["results"].pop()
    with pytest.raises(ValueError, match="Partial run"):
        validate(record)


def test_reject_missing_result(record):
    record["results"][0]["shared"]["steps"][1]["retrieved"] = []
    with pytest.raises(ValueError, match="shared context"):
        validate(record)


def test_reject_substituted_task(record):
    record["results"][0]["issue"] = "Different issue"
    with pytest.raises(ValueError, match="Fixture drift"):
        validate(record)


def test_no_answer_in_model_prompts(record):
    for pair in record["results"]:
        for k in ("baseline", "shared"):
            for step in pair[k]["steps"]:
                assert '"expected":' not in step["prompt"]
                assert "case.json" not in step["prompt"]


def test_reject_ambiguous_edit(tmp_path):
    folder = ROOT / "cases/graph-extra"
    fixture = read_case(folder / "case.json")
    (tmp_path / "case.json").write_bytes((folder / "case.json").read_bytes())
    (tmp_path / fixture["file"]).write_text(fixture["source"] * 2, encoding="utf-8")
    (tmp_path / "test_one.py").write_text(fixture["test_source"], encoding="utf-8")
    with pytest.raises(ValueError, match="Ambiguous edit"):
        read_case(tmp_path / "case.json")


def test_parser_checks_counts():
    log = ("common_perf_print: prompt eval time = 29 ms / 122 tokens\n"
           "common_perf_print:        eval time = 3 ms / 1 runs\n")
    assert parse_response(log, "C [end of text]\n", "ABCD") == ("C", 122, 1)
    for wrong in ("E", "AB", ""):
        with pytest.raises(ValueError):
            parse_response(log, wrong, "ABCD")
    for wrong in ("", log.replace("1 runs", "2 runs"), log + "context shift"):
        with pytest.raises(ValueError):
            parse_response(wrong, "B", "ABCD")


@pytest.mark.parametrize("fault", ["missing", "wrong-case", "wrong-stage", "wrong-id", "own-write"])
def test_fail_closed_on_bad_search(fault):
    class Stub:
        run_id = "unit-test"

        def call(self, tool, **request):
            if tool == "conversation_create":
                return {"id": "one"}
            assert tool == "memory_search"
            meta = json.loads(request["filters"])
            assert meta == {"case_id": "x", "kind": "failure"}
            if fault == "wrong-case":
                meta["case_id"] = "y"
            if fault == "wrong-stage":
                meta["kind"] = "patch"
            row = {"metadata": meta, "id": "bad" if fault == "wrong-id" else "ok", "memory": "text"}
            return {"results": [] if fault == "missing" else [row]}

    store = Handoff(Stub(), "x")
    store.records["ok"] = ("failure", "Repair" if fault == "own-write" else "Triage")
    with pytest.raises(RuntimeError):
        store.recall("Repair", "failure", "query")
