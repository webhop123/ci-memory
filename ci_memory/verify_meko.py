"""Check saved benchmark evidence against its original local Meko datapack."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request

from .meko import Meko


ROLES = ("Triage", "Repair", "Review")
HANDOFFS = (("Repair", "failure", "Triage"),
            ("Review", "failure", "Triage"),
            ("Review", "patch", "Repair"))
RECEIPT_FIELDS = ("first_choice", "selected", "witness", "witness_passed",
                  "tokens", "cost_usd", "suite_passed")


def _message(db, role, session, step, case_id, runtime):
    if (set(session) != {"agent_id", "conversation_id"}
            or session["agent_id"] != "ci_memory:" + role.lower()):
        raise ValueError(f"{role} agent mismatch")
    convo = db.call("conversation_get", **session, include_messages=True)
    if (convo["id"] != session["conversation_id"] or convo["agent_id"] != session["agent_id"]
            or convo["title"] != f"{case_id} / {role}" or convo["message_count"] != 1):
        raise ValueError(f"{role} conversation mismatch")
    message, = convo["messages"]
    if (message["message_id"] != step["message_id"] or message["conversation_id"] != convo["id"]
            or message["input"] != step["prompt"] or message["output"] != step["output"]):
        raise ValueError(f"{role} message mismatch")
    metadata = {k: step[k] for k in ("prompt_tokens", "completion_tokens", "latency_ms")}
    metadata.update(case_id=case_id, meter=runtime, cost_usd=0)
    if message["metadata"] != metadata:
        raise ValueError(f"{role} message metadata mismatch")


def _memories(db, trace, steps, case_id):
    sessions = trace["sessions"]
    received = {role: [] for role in ROLES}
    for lookup, (reader, kind, writer) in zip(trace["lookups"], HANDOFFS, strict=True):
        if (lookup["agent"], lookup["kind"]) != (reader, kind) or len(lookup["hits"]) != 1:
            raise ValueError(f"Unexpected {reader} lookup for {kind}")
        key = lookup["hits"][0]["id"]
        stored = db.call("memory_get_by_id", **sessions[reader], memory_id=key)
        meta = stored["metadata"]
        if (stored["id"] != key or meta["case_id"] != case_id or meta["kind"] != kind
                or stored["agent_id"] != sessions[writer]["agent_id"]
                or stored["run_id"] != sessions[writer]["conversation_id"]
                or not stored["memory"] or stored["memory"] not in steps[reader]["prompt"]):
            raise ValueError(f"Invalid {writer} to {reader} memory for {kind}")
        received[reader].append(stored["memory"])
    for role in ROLES:
        if received[role] != steps[role]["retrieved"]:
            raise ValueError(f"{role} retrieved text mismatch")
    return sum(map(len, received.values()))


def _receipt(db, trace, shared, case_id):
    # The checkpoint records an artifact ID. MCP requires the content hash instead.
    name = case_id + "-receipt.json"
    query = urllib.parse.urlencode({"q": name})
    req = urllib.request.Request(f"{db.server}/api/v1/datapacks/{db.pack}/artifacts?{query}",
                                 headers={"Authorization": "Bearer " + db._token})
    with db._http.open(req, timeout=30) as response:
        items = json.load(response)["data"]["items"]
    matches = [a for a in items if a["filename"] == name and a["artifact_id"] == trace["receipt"]]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous receipt")
    entry = matches[0]
    artifact = db.call("artifact_get", **trace["sessions"]["Review"],
                       content_hash=entry["content_hash"])
    raw = base64.b64decode(artifact["content_base64"], validate=True)
    digest = hashlib.sha256(raw).hexdigest()
    for item in (entry, artifact):
        if (item["artifact_id"] != trace["receipt"] or item["filename"] != name
                or item["content_type"] != "application/json" or item["size_bytes"] != len(raw)
                or item["content_hash"] != digest):
            raise ValueError("Receipt integrity mismatch")
    if json.loads(raw) != {k: shared[k] for k in RECEIPT_FIELDS}:
        raise ValueError("Receipt contents mismatch")


def verify(doc, token_file, port=17990):
    """Validate every completed pair in a checkpoint. Return counts or raise on mismatch."""
    rows = doc["results"]
    if not rows or len({row["id"] for row in rows}) != len(rows):
        raise ValueError("Expected completed pairs with unique case names")
    db = Meko.reopen(Path(token_file), doc["meko_pack"], port)
    totals = dict(cases=0, messages=0, memory_hits=0, receipts=0)
    for row in rows:
        case_id = row["id"]
        try:
            shared = row["shared"]
            trace = shared["trace"]
            if row["baseline"]["trace"] is not None or set(trace["sessions"]) != set(ROLES):
                raise ValueError("Unexpected Meko session layout")
            if tuple(step["agent"] for step in shared["steps"]) != ROLES:
                raise ValueError("Missing or reordered agent steps")
            steps = {step["agent"]: step for step in shared["steps"]}
            for role in ROLES:
                _message(db, role, trace["sessions"][role], steps[role], case_id, doc["runtime"])
                totals["messages"] += 1
            totals["memory_hits"] += _memories(db, trace, steps, case_id)
            _receipt(db, trace, shared, case_id)
            totals["receipts"] += 1
            totals["cases"] += 1
        except (KeyError, TypeError, ValueError, RuntimeError) as exc:
            raise ValueError(f"{case_id}: {exc}") from exc
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--token-file", type=Path, default=Path.home() / "ci-memory-tools/data/client.token")
    parser.add_argument("--port", type=int, default=17990)
    args = parser.parse_args()
    try:
        doc = json.loads(args.results.read_text(encoding="utf-8"))
        print(json.dumps(verify(doc, args.token_file, args.port)))
    except (OSError, KeyError, TypeError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
