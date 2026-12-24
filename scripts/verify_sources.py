"""Fetch each claim's public source and check the recorded quote is still on the page.

python3 scripts/verify_sources.py [CLAIM-ID ...]
Writes qa/source-checks.json. "found" means the wording appears on that page today.
It does not mean the statement is true. It never changes the claim ledger.
"""
import datetime as dt
import html
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pmm_qa as qa


def words(text):
    text = html.unescape(text).lower().replace("’", "'").replace("‘", "'")
    return " " + " ".join(re.findall(r"[a-z0-9$%+<>.']+", re.sub(r"[.](?=\s|$)", " ", text))) + " "


def page_text(markup):
    markup = re.sub(r"<(script|style|noscript)\b.*?</\1>", " ", markup, flags=re.S | re.I)
    # Inline tags split sentences without adding a space; block tags do add one.
    markup = re.sub(r"</?(?:span|strong|b|em|i|a|u|sup|sub)\b[^>]*>", "", markup, flags=re.I)
    return words(re.sub(r"<[^>]+>", " ", markup))


def fetch(url):
    r = subprocess.run(["curl", "-sSL", "--proto", "=https", "--proto-redir", "=https", "-m", "30",
                        "--max-filesize", "8000000", "--", url], capture_output=True)
    if r.returncode:
        raise OSError(r.stderr.decode(errors="replace").strip()[:200])
    return page_text(r.stdout.decode("utf-8", errors="replace"))


def main(argv):
    claims = [c for c in qa.ledger() if not argv or c["id"] in argv]
    pages, results = {}, {}
    for c in claims:
        url = c["source_url"]
        if not url.startswith("https://"):
            path = qa.ROOT / url
            status = "found" if path.is_file() and words(c["quote"]).strip() in words(path.read_text()) else "not-found"
        else:
            if url not in pages:
                try:
                    pages[url] = fetch(url)
                except OSError as e:
                    pages[url] = e
            page = pages[url]
            # " ... " in a quote joins separate passages; every passage must be present.
            parts = [words(p).strip() for p in re.split(r"\s*\.\.\.\s*", c["quote"]) if p.strip()]
            status = f"fetch-failed: {page}" if isinstance(page, OSError) else (
                "found" if all(f" {p} " in page for p in parts) else "not-found")
        results[c["id"]] = {"status": status, "source_url": url, "checked_on": dt.date.today().isoformat()}
        print(f"{c['id']:<28} {status}")
    out = qa.ROOT / "qa/source-checks.json"
    merged = qa.load_json(out) if out.exists() else {}
    merged.update(results)
    out.write_text(json.dumps(merged, indent=2) + "\n", encoding="utf-8")
    return 0 if all(r["status"] == "found" for r in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
