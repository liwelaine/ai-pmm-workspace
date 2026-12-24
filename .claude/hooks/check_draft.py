#!/usr/bin/env python3
"""PostToolUse: check a draft or the claim ledger right after it changes."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pmm_qa as qa


def main():
    data = json.load(sys.stdin)
    path = Path((data.get("tool_input") or {}).get("file_path", "")).resolve()
    if path == (ROOT / "knowledge/claims.json").resolve():
        problems = qa.check_ledger(qa.ledger(ROOT))
        if problems:
            print(json.dumps({"decision": "block", "reason": "Claim ledger problems:\n" +
                              "\n".join(f"- {c}: {m}" for c, m in problems)}))
        return
    if path.parent != (ROOT / "content/drafts").resolve() or path.suffix != ".md" or not path.exists():
        return
    report = qa.run(path, ROOT)
    lines = [f"- line {f['line']} [{f['severity']}] {f['code']}: {f['message']}" for f in report["findings"][:40]]
    summary = f"QA on {report['asset']}: {report['errors']} errors, {report['warnings']} warnings."
    if report["errors"]:
        print(json.dumps({"decision": "block", "reason": summary + " Fix the errors without inventing evidence; "
                          "cut the statement if no source supports it.\n" + "\n".join(lines)}))
    else:
        note = summary + (" Release blockers: " + "; ".join(report["release_blockers"]) if report["release_blockers"] else "")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                          "additionalContext": "\n".join([note] + lines)}}))


if __name__ == "__main__":
    main()
