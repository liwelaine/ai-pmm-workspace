#!/usr/bin/env python3
"""PreToolUse guard. Decides before a tool runs: say nothing, ask a human, or deny.

Registered with onFailure=block, so a crash or timeout here blocks the call.
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pmm_qa as qa

LEDGER = "knowledge/claims.json"
# Written only by hooks and scripts, so that Claude cannot author its own pass.
MACHINE_ONLY = ("qa/reports/", "qa/reviews/", "content/approved/")
MACHINE_FILES = ("qa/error-log.jsonl", "qa/release-log.jsonl", "qa/source-checks.json", "qa/improvements.md")
# The controls themselves.
CONTROLS = (".claude/hooks/", ".claude/settings", "scripts/", ".claude/agents/")
# People own approved wording and the brand rules the script enforces.
HUMAN_OWNED = ("knowledge/messaging/approved.md", "knowledge/brand/terms.json")

READ_ONLY = {"cat", "head", "tail", "ls", "wc", "grep", "rg", "jq", "diff", "sha256sum", "stat", "file", "cd", "pwd", "echo", "cut", "true"}
SAFE_SCRIPTS = re.compile(r"python3 (?:-I )?(?:\./)?(?:scripts/(?:pmm_qa|verify_sources|improve)\.py|-m unittest(?: discover)?)(?:\s+[\w./:=-]+)*")
PROMOTE = re.compile(r"python3 (?:\./)?scripts/promote\.py ([\w./-]+)")
PUBLISH_SHELL = re.compile(
    r"\bgit\b[^|;&]*\bpush\b|\bgh\s+(?:pr|issue|release|gist|repo|api|workflow)\b|"
    r"\b(?:sendmail|mailx?|mutt|scp|rsync|sftp|ftp|nc|telnet)\b|"
    r"\bcurl\b[^|;&]*(?:\s-(?:d|F|T|X)|\s--(?:data|form|upload-file|request|json|url-query))|\bwget\b[^|;&]*--(?:post|method|body)")

# Connector actions that put content in front of other people.
PUBLISH_TOOL = re.compile(
    r"(?:^|_)(?:send|reply|forward|publish|share|post|schedule|promote|submit|invite|release|launch|broadcast)(?:_|$)|"
    r"manage_(?:blog_post|landing_page|website_page|social_posts|campaign_objects)|"
    r"edit_version|create_from_type|(?:create|update)_canvas|^Artifact$", re.I)
NOT_PUBLISH = re.compile(r"(?:^|_)(?:get|list|read|search|query|find|guide|unpublish)(?:_|$)|draft", re.I)


def out(decision, reason):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                      "permissionDecision": decision, "permissionDecisionReason": reason}}))
    sys.exit(0)


def rel(path, cwd):
    p = Path(path)
    p = Path(os.path.realpath(p if p.is_absolute() else Path(cwd) / p))
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return None


def after_edit(tool, ti, target):
    if tool == "Write":
        return ti.get("content", "")
    text = target.read_text(encoding="utf-8") if target.exists() else ""
    old, new = ti.get("old_string", ""), ti.get("new_string", "")
    if old not in text:
        return text
    return text.replace(old, new) if ti.get("replace_all") else text.replace(old, new, 1)


def guard_ledger(tool, ti):
    try:
        new = {c["id"]: c for c in json.loads(after_edit(tool, ti, ROOT / LEDGER))["claims"]}
    except (ValueError, KeyError, TypeError) as e:
        out("deny", f"This edit would make {LEDGER} invalid ({type(e).__name__}: {e}).")
    old = {c["id"]: c for c in qa.ledger(ROOT)} if (ROOT / LEDGER).exists() else {}
    changes = []
    for cid in sorted(set(old) | set(new)):
        a, b = old.get(cid), new.get(cid)
        if a == b:
            continue
        a, b = a or {}, b or {}
        if "approved" in (a.get("status"), b.get("status")):
            changes.append(f"{cid}: status {a.get('status', 'new')} -> {b.get('status', 'removed')}")
        if a.get("permission") != b.get("permission") and "granted" in (a.get("permission"), b.get("permission")):
            changes.append(f"{cid}: customer permission {a.get('permission', 'new')} -> {b.get('permission', 'removed')}")
        if a.get("status") == "conflicted" and b.get("status") != "conflicted":
            changes.append(f"{cid}: conflict marked resolved")
    if changes:
        out("ask", "Only a person can approve claims, grant permission or resolve conflicts. Confirm: " + "; ".join(changes))


def guard_file(tool, ti, cwd, agent):
    path = rel(ti.get("file_path") or ti.get("notebook_path") or "", cwd)
    if agent == "editor-agent" and not (path or "").startswith("content/drafts/"):
        out("deny", "editor-agent may only edit files in content/drafts/.")
    if path is None:
        return
    if path.startswith(MACHINE_ONLY) or path in MACHINE_FILES:
        out("deny", f"{path} is written only by the QA scripts and hooks. Edit the draft and run the checks again.")
    if path == LEDGER:
        guard_ledger(tool, ti)
    elif path.startswith(CONTROLS):
        out("ask", f"{path} is part of the safety controls. Confirm this change.")
    elif path in HUMAN_OWNED:
        out("ask", f"{path} is owned by a person. Confirm this change.")


def guard_shell(command):
    command = command.strip()
    m = PROMOTE.fullmatch(command)
    if m:
        problems = qa.release_problems(ROOT / m.group(1), ROOT)
        if problems:
            out("deny", "Release blocked:\n- " + "\n- ".join(problems))
        out("ask", f"QA and fact-check passed for this exact version of {m.group(1)}. "
                   "Approve its release to content/approved/? This does not publish it.")
    if PUBLISH_SHELL.search(command):
        out("ask", "This command can send content outside this workspace. Confirm the destination and content.")
    protected = MACHINE_ONLY + MACHINE_FILES + CONTROLS + HUMAN_OWNED + (LEDGER, "claims.json", "content/approved")
    if not any(p.rstrip("/") in command for p in protected):
        return
    # A command naming a protected path must be made only of known read-only steps.
    bare = re.sub(r"\s*(?:2>&1|2>/dev/null)", "", command)
    if not re.search(r"[<>`]|\$\(", bare):
        steps = [s.strip() for s in re.split(r"&&|\|\||[;|\n]", bare) if s.strip()]
        if steps and all(s.split()[0] in READ_ONLY or SAFE_SCRIPTS.fullmatch(s) or
                         re.match(r"git (?:status|diff|log|show|add|commit)\b(?!.*--output)", s) for s in steps):
            return
    out("deny", "This command names a protected file and is not a recognised read-only step. "
                "Use Edit or Write for the ledger, and scripts/promote.py to release a draft.")


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from strings(v)


def plain(text):
    text = re.sub(r"<[^>]+>|\]\([^)]*\)|https?://\S+", " ", text)
    return " ".join(re.findall(r"[a-z0-9%$]+", text.lower()))


def guard_publish(tool, ti, cwd):
    if tool.startswith("mcp__"):
        action = tool.split("__", 2)[-1]
        if not PUBLISH_TOOL.search(action) or NOT_PUBLISH.search(action):
            return
    elif not PUBLISH_TOOL.search(tool):
        return
    approved = [plain(p.read_text(encoding="utf-8")) for p in (ROOT / "content/approved").glob("*.public.md")]
    texts = [s for s in strings(ti) if len(s.split()) >= 8]
    for item in ti.get("files") or []:
        path = item.get("path") if isinstance(item, dict) else item
        if isinstance(path, str):
            try:
                texts.append(Path(cwd, path).read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError):
                out("deny", f"Cannot check {path} against released content.")
    if not texts:
        out("ask", f"{tool} can publish or send content, and no body text was found to check. Confirm it.")
    for text in texts:
        if not any(plain(text) and f" {plain(text)} " in f" {a} " for a in approved):
            out("deny", "This text does not match any released file in content/approved/. "
                        "Finish QA and release the draft first. Unmatched text starts: " + text[:100])
    out("ask", f"The text matches released content. Approve {tool} to send or publish it?")


def main():
    data = json.load(sys.stdin)
    tool, ti, cwd = data["tool_name"], data.get("tool_input") or {}, data.get("cwd") or str(ROOT)
    if tool in ("Write", "Edit", "NotebookEdit"):
        guard_file(tool, ti, cwd, data.get("agent_type"))
    elif tool in ("Bash", "PowerShell"):
        guard_shell(ti.get("command", ""))
    else:
        guard_publish(tool, ti, cwd)


if __name__ == "__main__":
    main()
