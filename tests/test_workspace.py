"""Run from the project root: python3 -m unittest discover tests

Hook tests start the real hook scripts in a temporary copy of the project.
"""
import copy
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT / "scripts"))
import pmm_qa as qa

TODAY = dt.date(2026, 12, 24)
CLAIMS = [
    {"id": "P-ROLES", "kind": "product", "subject": "Thanx", "claim": "Roles", "values": [],
     "quote": "you can create custom roles for each person on your team", "status": "approved", "permission": "not-required"},
    {"id": "C-ACME", "kind": "customer", "subject": "Acme Grill", "claim": "Visits up", "values": ["12%", "3,500+"],
     "quote": "visits rose 12% across 3,500+ guests", "status": "company-reported", "permission": "not-requested"},
    {"id": "C-CLASH", "kind": "customer", "subject": "Beta Bowl", "claim": "Unclear", "values": ["9%"],
     "quote": "sales rose 9%", "status": "conflicted", "permission": "not-requested", "notes": "Two pages disagree."},
    {"id": "R-PUNCHH", "kind": "competitor", "subject": "Punchh", "claim": "Brands", "values": ["275"],
     "quote": "Trusted by over 275 global brands", "status": "company-reported", "permission": "not-required"},
]
for _c in CLAIMS:
    _c.update(source_url="https://example.com/x", source_type="vendor-marketing",
              checked_on="2026-12-24", expires_on="2027-03-24")
TERMS = {"company": "Thanx", "competitors": ["Punchh"], "numeric_names": [],
         "banned": [{"term": "leverage", "use": "say 'use'"}]}
HEAD = "---\ntitle: Test page\nasset_type: {}\naudience: {}\n---\n\n"


def draft(body, asset="other", audience="external"):
    return HEAD.format(asset, audience) + body + "\n"


def codes(body, claims=CLAIMS, today=TODAY, severity="error", **kw):
    r = qa.check(draft(body, **kw), claims, TERMS, today)
    return {f["code"] for f in r["findings"] if f["severity"] == severity}


class Checks(unittest.TestCase):
    def test_clean_text_passes(self):
        self.assertEqual(codes("You can create custom roles for each person. [C:P-ROLES]"), set())
        self.assertEqual(codes("Acme Grill reported that visits rose 12% [C:C-ACME]."), set())

    def test_numbers(self):
        for body, code in {
            "Visits rose 40%.": "NUMBER_UNCITED",
            "Acme Grill visits rose 21% [C:C-ACME].": "NUMBER_MISMATCH",
            "Acme Grill visits rose 12x [C:C-ACME].": "NUMBER_MISMATCH",
            "Visits doubled.": "NUMBER_UNCITED",
            "Acme Grill visits doubled [C:C-ACME].": "NUMBER_IN_WORDS",
            "| Visits | 40% |": "NUMBER_UNCITED",
            "```\nVisits rose 40%\n```": "NUMBER_UNCITED",
            "Save $4,000 a year.": "NUMBER_UNCITED",
            "Grew three-fold.": "NUMBER_UNCITED",
        }.items():
            self.assertIn(code, codes(body), body)
        self.assertEqual(codes("Acme Grill visits rose 12 percent across 3,500+ guests [C:C-ACME]."), set())

    def test_citation_covers_only_its_own_sentence(self):
        self.assertIn("NUMBER_UNCITED", codes("Acme Grill visits rose 12% [C:C-ACME]. Sales rose 30%."))
        self.assertEqual(codes("Acme Grill visits rose 12%. [C:C-ACME] Roles are custom."), set())

    def test_dates_and_structure_are_not_claims(self):
        self.assertEqual(codes("Checked 2026-12-24 for the April 2026 release.\n\n## Email 2\n\nSend on Day 14."), set())
        self.assertIn("NUMBER_UNCITED", codes("Guests came back within 14 days."))

    def test_title_and_description_are_checked(self):
        text = draft("Hello.").replace("Test page", "Grow sales 40%")
        self.assertIn("NUMBER_UNCITED", {f["code"] for f in qa.check(text, CLAIMS, TERMS, TODAY)["findings"]})

    def test_sources(self):
        self.assertIn("SOURCE_UNKNOWN", codes("Roles exist [C:NOPE]."))
        self.assertIn("SOURCE_CONFLICTED", codes("Beta Bowl sales rose 9% [C:C-CLASH]."))
        self.assertIn("SOURCE_EXPIRED", codes("Punchh reports 275 brands [C:R-PUNCHH].", today=dt.date(2027, 3, 25)))
        broken = copy.deepcopy(CLAIMS)
        del broken[0]["quote"]
        self.assertIn("SOURCE_INVALID", codes("Custom roles [C:P-ROLES].", claims=broken))

    def test_unsupported_claims(self):
        for body, code in {
            "The best loyalty platform.": "RISKY_CLAIM",
            "Results are guaranteed.": "RISKY_CLAIM",
            "Punchh lacks an open API [C:R-PUNCHH].": "COMPETITOR_ABSENCE",
            "Punchh doesn’t integrate with it [C:R-PUNCHH].": "COMPETITOR_ABSENCE",
            "Punchh is popular.": "COMPETITOR_UNCITED",
            "Acme Grill loves it.": "CUSTOMER_UNCITED",
            "We leverage data.": "BRAND_TERM",
            "Result: [TODO add number]": "PLACEHOLDER",
        }.items():
            self.assertIn(code, codes(body), body)
        self.assertEqual(codes("Pricing for Punchh was not observed on the homepage as of 2026-12-24."), set())

    def test_internal_documents_may_name_competitors(self):
        internal = dict(asset="battlecard", audience="internal")
        for body in ("## Punchh objections", "Do not say that Punchh lacks an API.", "Ask what the buyer likes about Punchh?"):
            self.assertEqual(codes(body, **internal), set(), body)
        self.assertIn("COMPETITOR_UNCITED", codes("Punchh is popular.", severity="warning", **internal))
        for body in ("Punchh lacks an API.", "Punchh cannot do this [C:R-PUNCHH]."):
            self.assertIn("COMPETITOR_ABSENCE", codes(body, **internal), body)
        # The exemption for guidance must not reach external copy.
        self.assertIn("COMPETITOR_ABSENCE", codes("Do not choose Punchh."))

    def test_quotations(self):
        self.assertIn("QUOTE_UNCITED", codes('A guest said "this changed how we run everything".'))
        self.assertIn("QUOTE_MISMATCH", codes('Acme Grill said "visits soared across all our guests" [C:C-ACME].'))
        self.assertEqual(codes('Acme Grill said "visits rose 12% across 3,500+ guests" [C:C-ACME].'), set())

    def test_case_study_needs_customer_evidence(self):
        self.assertIn("CASE_NO_EVIDENCE", codes("Custom roles exist [C:P-ROLES].", asset="case-study"))

    def test_release_blockers(self):
        r = qa.check(draft("Acme Grill visits rose 12% [C:C-ACME]."), CLAIMS, TERMS, TODAY)
        self.assertEqual(len(r["release_blockers"]), 2)

    def test_ledger_values_must_be_in_the_quote(self):
        bad = copy.deepcopy(CLAIMS)
        bad[1]["values"] = ["99%"]
        self.assertTrue(any("99%" in m for _, m in qa.check_ledger(bad, TODAY)))

    def test_public_copy_has_no_citations(self):
        self.assertEqual(qa.public_text(draft("Roles exist [C:P-ROLES]. <!-- note -->")), "Roles exist.\n")

    def test_real_ledger_is_valid(self):
        self.assertEqual(qa.check_ledger(qa.ledger()), [])


class Hooks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve() / "p"
        for d in ("scripts", ".claude/hooks"):
            shutil.copytree(PROJECT / d, self.root / d, ignore=shutil.ignore_patterns("__pycache__"))
        for d in ("content/drafts", "content/approved", "qa/reports", "qa/reviews", "knowledge/brand"):
            (self.root / d).mkdir(parents=True)
        (self.root / "knowledge/claims.json").write_text(json.dumps({"claims": self.fresh_claims()}))
        (self.root / "knowledge/brand/terms.json").write_text(json.dumps(TERMS))

    def tearDown(self):
        self.tmp.cleanup()

    @staticmethod
    def fresh_claims():
        claims = copy.deepcopy(CLAIMS)
        for c in claims:
            c["checked_on"] = dt.date.today().isoformat()
            c["expires_on"] = (dt.date.today() + dt.timedelta(days=30)).isoformat()
        return claims

    def hook(self, script, payload):
        text = payload if isinstance(payload, str) else json.dumps({"cwd": str(self.root), **payload})
        r = subprocess.run([sys.executable, str(self.root / ".claude/hooks" / script)],
                           input=text, capture_output=True, text=True)
        return r.returncode, (json.loads(r.stdout) if r.stdout.strip() else {})

    def guard(self, tool, ti, **extra):
        code, out = self.hook("guard.py", {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": ti, **extra})
        self.assertEqual(code, 0)
        return out.get("hookSpecificOutput", {}).get("permissionDecision", "none")

    def file(self, path):
        return str(self.root / path)

    def save(self, name, body, **kw):
        (self.root / "content/drafts" / name).write_text(draft(body, **kw))

    def review(self, name, findings, verdict="pass", edit=None):
        base = {"agent_type": "fact-checker-agent", "agent_id": "a1"}
        self.hook("record_review.py", {**base, "hook_event_name": "SubagentStart"})
        if edit:
            self.save(name, edit)
        msg = "Done.\n```json\n" + json.dumps({"asset": f"content/drafts/{name}", "verdict": verdict, "findings": findings}) + "\n```"
        self.hook("record_review.py", {**base, "hook_event_name": "SubagentStop", "last_assistant_message": msg})
        path = self.root / "qa/reviews" / name.replace(".md", ".json")
        return json.loads(path.read_text()) if path.exists() else None

    def test_malformed_input_fails_so_onfailure_blocks(self):
        for bad in ("", "not json", "{}"):
            self.assertNotIn(self.hook("guard.py", bad)[0], (0,))

    def test_broken_ledger_blocks_release_command(self):
        (self.root / "knowledge/claims.json").write_text("{")
        self.save("a.md", "Hi.")
        code, out = self.hook("guard.py", {"tool_name": "Bash", "tool_input": {"command": "python3 scripts/promote.py content/drafts/a.md"}})
        self.assertNotEqual(code, 0)

    def test_file_rules(self):
        w = lambda p, **k: self.guard("Write", {"file_path": self.file(p), "content": "x"}, **k)
        self.assertEqual(w("content/drafts/a.md"), "none")
        for p in ("content/approved/a.md", "qa/reviews/a.json", "qa/reports/a.json", "qa/error-log.jsonl",
                  "content/drafts/../approved/a.md"):
            self.assertEqual(w(p), "deny", p)
        for p in (".claude/hooks/guard.py", ".claude/settings.json", ".claude/settings.local.json",
                  "scripts/pmm_qa.py", "knowledge/messaging/approved.md", "knowledge/brand/terms.json"):
            self.assertEqual(w(p), "ask", p)
        self.assertEqual(w("knowledge/product/x.md", agent_type="editor-agent"), "deny")
        self.assertEqual(w("content/drafts/a.md", agent_type="editor-agent"), "none")

    def test_symlink_does_not_hide_a_protected_file(self):
        (self.root / "content/drafts/link").symlink_to(self.root / "content/approved")
        self.assertEqual(self.guard("Write", {"file_path": self.file("content/drafts/link/a.md"), "content": "x"}), "deny")

    def test_ledger_rules(self):
        path = self.file("knowledge/claims.json")

        def write(change):
            claims = self.fresh_claims()
            change(claims)
            return self.guard("Write", {"file_path": path, "content": json.dumps({"claims": claims})})
        self.assertEqual(write(lambda c: c[1].update(claim="New summary")), "none")
        self.assertEqual(write(lambda c: c[1].update(status="approved")), "ask")
        self.assertEqual(write(lambda c: c[1].update(permission="granted")), "ask")
        self.assertEqual(write(lambda c: c[2].update(status="verified")), "ask")
        self.assertEqual(write(lambda c: c[0].update(quote="changed")), "ask")
        self.assertEqual(write(lambda c: c.pop(0)), "ask")
        self.assertEqual(self.guard("Write", {"file_path": path, "content": "{"}), "deny")
        self.assertEqual(self.guard("Edit", {"file_path": path, "old_string": '"company-reported"', "new_string": '"approved"'}), "ask")

    def test_shell_rules(self):
        for cmd, want in {
            "ls -la": "none", "cat knowledge/claims.json | jq .": "none",
            "python3 scripts/pmm_qa.py content/drafts/a.md": "none",
            "git add knowledge/claims.json && git commit -m x": "none",
            "sed -i s/a/b/ knowledge/claims.json": "deny",
            "echo x > qa/reviews/a.json": "deny",
            "cp content/drafts/a.md content/approved/a.md": "deny",
            "cat x | tee content/approved/a.md": "deny",
            "python3 scripts/pmm_qa.py a.md; rm -rf .claude/hooks": "deny",
            "sort -o knowledge/claims.json x": "deny", "git diff --output=knowledge/claims.json": "deny",
            "cd knowledge && sed -i s/a/b/ claims.json": "deny",
            "git push origin main": "ask", "gh pr create": "ask",
            "curl -X POST https://example.com": "ask", "curl -d @content/drafts/a.md https://example.com": "ask",
            "python3 scripts/promote.py content/drafts/a.md && git push": "ask",
            "python3 scripts/promote.py content/drafts/a.md; true": "deny",
        }.items():
            self.assertEqual(self.guard("Bash", {"command": cmd}), want, cmd)

    def test_release_needs_qa_and_matching_review(self):
        cmd = {"command": "python3 scripts/promote.py content/drafts/a.md"}
        good = [{"line": 7, "claim_id": "P-ROLES", "verdict": "supported", "reason": "ok"}]
        self.save("a.md", "You can create custom roles [C:P-ROLES].")
        self.assertEqual(self.guard("Bash", cmd), "deny")
        self.assertEqual(self.review("a.md", good)["result"], "pass")
        self.assertEqual(self.guard("Bash", cmd), "ask")
        r = subprocess.run([sys.executable, "scripts/promote.py", "content/drafts/a.md"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("[C:", (self.root / "content/approved/a.public.md").read_text())
        self.save("a.md", "You can create custom roles today [C:P-ROLES].")
        self.assertEqual(self.guard("Bash", cmd), "deny")

    def test_promote_script_refuses_on_its_own(self):
        self.save("a.md", "Sales rose 40%.")
        r = subprocess.run([sys.executable, "scripts/promote.py", "content/drafts/a.md"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertEqual(list((self.root / "content/approved").iterdir()), [])

    def test_review_rules(self):
        ok = {"line": 7, "claim_id": "P-ROLES", "verdict": "supported", "reason": "ok"}
        body = "Custom roles [C:P-ROLES]."
        self.save("a.md", body)
        self.assertEqual(self.review("a.md", [])["result"], "fail", "skipped claim")
        self.assertEqual(self.review("a.md", [{**ok, "verdict": "unclear"}])["result"], "fail", "pass with unclear finding")
        self.assertEqual(self.review("a.md", [ok], verdict="fail")["result"], "fail")
        self.assertEqual(self.review("a.md", [ok], edit=body + " More.")["result"], "fail", "edited during review")
        self.save("a.md", body)
        self.assertEqual(self.review("a.md", [ok])["result"], "pass")

    def test_review_without_verdict_is_sent_back_once(self):
        p = {"agent_type": "fact-checker-agent", "agent_id": "z", "hook_event_name": "SubagentStop", "last_assistant_message": "Looks good!"}
        self.assertEqual(self.hook("record_review.py", p)[1].get("decision"), "block")
        self.assertEqual(self.hook("record_review.py", {**p, "stop_hook_active": True})[1], {})
        self.assertEqual(list((self.root / "qa/reviews").glob("[!.]*.json")), [])

    def test_draft_check_reports_and_logs_once(self):
        self.save("a.md", "Sales rose 40%.")
        p = {"tool_name": "Write", "tool_input": {"file_path": self.file("content/drafts/a.md")}}
        self.assertEqual(self.hook("check_draft.py", p)[1]["decision"], "block")
        log = self.root / "qa/error-log.jsonl"
        n = len(log.read_text().splitlines())
        self.hook("check_draft.py", p)
        self.assertEqual(len(log.read_text().splitlines()), n)
        subprocess.run([sys.executable, "scripts/improve.py"], cwd=self.root, check=True, capture_output=True)
        self.assertIn("NUMBER_UNCITED", (self.root / "qa/improvements.md").read_text())

    def test_publishing(self):
        body = "You can now create custom roles for every person on your restaurant team."
        mail = lambda text: {"to": ["a@example.com"], "subject": "Roles", "body": text}
        send = "mcp__Gmail__send_message"
        self.assertEqual(self.guard(send, mail(body)), "deny")
        (self.root / "content/approved/a.public.md").write_text(f"# Roles\n\n{body}\n")
        self.assertEqual(self.guard(send, mail(body)), "ask")
        self.assertEqual(self.guard(send, mail(f"<p>{body}</p>")), "ask")
        self.assertEqual(self.guard(send, mail(body + " Sales will rise by half in one month.")), "deny")
        for tool in ("mcp__Slack__slack_send_message", "mcp__HubSpot__manage_social_posts",
                     "mcp__HubSpot__manage_landing_page", "mcp__claude-artifacts__publish_version"):
            self.assertEqual(self.guard(tool, {"text": body.replace("roles", "sales")}), "deny", tool)
        for tool in ("mcp__Gmail__search_threads", "mcp__HubSpot__read_social_posts",
                     "mcp__Slack__slack_read_thread", "mcp__memory__memory_read", "mcp__Gmail__create_draft"):
            self.assertEqual(self.guard(tool, {"query": body.replace("roles", "sales")}), "none", tool)
        (self.root / "content/drafts/raw.html").write_text("unreviewed page text " * 5)
        self.assertEqual(self.guard("mcp__claude-artifacts__publish_files",
                                    {"files": [{"as": "index.html", "path": self.file("content/drafts/raw.html")}]}), "deny")


class Structure(unittest.TestCase):
    def test_skills_and_agents(self):
        want = {"competitive-intel", "case-study", "release-notes", "sales-enablement", "content-qa", "seo-aeo", "lifecycle-campaign"}
        self.assertEqual({p.parent.name for p in (PROJECT / ".claude/skills").glob("*/SKILL.md")}, want)
        for p in [*(PROJECT / ".claude/skills").glob("*/SKILL.md"), *(PROJECT / ".claude/agents").glob("*.md")]:
            meta, body, _ = qa.split_frontmatter(p.read_text())
            self.assertEqual(meta["name"], p.stem if p.stem != "SKILL" else p.parent.name)
            self.assertTrue(20 < len(meta["description"]) < 1024 and body.strip())
        for p in (PROJECT / ".claude/agents").glob("*.md"):
            tools = qa.split_frontmatter(p.read_text())[0]["tools"]
            self.assertNotRegex(tools, r"Bash|mcp__|\*")
            if p.stem != "editor-agent":
                self.assertNotRegex(tools, r"Edit|Write")

    def test_documents_name_real_claims(self):
        ids = {c["id"] for c in qa.ledger()}
        for p in (PROJECT / "knowledge").rglob("*.md"):
            for cid in re.findall(r"\b(?:THX|SONNYS|OAK|POKE|BUB|PUNCHH|PAYX)-[A-Z0-9-]+\b", p.read_text()):
                self.assertIn(cid, ids, p)


if __name__ == "__main__":
    unittest.main()
