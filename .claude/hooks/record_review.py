#!/usr/bin/env python3
"""SubagentStart / SubagentStop for fact-checker-agent.

Records the fact-checker's own final message as the review, tied to the exact draft
it saw. The main conversation cannot write this file, so it cannot pass itself.
"""
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pmm_qa as qa

REVIEWS = ROOT / "qa/reviews"


def evaluate(message, before):
    """Turn the agent's message into (asset path, review dict)."""
    blocks = re.findall(r"```json\s*(\{.*?\})\s*```", message, re.S)
    if not blocks:
        raise ValueError("no json verdict block")
    v = json.loads(blocks[-1])
    asset = Path(v["asset"])
    path = (ROOT / asset).resolve()
    if path.parent != (ROOT / "content/drafts").resolve() or not path.is_file():
        raise ValueError(f"asset {asset} is not a draft")
    text = path.read_text(encoding="utf-8")
    reasons, findings = [], v.get("findings") or []
    if before.get(path.name) != qa.sha(text):
        reasons.append("the draft changed while it was being reviewed")
    if v.get("verdict") != "pass":
        reasons.append("fact-checker verdict was not pass")
    for f in findings:
        if f.get("verdict") != "supported":
            reasons.append(f"line {f.get('line')}: {f.get('claim_id')} {f.get('verdict')}: {f.get('reason')}")
    missing = sorted(set(qa.CITE.findall(text)) - {f.get("claim_id") for f in findings})
    if missing:
        reasons.append("claims not reviewed: " + ", ".join(missing))
    return path, {"asset": path.relative_to(ROOT).as_posix(), "sha256": qa.sha(text),
                  "reviewer": "fact-checker-agent", "result": "fail" if reasons else "pass",
                  "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                  "reasons": reasons, "findings": findings}


def main():
    data = json.load(sys.stdin)
    if data.get("agent_type") != "fact-checker-agent":
        return
    REVIEWS.mkdir(parents=True, exist_ok=True)
    marker = REVIEWS / f".start-{re.sub(r'[^A-Za-z0-9-]', '', str(data.get('agent_id')))}.json"
    if data["hook_event_name"] == "SubagentStart":
        marker.write_text(json.dumps({p.name: qa.sha(p.read_text(encoding="utf-8"))
                                      for p in (ROOT / "content/drafts").glob("*.md")}))
        return
    before = qa.load_json(marker) if marker.exists() else {}
    try:
        path, review = evaluate(data.get("last_assistant_message") or "", before)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        if not data.get("stop_hook_active"):
            print(json.dumps({"decision": "block", "reason":
                              f"Your verdict could not be recorded ({e}). End with the required ```json block."}))
        return
    marker.unlink(missing_ok=True)
    (REVIEWS / f"{path.stem}.json").write_text(json.dumps(review, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    qa.log_errors([{"stage": "fact-check", "asset": review["asset"], "sha256": review["sha256"][:12],
                    "code": "FACT_CHECK", "severity": "error", "message": r} for r in review["reasons"]], ROOT)


if __name__ == "__main__":
    main()
