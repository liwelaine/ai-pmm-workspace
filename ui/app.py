"""A browser view of the workspace for product marketers. Standard library only.

python3 ui/app.py                         open it on this computer
python3 ui/app.py --export docs/index.html   write a read-only copy to share

It reads the project and runs the same checks as the hooks. It never edits,
approves, releases or publishes: those steps stay in Claude Code and the ledger.
"""
import html
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import pmm_qa as qa

MAX_BODY = 200_000
CLAIM_FIELDS = ("id", "kind", "subject", "claim", "quote", "source_url", "checked_on",
                "expires_on", "permission", "status", "notes")


def review_state(name, sha):
    path = ROOT / "qa/reviews" / f"{name}.json"
    if not path.exists():
        return "none"
    review = qa.load_json(path)
    if review.get("sha256") != sha:
        return "outdated"
    return "pass" if review.get("result") == "pass" else "fail"


def is_released(path, text):
    copy = ROOT / "content/approved" / path.name
    return copy.exists() and copy.read_text(encoding="utf-8") == text


def drafts():
    out = []
    for path in sorted((ROOT / "content/drafts").glob("*.md")):
        text = path.read_text(encoding="utf-8")
        meta, body, _ = qa.split_frontmatter(text)
        report = qa.run(path, ROOT, log=False)
        out.append({
            "name": path.stem,
            "title": qa.CITE.sub("", meta.get("title", path.stem)).strip(),
            "type": meta.get("asset_type", "other"),
            "audience": meta.get("audience", ""),
            "body": qa.blank_comments(body).strip(),
            "claims": report["claims"],
            "errors": report["errors"],
            "warnings": report["warnings"],
            "findings": report["findings"],
            "review": review_state(path.stem, report["sha256"]),
            "blockers": report["release_blockers"],
            "ready": not qa.release_problems(path, ROOT),
            "released": is_released(path, text),
        })
    return out


def page_data(live):
    claims = [{k: c.get(k, "") for k in CLAIM_FIELDS} for c in qa.ledger(ROOT)]
    return {"live": live, "drafts": drafts(), "claims": claims}


def render(live):
    # "<" is escaped so that no draft or claim can close the script element.
    data = json.dumps(page_data(live), ensure_ascii=False).replace("<", "\\u003c")
    template = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")
    return template.replace("/*DATA*/null", data, 1)


def evidence_for(finding, claims):
    """Usable ledger entries that might support a flagged sentence."""
    usable = [c for c in claims if c["status"] not in ("conflicted", "rejected")]
    text = finding["text"].lower()
    numbers = {qa.norm_number(m.group()) for m in qa.NUMBER.finditer(finding["text"])}
    scored = []
    for c in usable:
        score = 2 * bool(numbers & {qa.norm_number(v) for v in c["values"]}) + (c["subject"].lower() in text)
        if score:
            scored.append((-score, c["id"]))
    return [cid for _, cid in sorted(scored)[:4]]


def check_text(text, audience):
    audience = "internal" if audience == "internal" else "external"
    head = f"---\ntitle: Pasted text\nasset_type: other\naudience: {audience}\n---\n"
    claims = qa.ledger(ROOT)
    report = qa.check(head + text, claims, qa.load_json(ROOT / "knowledge/brand/terms.json"))
    findings = []
    for f in report["findings"]:
        f["line"] = max(1, f["line"] - head.count("\n"))
        f["evidence"] = evidence_for(f, claims) if f["code"].endswith("_UNCITED") else []
        findings.append(f)
    return {"errors": report["errors"], "warnings": report["warnings"], "findings": findings}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, body, kind):
        body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse other websites that point their own name at this computer."""
        if self.headers.get("Host", "").rsplit(":", 1)[0] in ("127.0.0.1", "localhost"):
            return True
        self.reply(403, "This page is only available on this computer.", "text/plain")
        return False

    def do_GET(self):
        if not self.local():
            return
        if self.path != "/":
            return self.reply(404, "Not found", "text/plain")
        try:
            self.reply(200, render(live=True), "text/html")
        except (OSError, ValueError, KeyError) as e:
            self.reply(500, "<h1>The workspace could not be read</h1><p>Fix this file problem, then reload: "
                            f"{html.escape(str(e))}</p>", "text/html")

    def do_POST(self):
        if not self.local():
            return
        size = int(self.headers.get("Content-Length") or 0)
        if self.path != "/check" or self.headers.get("Content-Type") != "application/json" or size > MAX_BODY:
            return self.reply(400, '{"error": "bad request"}', "application/json")
        try:
            data = json.loads(self.rfile.read(size))
            result = check_text(str(data["text"]), data.get("audience"))
        except (ValueError, KeyError, TypeError):
            return self.reply(400, '{"error": "bad request"}', "application/json")
        self.reply(200, json.dumps(result, ensure_ascii=False), "application/json")

    def log_message(self, *args):
        pass


def make_server(port=8765):
    try:
        return ThreadingHTTPServer(("127.0.0.1", port), Handler)
    except OSError:  # The port is taken, so let the system choose one.
        return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


def main(argv):
    if argv[:1] == ["--export"] and len(argv) == 2:
        out = Path(argv[1])
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(live=False), encoding="utf-8")
        print(f"Wrote {out}. It is a read-only copy of today's drafts and claims.")
        return 0
    if argv and argv != ["--no-open"]:
        print(__doc__)
        return 2
    server = make_server()
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"Open {url}\nKeep this window open. Press Control-C to stop.", flush=True)
    if not argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
