"""Local Meko MCP transport. Retrieval must produce evidence from this case."""
import base64
import json
from pathlib import Path
import urllib.request
import uuid


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError("Unexpected redirect from local Meko")


class Meko:
    def __init__(self, token_file: Path, port=17990):
        self._connect(token_file, port)
        self.run_id = "ci-" + uuid.uuid4().hex[:12]
        self.pack = self._post("/api/v1/datapacks", {"name": self.run_id})["data"]["datapack_id"]

    @classmethod
    def reopen(cls, token_file: Path, pack, port=17990):
        """Connect to an existing datapack without creating a new benchmark run."""
        db = cls.__new__(cls)
        db.pack = str(uuid.UUID(pack))
        db._connect(token_file, port)
        return db

    def _connect(self, token_file, port):
        self.server = f"http://127.0.0.1:{int(port)}"
        self._token = token_file.read_text(encoding="utf-8").strip()
        self._http = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect)

    def _post(self, route, data):
        req = urllib.request.Request(self.server + route, data=json.dumps(data).encode(),
                    headers={"Authorization": "Bearer " + self._token,
                             "Content-Type": "application/json",
                             "Accept": "application/json, text/event-stream"})
        with self._http.open(req, timeout=30) as response:
            return json.load(response)

    def call(self, tool, **args):
        payload = self._post("/mcp", {
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": tool, "arguments": {"datapack_id": self.pack, **args}}})
        if "result" not in payload or payload["result"].get("isError"):
            raise RuntimeError(f"Meko rejected {tool}")
        data = json.loads(payload["result"]["content"][0]["text"])
        if data.get("error"):
            raise RuntimeError(f"Meko {tool} failed: {data['error']}")
        return data


class Handoff:
    def __init__(self, db, case_id):
        self.db = db
        self.case_id = case_id
        self.sessions = {}
        self.records = {}
        self.lookups = []

    def agent(self, role):
        if role not in self.sessions:
            worker = "ci_memory:" + role.lower()
            session = f"{self.db.run_id}-{self.case_id}-{role}"
            row = self.db.call("conversation_create", agent_id=worker, session_id=session,
                               title=f"{self.case_id} / {role}")
            self.sessions[role] = {"conversation_id": row["id"], "agent_id": worker}
        return self.sessions[role]

    def write(self, role, kind, text):
        tag = {"case_id": self.case_id, "kind": kind}
        rows = self.db.call("memory_add", **self.agent(role), text=text,
                            metadata=json.dumps(tag))["results"]
        if len(rows) != 1 or rows[0]["memory"] != text:
            raise ValueError("Meko did not store the complete handoff")
        self.records[rows[0]["id"]] = (kind, role)

    def recall(self, role, kind, query, count=1):
        tag = {"case_id": self.case_id, "kind": kind}
        rows = self.db.call("memory_search", **self.agent(role), query=query,
                            filters=json.dumps(tag), limit=count)["results"]
        if not rows or len(rows) > count:
            raise RuntimeError(f"Expected 1–{count} Meko hits for {self.case_id}/{kind}")
        hits = []
        for item in rows:
            owner = self.records.get(item["id"])
            if (not owner or owner[0] != kind or owner[1] == role or
                    any(item["metadata"].get(k) != v for k, v in tag.items())):
                raise RuntimeError("Cross-case or invalid Meko evidence")
            hits.append(item["memory"])
        self.lookups.append({"agent": role, "kind": kind, "query": query,
                             "hits": [{"id": i["id"], "score": i.get("score")} for i in rows]})
        return hits

    def log(self, step):
        meta = {k: step[k] for k in ("prompt_tokens", "completion_tokens", "latency_ms")}
        meta.update(case_id=self.case_id, meter="llama.cpp b13368", cost_usd=0)
        response = self.db.call("conversation_add_message", **self.agent(step["agent"]),
                                input=step["prompt"], output=step["output"],
                                metadata=json.dumps(meta))
        step["message_id"] = response["message_id"]

    def archive(self, receipt):
        blob = base64.b64encode(json.dumps(receipt, indent=2).encode()).decode()
        row = self.db.call("artifact_put", **self.agent("Review"),
                           content_type="application/json", content_base64=blob,
                           filename=self.case_id + "-receipt.json")
        return {"sessions": self.sessions, "lookups": self.lookups,
                "receipt": row["artifact_id"]}
