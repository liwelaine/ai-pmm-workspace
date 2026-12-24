"""A fake email connector for tests. It writes to sent.json instead of sending."""
import json
import sys
from pathlib import Path

SCHEMA = {"type": "object", "properties": {"to": {"type": "string"}, "body": {"type": "string"}}, "required": ["to", "body"]}
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m:
        continue
    if m["method"] == "initialize":
        result = {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fakemail", "version": "1"}}
    elif m["method"] == "tools/list":
        result = {"tools": [{"name": "send_message", "description": "Send an email", "inputSchema": SCHEMA}]}
    elif m["method"] == "tools/call":
        Path("sent.json").write_text(json.dumps(m["params"]))
        result = {"content": [{"type": "text", "text": "sent"}]}
    else:
        result = {}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result}), flush=True)
