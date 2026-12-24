"""Talk to the open Unreal editor over its built-in MCP server (local machine only).

python tools/unreal/ue.py toolsets
python tools/unreal/ue.py describe <toolset>
python tools/unreal/ue.py call <toolset> <tool> '<json arguments>'
"""
import json
import sys
import urllib.request

URL = "http://127.0.0.1:8000/mcp"


class Unreal:
    def __init__(self, timeout=600):
        self.session, self.n, self.timeout = None, 0, timeout
        self.info = self.rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "last365-tools", "version": "1"}})
        self.rpc("notifications/initialized", None, note=True)

    def rpc(self, method, params, note=False):
        body = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not note:
            self.n += 1
            body["id"] = self.n
        head = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        if self.session:
            head["Mcp-Session-Id"] = self.session
        with urllib.request.urlopen(urllib.request.Request(URL, json.dumps(body).encode(), head), timeout=self.timeout) as r:
            self.session = r.headers.get("Mcp-Session-Id") or self.session
            if note:
                return None
            raw = r.read().decode("utf-8")
        replies = [json.loads(line[5:]) for line in raw.splitlines() if line.startswith("data:")] if raw.lstrip().startswith(("event:", "data:", "id:", ":")) else [json.loads(raw)]
        reply = next(m for m in replies if m.get("id") == self.n)
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply["result"]

    def tool(self, name, args=None):
        res = self.rpc("tools/call", {"name": name, "arguments": args or {}})
        text = "\n".join(c.get("text", f"[{c['type']}]") for c in res.get("content", []))
        if res.get("isError"):
            raise RuntimeError(text)
        return text


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ue, (cmd, *rest) = Unreal(), sys.argv[1:]
    if cmd == "tools":
        print(ue.info.get("serverInfo"))
        print(json.dumps(ue.rpc("tools/list", {})["tools"], indent=1))
    elif cmd == "toolsets":
        print(ue.tool("list_toolsets"))
    elif cmd == "describe":
        print(ue.tool("describe_toolset", {"toolset_name": rest[0]}))
    elif cmd == "call":
        print(ue.tool("call_tool", {"toolset_name": rest[0], "tool_name": rest[1], "arguments": json.loads(rest[2]) if len(rest) > 2 else {}}))
