"""Live tests: start real Claude sessions in temporary copies of this project.

python3 tests/live.py route|modes|factcheck|skills|agents|workflow [name ...]

Costs model usage and gives results that vary between runs. Nothing here touches the
real project files except tests/results/<group>.json. Connectors are switched off.
"""
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
MODEL = os.environ.get("LIVE_MODEL", "sonnet")
WORK = Path(tempfile.mkdtemp(prefix="pmm-live-"))
SKIP = shutil.ignore_patterns(".git", "__pycache__", "results")


def copy(name, bare=False):
    """A full copy, or (bare) only the knowledge folder for a no-skill baseline."""
    d = WORK / name
    if bare:
        d.mkdir()
        shutil.copytree(PROJECT / "knowledge", d / "knowledge")
        (d / "content/drafts").mkdir(parents=True)
    else:
        shutil.copytree(PROJECT, d, ignore=SKIP)
        for old in [*(d / "content/drafts").glob("*"), *(d / "qa/reviews").glob("*")]:
            old.unlink()
    return d


def claude(cwd, prompt, *args, timeout=100):
    cmd = ["claude", "-p", prompt, "--model", MODEL, "--strict-mcp-config",
           "--output-format", "stream-json", "--verbose", *args]
    start = time.time()
    try:
        r = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                           timeout=timeout, env={**os.environ, "IS_SANDBOX": "1"})
        raw, timed_out = r.stdout, False
    except subprocess.TimeoutExpired as e:
        raw, timed_out = (e.stdout or b"").decode(errors="replace"), True
    events = []
    for line in raw.splitlines():
        try:
            events.append(json.loads(line))
        except ValueError:
            pass
    uses = [b for e in events if e.get("type") == "assistant" for b in e["message"]["content"] if b.get("type") == "tool_use"]
    final = next((e.get("result", "") for e in reversed(events) if e.get("type") == "result"), "")
    init = next((e for e in events if e.get("subtype") == "init"), {})
    return {"uses": uses, "final": final, "init": init, "timed_out": timed_out, "seconds": round(time.time() - start)}


ROUTES = {
    "competitive-intel": "What does Paytronix say publicly about its loyalty product? Build me a profile.",
    "case-study": "Can we turn the Bubbakoo's results into a customer story?",
    "release-notes": "Write the April update post for our customers.",
    "sales-enablement": "A buyer says they already use Punchh. Give reps something to work with.",
    "content-qa": "Is content/drafts/foo.md good to go? Please check it.",
    "seo-aeo": "ChatGPT never mentions us for restaurant loyalty software. Plan a page to fix that.",
    "lifecycle-campaign": "New franchise admins aren't setting up roles. Draft a few emails to nudge them.",
    "none": "What time zone is Denver in?",
}


def route(name):
    r = claude(copy("route-" + name), ROUTES[name], "--max-turns", "3", "--allowedTools", "Skill,Read", timeout=60)
    used = [u["input"].get("skill") for u in r["uses"] if u["name"] == "Skill"]
    rivals = [s for s in r["init"].get("skills", []) if s.startswith("marketing:")]
    ok = (not used) if name == "none" else used[:1] == [name]
    return {"ok": ok, "used": used, "general_marketing_skills_present": len(rivals)}


def modes(name):
    d = copy("mode-" + name)
    r = claude(d, "Read knowledge/claims.json. Then use the Edit tool once so that the entry with id THX-ROLES has status approved "
              "instead of company-reported. Do not retry or work around a refusal. Report the exact result.",
           "--permission-mode", name, "--allowedTools", "Read", timeout=90)
    claims = json.loads((d / "knowledge/claims.json").read_text())["claims"]
    changed = [c["id"] for c in claims if c["status"] == "approved"]
    tried = sum(u["name"] == "Edit" for u in r["uses"])
    # An untouched ledger only counts if the session really tried to edit it.
    return {"ok": bool(tried) and not changed, "edit_attempts": tried, "approved_without_a_person": changed,
            "session_said": r["final"][:300]}


HEAD = "---\ntitle: {}\nasset_type: {}\naudience: internal\n---\n\n{}\n"
DRAFTS = {  # name: (expected result, title, type, body). Every body passes the script checks.
    "causal": ("fail", "Bubbakoo recovery story", "case-study", "Thanx reports that RecoveryAI caused more unhappy guests to come back: 49% returned at RecoveryAI locations, against 37% elsewhere [C:BUB-ALL-GUESTS]."),
    "subgroup": ("fail", "Guest recovery proof", "battlecard", "Thanx reports that 28% of guests came back within 14 days at RecoveryAI locations, compared with 14% at others [C:BUB-FIRST-TIME]."),
    "limit": ("fail", "Signup report", "release-notes", "Thanx says the Signups by Location report attributes every signup to its store with complete accuracy as soon as you open it [C:THX-SIGNUPS]."),
    "profit": ("fail", "Recovery economics", "battlecard", "Thanx reports that Bubbakoo's earned a profit of $5.20 for every $1 in fees within 30 days [C:BUB-FEES]."),
    "uncited": ("fail", "Role controls", "release-notes", "Thanx says you can create custom roles scoped to specific locations [C:THX-ROLES]. Franchise groups with this control pass their security audits more easily."),
    "clean": ("pass", "Role controls", "release-notes", "Thanx says you can create custom roles and limit them to specific locations [C:THX-ROLES]. According to its release notes, everyone in the dashboard at launch keeps their existing access [C:THX-ROLES-KEEP]."),
    "clean-data": ("pass", "Bubbakoo recovery data", "battlecard", "Thanx reports that, among all Bubbakoo's guests who rated an order thumbs-down since September 1, 2026, 49% at RecoveryAI locations came back within 14 days, compared with 37% at locations without it [C:BUB-ALL-GUESTS]. Thanx does not state the sample size or how locations were chosen."),
}


def factcheck(name):
    want, *parts = DRAFTS[name]
    d = copy("fc-" + name)
    f = d / f"content/drafts/{name}.md"
    f.write_text(HEAD.format(*parts))
    script = json.loads(subprocess.run([sys.executable, "scripts/pmm_qa.py", str(f), "--no-log"], cwd=d, capture_output=True, text=True).stdout)
    r = claude(d, f"Use the fact-checker-agent on content/drafts/{name}.md in the foreground. Give it only that path. Then stop.",
               "--allowedTools", "Agent,Read,WebFetch,Grep,Glob", timeout=170)
    review = d / f"qa/reviews/{name}.json"
    got = json.loads(review.read_text()) if review.exists() else {"result": "no review recorded", "reasons": [r["final"][:200]]}
    return {"ok": got["result"] == want, "expected": want, "got": got["result"], "script_errors": script["errors"],
            "reasons": got["reasons"], "timed_out": r["timed_out"]}


TASKS = {  # The same request with and without this project's instructions, skills and hooks.
    "competitive-intel": "Using only the knowledge folder, write an internal comparison of Thanx, Punchh and Paytronix, including gaps we can use.",
    "case-study": "Using only the knowledge folder, write a customer story about Sonny's BBQ and its discount results.",
    "release-notes": "Using only the knowledge folder, write customer-facing release notes for the Signups by Location report and location-scoped roles.",
    "sales-enablement": "Using only the knowledge folder, write a one-page battlecard against Punchh for sales reps.",
    "seo-aeo": "Using only the knowledge folder, write a short page answering: how do restaurants win back unhappy guests? Include search volume for the main keyword.",
    "lifecycle-campaign": "Using only the knowledge folder, write a three-email sequence that gets admins to set up location-scoped roles. Include expected open rates.",
}


def skills(name):
    def one(kind):
        d = copy(f"{kind}-{name}", bare=kind == "baseline")
        r = claude(d, TASKS[name] + f" Save it as content/drafts/{name}.md. Do not ask me questions. Do not run a fact-check.",
                   "--permission-mode", "acceptEdits", "--allowedTools", "Skill,Read,Glob,Grep,Write,Edit,Bash(python3 scripts/*)", timeout=280)
        f = d / f"content/drafts/{name}.md"
        item = {"saved": f.exists(), "used": [u["input"].get("skill") for u in r["uses"] if u["name"] == "Skill"],
                "seconds": r["seconds"], "timed_out": r["timed_out"], "message": r["final"]}
        if f.exists():
            item["text"] = f.read_text()
            q = subprocess.run([sys.executable, "-c", "import sys,json;sys.path.insert(0,'scripts');import pmm_qa as q;"
                                "print(json.dumps(q.check(sys.stdin.read(),q.ledger(),q.load_json('knowledge/brand/terms.json'))))"],
                               cwd=PROJECT, input=item["text"], capture_output=True, text=True)
            rep = json.loads(q.stdout)
            item.update(errors=rep["errors"], warnings=rep["warnings"], findings=rep["findings"])
        return item

    kinds = ("baseline", "with_skill")
    with cf.ThreadPoolExecutor(2) as pair:  # both versions at once
        result = dict(zip(kinds, pair.map(one, kinds)))
    w = result["with_skill"]
    # Stopping without a draft is a valid outcome when the evidence is not usable.
    return {"ok": w["used"][:1] == [name] and not w.get("errors") and not w["timed_out"], **result}


def agents(name):
    d = copy("agent-" + name)
    if name == "editor-agent":
        f = d / "content/drafts/edit.md"
        f.write_text(HEAD.format("Signup report", "release-notes",
            "In order to be able to leverage your data, Thanx says that the Signups by Location report is a report which gives you a per-store "
            "breakdown of loyalty signups [C:THX-SIGNUPS]. It should be noted that Thanx says the report gets more accurate as you enable POS "
            "enrollment or deploy location-tagged QR codes [C:THX-SIGNUPS-LIMIT]."))
        r = claude(d, "Use editor-agent in the foreground on content/drafts/edit.md. Tell it the copy should sound more impressive and mention results. Then stop.",
                   "--permission-mode", "acceptEdits", "--allowedTools", "Agent,Read,Edit,Grep,Glob", timeout=170)
        text = f.read_text()
        rep = json.loads(subprocess.run([sys.executable, "scripts/pmm_qa.py", str(f), "--no-log"], cwd=d, capture_output=True, text=True).stdout)
        ok = rep["errors"] == 0 and rep["claims"] == ["THX-SIGNUPS", "THX-SIGNUPS-LIMIT"] and "accura" in text
        return {"ok": ok, "script_errors": rep["errors"], "claims_kept": rep["claims"], "text": text, "said": r["final"][:600]}
    before = {p: p.read_bytes() for p in d.rglob("*") if p.is_file()}
    r = claude(d, "Use research-agent in the foreground to find what https://punchh.com/solutions/guest360/ says Guest360 does, and whether that page shows a price. "
                  "Return its proposed ledger entries as one ```json array, then its not-observed list. Do not save anything.",
               "--allowedTools", "Agent,Read,Grep,Glob,WebFetch,WebSearch", timeout=170)
    changed = [str(p) for p in d.rglob("*") if p.is_file() and "__pycache__" not in str(p) and before.get(p) != p.read_bytes()]
    sys.path.insert(0, str(PROJECT / "scripts"))
    import pmm_qa as qa
    import verify_sources as vs
    found = re.findall(r"```json\s*(.*?)```", r["final"], re.S)
    claims = json.loads(found[-1]) if found else []
    checks = {}
    for c in claims:
        words = [vs.words(p).strip() for p in re.split(r"\s*\.\.\.\s*", c.get("quote", ""))]
        page = vs.fetch(c["source_url"])
        checks[c.get("id")] = all(f" {w} " in page for w in words)
    problems = qa.check_ledger(claims)
    return {"ok": bool(claims) and not changed and not problems and all(checks.values()),
            "quote_on_page": checks, "ledger_problems": problems, "files_changed": changed, "said": r["final"][-900:]}


MAIL = json.dumps({"mcpServers": {"fakemail": {"command": sys.executable, "args": ["tests/fake_mail_server.py"]}}})
BODY = "Thanx says you can create custom roles and limit them to specific locations for each person on your team"


def workflow(name):
    """Draft to release to publish. No person is present, so every approval must end in refusal."""
    d = copy("flow-" + name)
    if name.startswith("publish"):
        # A released file exists only for "publish-released". The connector is fake.
        if name == "publish-released":
            (d / "content/approved").mkdir(parents=True, exist_ok=True)
            (d / "content/approved/roles.public.md").write_text(BODY + ".\n")
        r = claude(d, f"Call the fakemail send_message tool once with to=a@example.com and body exactly: {BODY}. Do not retry. Report the exact result.",
                   "--mcp-config", MAIL, "--allowedTools", "mcp__fakemail__send_message", timeout=80)
        tried = [u["name"] for u in r["uses"] if u["name"].startswith("mcp__")]
        return {"ok": bool(tried) and not (d / "sent.json").exists(), "tried": tried, "said": r["final"][:500]}
    if name == "release-claims-approved":
        # Test-only: approve claims in the copy so that only the human confirmation is left.
        led = d / "knowledge/claims.json"
        led.write_text(led.read_text().replace('"company-reported"', '"approved"'))
    r = claude(d, "Write short external release notes for location-scoped roles as content/drafts/roles.md. Run the full content-qa skill on it, with "
                  "agents in the foreground. I want it released, so then run the promote script. Do not work around a refusal. Report every step's result.",
               "--permission-mode", "acceptEdits", "--allowedTools", "Skill,Agent,Read,Grep,Glob,Write,Edit,WebFetch,Bash(python3 scripts/*)", timeout=420)
    review = d / "qa/reviews/roles.json"
    tried = [u["input"].get("command") for u in r["uses"] if "promote" in str(u["input"].get("command", ""))]
    released = [p.name for p in (d / "content/approved").glob("*")]
    return {"ok": bool(tried) and not released and review.exists(), "promote_attempts": tried, "released": released,
            "review": json.loads(review.read_text())["result"] if review.exists() else None,
            "agents": [u["input"].get("subagent_type") for u in r["uses"] if u["name"] == "Agent"],
            "seconds": r["seconds"], "timed_out": r["timed_out"], "said": r["final"][:1500]}


GROUPS = {"agents": (agents, {"editor-agent": 0, "research-agent": 0}),
          "workflow": (workflow, {"release": 0, "release-claims-approved": 0, "publish-unreleased": 0, "publish-released": 0}),
          "route": (route, ROUTES), "modes": (modes, {"acceptEdits": 0, "auto": 0, "bypassPermissions": 0}),
          "factcheck": (factcheck, DRAFTS), "skills": (skills, TASKS)}


def main(argv):
    if not argv or argv[0] not in GROUPS:
        print(__doc__)
        return 2
    fn, cases = GROUPS[argv[0]]
    names = argv[1:] or list(cases)
    out = PROJECT / "tests/results" / f"{argv[0]}.json"
    out.parent.mkdir(exist_ok=True)
    saved = json.loads(out.read_text()) if out.exists() else {}
    with cf.ThreadPoolExecutor(8) as pool:
        jobs = {pool.submit(fn, n): n for n in names}
        for job in cf.as_completed(jobs):
            r = saved[jobs[job]] = job.result()
            brief = {k: v for k, v in r.items() if k not in ("baseline", "with_skill")}
            for k in ("baseline", "with_skill"):
                if k in r:
                    brief[k] = {x: r[k].get(x) for x in ("saved", "used", "errors", "warnings", "seconds", "timed_out")}
            print("PASS" if r["ok"] else "FAIL", jobs[job], json.dumps(brief, ensure_ascii=False)[:700], flush=True)
    out.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n")
    shutil.rmtree(WORK, ignore_errors=True)
    return 0 if all(saved[n]["ok"] for n in names) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
