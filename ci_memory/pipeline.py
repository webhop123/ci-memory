"""Same questions, options and CI budget, two handoff strategies."""
import time
from .engine import elapsed, execute, infer
from .meko import Handoff

REVIEW_TASK = "Choose one regression test that failed before the patch and now passes."


def patch_summary(case, chosen, log):
    return (f"{case['id']} | green patch {chosen['id']} passed pytest | "
            f"change {chosen['old']!r} to {chosen['new']!r} | {log.splitlines()[-1]}")


def evidence(case, red, category):
    # This extractor is label-blind. Select a symptom, the failed nodes, and a code clue.
    lines = red.splitlines()
    failed = [s.split(" - ")[0] for s in lines if s.startswith(("FAILED ", "ERROR "))]
    symptom = next((s.strip() for s in lines if s.startswith("E ")), lines[-1])
    clue = next((s.strip() for s in lines if s.strip().startswith(("assert ", "from "))), "")
    return [f"{case['id']} | {category} | {fact}" for fact in [
        "pytest failure evidence " + symptom[:240],
        "regression tests " + ", ".join(failed)[:400],
        "failing code " + (clue or lines[-1])[:240]]]


def run(case, red, db, model="0.5b"):
    start = time.perf_counter()
    bank = Handoff(db, case["id"]) if db is not None else None
    subject = case["id"] + " | " + case["issue"]
    module = case["file"] + "\n" + case["source"]
    suite = case["test_file"] + "\n" + case["test_source"]
    incident = f"{subject}\n{module}\n{suite}\npytest\n{red}"
    triage = infer("Triage", "Classify the first failure.", incident,
                   ["Test collection failed", "Assertion failed", "Runtime exception in a test"], [], model)
    classification = triage["decision"]
    edits = case["candidates"]
    choices = [f"Replace {e['old']!r} with {e['new']!r}" for e in edits]
    history = f"{incident}\nTriage: {classification}"
    if bank:
        bank.log(triage)
        for card in evidence(case, red, classification):
            bank.write("Triage", "failure", card)
        hits = bank.recall("Repair", "failure", f"{subject} | {classification} | pytest failure evidence")
        context = "\n".join([subject, module, *hits])
    else:
        context, hits = history, []
    repair = infer("Repair", "Choose the edit that fixes the issue and preserves other behavior.",
                   context, choices, hits, model)
    if bank:
        bank.log(repair)
    order = sorted(edits, key=lambda e: e["id"] != repair["output"])
    attempts, chosen = [], None
    for edit in order:
        trial = execute(case, edit)
        attempts.append({"id": edit["id"], **trial})
        if trial["passed"]:
            chosen = edit
            break
    if chosen is None:
        raise RuntimeError("No passing patch in the reviewed repair set")
    chosen_id = chosen["id"]
    if bank:
        summary = patch_summary(case, chosen, attempts[-1]["log"])
        bank.write("Repair", "patch", summary)
        hits = bank.recall("Review", "failure", case["id"] + " | regression tests FAILED ERROR pytest")
        hits += bank.recall("Review", "patch", case["id"] + " | green patch passed pytest change")
        context = "\n".join([subject, *hits])
    else:
        patch_menu = "\n".join(f"{e['id']}. {option}" for e, option in zip(edits, choices))
        logs = "\n".join(f"Patch {x['id']}\n{x['log']}" for x in attempts)
        context = f"{history}\n{patch_menu}\nRepair: {repair['output']}\n{logs}"
        hits = []
    review = infer("Review", REVIEW_TASK, context, case["tests"], hits, model)
    witness = review["decision"]
    before = execute(case, witness=witness)
    after = execute(case, chosen, witness=witness)
    steps = [triage, repair, review]
    receipt = {"first_choice": repair["output"], "selected": chosen_id,
               "witness": witness, "witness_passed": not before["passed"] and after["passed"],
               "tokens": sum(s["prompt_tokens"] + s["completion_tokens"] for s in steps),
               "cost_usd": 0, "suite_passed": attempts[-1]["passed"]}
    trace = None
    if bank:
        bank.log(review)
        trace = bank.archive(receipt)
    return {**receipt, "latency_ms": elapsed(start), "steps": steps, "attempts": attempts,
            "witness_before": before, "witness_after": after, "trace": trace}
