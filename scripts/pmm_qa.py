"""Deterministic QA engine for marketing drafts. Python standard library only.

CLI:  python3 scripts/pmm_qa.py content/drafts/<name>.md [--no-log]
Exit: 0 = no errors, 1 = errors found, 2 = could not run.

What it can prove: a citation exists, a number or quotation matches the ledger,
a source record is complete and unexpired, a banned or risky phrase is present.
What it cannot prove: that a source is true, or that wording fairly represents it.
That judgement belongs to fact-checker-agent and then to a human.
"""
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"company-reported", "verified", "approved", "conflicted", "rejected"}
PERMISSIONS = {"granted", "not-requested", "not-required"}
KINDS = {"product", "customer", "competitor", "company", "messaging"}
REQUIRED = ("id", "kind", "subject", "claim", "values", "quote", "source_url",
            "source_type", "checked_on", "expires_on", "permission", "status")
ASSET_TYPES = {"case-study", "release-notes", "battlecard", "one-pager", "objection-doc",
               "competitor-profile", "seo-article", "email-sequence", "other"}

CITE = re.compile(r"\[C:([A-Z0-9][A-Z0-9-]*)\]")
MONTHS = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
# Numbers that describe the document or calendar rather than make a claim.
EXEMPT = [
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(rf"\b{MONTHS}\s+\d{{1,2}},?\s+(?:19|20)\d\d\b"),
    re.compile(rf"\b{MONTHS}\s+(?:19|20)\d\d\b"),
    re.compile(r"\b(?:Email|Step|Day|Week|Slide|Option|Section|Part|Variant|Touch|Tier|Appendix|Figure|Table)\s+\d+[a-z]?\b"),
]
NUMBER = re.compile(
    r"(?<![\w.,])[~<>]?[$€£]?\d[\d,]*(?:\.\d+)?(?:\s?(?:%|percent\b|x\b|[KMB]\b|thousand\b|million\b|billion\b))?\+?", re.I)
WORD_QUANTITY = re.compile(
    r"\b(?:doubl(?:e|ed|es|ing)|tripl(?:e|ed|es|ing)|quadrupl(?:e|ed|es|ing)|halv(?:e|ed|es|ing)|twice|half of|"
    r"(?:two|three|four|five|six|seven|eight|nine|ten)(?:\s|-)?(?:times|fold|percent)|"
    r"(?:two|three|four)[ -]thirds|a third of|a quarter of|tenfold|dozens of|hundreds of|thousands of|millions of)\b", re.I)
RISKY = re.compile(
    r"\b(?:the best|best-in-class|world-class|industry-leading|market-leading|market leader|leading|"
    r"the only|the first|the fastest|the most|fastest|unmatched|unrivall?ed|unparallell?ed|"
    r"guarantee[ds]?|proven|revolutionary|game[- ]chang(?:er|ing)|risk-free|always|never fails?|no other)\b|#1\b", re.I)
OUTCOME = re.compile(
    r"\b(?:increas|boost|grew|grow[ns]?\b|lift(?:s|ed)?\b|reduc|improv|cuts?\b|sav(?:e|es|ed|ing)\b|drives?\b|drove|"
    r"accelerat|eliminat|outperform)", re.I)
ABSENCE = re.compile(
    r"\b(?:lacks?|lacking|missing|without|can(?:no|')t|cannot|doesn['’]t|does not|don['’]t|do not|isn['’]t|"
    r"is not|has no|have no|no support|unable|fails? to|never|won['’]t|only offers?)\b", re.I)
NOT_OBSERVED = re.compile(r"\bnot observed (?:on|in)\b", re.I)
ATTRIBUTED = re.compile(
    r"\b(?:reports?|reported|says?|states?|stated|according to|lists?|listed|claims?|claimed|describes?|"
    r"company-reported|publishes|published)\b", re.I)
QUOTED = re.compile(r"[\"“]([^\"“”]{12,}?)[\"”]")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def ledger(root=ROOT):
    return load_json(root / "knowledge/claims.json")["claims"]


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def norm_words(text):
    text = text.lower().replace("’", "'").replace("—", " ").replace("–", " ")
    return " ".join(re.findall(r"[\w$%'+<>.]+", text)).replace(". ", " ").rstrip(".")


def norm_number(token):
    t = token.strip().lower().replace(",", "").replace("~", "")
    t = re.sub(r"\s*percent$", "%", t)
    for word, short in (("thousand", "k"), ("million", "m"), ("billion", "b")):
        t = re.sub(rf"\s*{word}", short, t)
    return re.sub(r"\s+", "", t)


def split_frontmatter(text):
    """Return (metadata, body, number of lines before the body)."""
    if not text.startswith("---\n"):
        return {}, text, 0
    end = text.find("\n---\n", 4)
    if end < 0:
        return {}, text, 0
    meta = {}
    for line in text[4:end].splitlines():
        if ":" in line and not line.startswith((" ", "#")):
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip("\"'")
    head = text[:end + 5]
    return meta, text[end + 5:], head.count("\n")


def blank_comments(text):
    """Remove comment text but keep line numbers stable."""
    return re.sub(r"<!--.*?-->", lambda m: "\n" * m.group().count("\n"), text, flags=re.S)


def sentences(body, offset):
    """Yield (line number, sentence). Code blocks are included: they still publish."""
    block, start = [], 0

    def flush():
        if block:
            joined = " ".join(block)
            for part in re.split(r"(?<=[.!?])[\"”]?\s+(?!\[C:)", joined):
                if part.strip():
                    yield start, part.strip()

    for i, raw in enumerate(body.splitlines(), offset + 1):
        line = raw.strip()
        own_block = re.match(r"(?:[-*+] |\d+[.)] |#|\||>|```)", line)
        if not line or own_block:
            yield from flush()
            block = []
        if not line or re.fullmatch(r"[|\s:-]+|```\w*", line):
            continue
        if own_block:
            line = re.sub(r"^(?:[-*+] |\d+[.)] |#+ |> ?)+", "", line)
        if not block:
            start = i
        block.append(line)
        if own_block and own_block.group()[0] in "#|":
            yield from flush()
            block = []
    yield from flush()


def public_text(text):
    """The publishable copy: no front matter, comments or citation tags."""
    _, body, _ = split_frontmatter(text)
    body = blank_comments(body)
    return re.sub(r"[ \t]*" + CITE.pattern, "", body).strip() + "\n"


def check_ledger(claims, today=None):
    """Structural problems in the ledger itself."""
    today = today or dt.date.today()
    problems, seen = [], set()
    for n, c in enumerate(claims):
        cid = c.get("id", f"#{n}")
        missing = [k for k in REQUIRED if k not in c]
        if missing:
            problems.append((cid, f"missing fields: {', '.join(missing)}"))
            continue
        if cid in seen:
            problems.append((cid, "duplicate id"))
        seen.add(cid)
        if not CITE.fullmatch(f"[C:{cid}]"):
            problems.append((cid, "id must use capitals, digits and hyphens"))
        if c["status"] not in STATUSES:
            problems.append((cid, f"unknown status {c['status']!r}"))
        if c["permission"] not in PERMISSIONS:
            problems.append((cid, f"unknown permission {c['permission']!r}"))
        if c["kind"] not in KINDS:
            problems.append((cid, f"unknown kind {c['kind']!r}"))
        if not (str(c["source_url"]).startswith("https://") or (ROOT / str(c["source_url"])).is_file()):
            problems.append((cid, "source_url must be an https URL or a file in this project"))
        if not str(c["quote"]).strip():
            problems.append((cid, "quote is empty"))
        absent = [v for v in c["values"] if str(v).lower() not in str(c["quote"]).lower()]
        if absent:
            problems.append((cid, f"values not found in the quote: {', '.join(map(str, absent))}"))
        if c["status"] == "conflicted" and not c.get("notes"):
            problems.append((cid, "conflicted claims need notes explaining the conflict"))
        try:
            if dt.date.fromisoformat(c["checked_on"]) > today:
                problems.append((cid, "checked_on is in the future"))
            dt.date.fromisoformat(c["expires_on"])
        except (ValueError, TypeError):
            problems.append((cid, "dates must be YYYY-MM-DD"))
    return problems


def check(text, claims, terms, today=None):
    """Return a report dict. Errors must be fixed; blockers stop release only."""
    today = today or dt.date.today()
    found, blockers = [], []

    def add(code, severity, line, message, fragment=""):
        found.append({"code": code, "severity": severity, "line": line,
                      "message": message, "text": fragment[:160]})

    meta, body, offset = split_frontmatter(text)
    for key in ("title", "asset_type", "audience"):
        if not meta.get(key):
            add("META_MISSING", "error", 1, f"front matter needs '{key}'")
    if meta.get("audience") not in (None, "", "internal", "external"):
        add("META_INVALID", "error", 1, "audience must be internal or external")
    if meta.get("asset_type") and meta["asset_type"] not in ASSET_TYPES:
        add("META_INVALID", "error", 1, f"asset_type must be one of {', '.join(sorted(ASSET_TYPES))}")

    problems = {}
    for cid, message in check_ledger(claims, today):
        problems.setdefault(cid, []).append(message)
    by_id = {c.get("id"): c for c in claims}
    customers = {c["subject"] for c in claims if c.get("kind") == "customer"}
    competitors = {c["subject"] for c in claims if c.get("kind") == "competitor"} | set(terms.get("competitors", []))
    company = terms.get("company", "")
    cited_all = set()

    units = [(1, meta["title"])] if meta.get("title") else []
    if meta.get("description"):
        units.append((1, meta["description"]))
    units += list(sentences(blank_comments(body), offset))

    for line, raw in units:
        ids = CITE.findall(raw)
        cited_all.update(ids)
        good = []
        for cid in ids:
            c = by_id.get(cid)
            if not c:
                add("SOURCE_UNKNOWN", "error", line, f"claim {cid} is not in the ledger", raw)
                continue
            if cid in problems:
                add("SOURCE_INVALID", "error", line, f"claim {cid}: {'; '.join(problems[cid])}", raw)
                continue
            if dt.date.fromisoformat(c["expires_on"]) < today:
                add("SOURCE_EXPIRED", "error", line, f"claim {cid} expired on {c['expires_on']}; re-check its source", raw)
            if c["status"] in ("conflicted", "rejected"):
                add("SOURCE_" + c["status"].upper(), "error", line,
                    f"claim {cid} is {c['status']}: {c.get('notes', 'no note')}", raw)
            good.append(c)

        clean = CITE.sub("", raw)
        clean = re.sub(r"\]\([^)]*\)", "]", clean)
        clean = re.sub(r"https?://\S+", "", clean)
        clean = re.sub(r"[*_`]", "", clean)

        numeric = clean
        for pattern in EXEMPT:
            numeric = pattern.sub(" ", numeric)
        for name in terms.get("numeric_names", []):
            numeric = numeric.replace(name, " ")
        allowed = {norm_number(v) for c in good for v in c["values"]}
        for m in NUMBER.finditer(numeric):
            token = m.group().strip()
            if not good:
                add("NUMBER_UNCITED", "error", line, f"number '{token}' has no claim citation", clean)
            elif norm_number(token) not in allowed:
                add("NUMBER_MISMATCH", "error", line,
                    f"number '{token}' is not a recorded value of {', '.join(c['id'] for c in good)}", clean)
        for m in WORD_QUANTITY.finditer(clean):
            if not good:
                add("NUMBER_UNCITED", "error", line, f"quantity '{m.group()}' has no claim citation", clean)
            elif norm_number(m.group()) not in allowed:
                add("NUMBER_IN_WORDS", "error", line,
                    f"write '{m.group()}' as the recorded figure, or record that wording in the claim's values", clean)

        for m in QUOTED.finditer(clean):
            if len(m.group(1).split()) < 4:
                continue
            words = norm_words(m.group(1))
            if not good:
                add("QUOTE_UNCITED", "error", line, "quotation has no claim citation", m.group(1))
            elif not any(words in norm_words(c["quote"]) for c in good):
                add("QUOTE_MISMATCH", "error", line, "quotation does not match the recorded source wording", m.group(1))

        for m in RISKY.finditer(clean):
            supported = any(m.group().lower() in c["quote"].lower() for c in good)
            add("RISKY_CLAIM", "warning" if supported else "error", line,
                f"'{m.group()}' needs evidence that says so" if not supported
                else f"'{m.group()}' appears in the source; attribute it", clean)

        def names(pool):
            return [n for n in pool if re.search(rf"(?<!\w){re.escape(n)}(?!\w)", clean, re.I)]

        internal = meta.get("audience") == "internal"
        # A title or heading may name a company without making a claim about it.
        heading_only = line == 1 or line in heading_lines(text)
        # Internal guidance to reps, such as "Do not say Punchh lacks X".
        guidance = internal and re.match(r"(?:do not|don['’]t|never|avoid)\b", clean.strip(), re.I)
        rivals = names(competitors)
        if rivals and ABSENCE.search(clean) and not NOT_OBSERVED.search(clean) and not guidance:
            after_name = any(re.search(rf"(?<!\w){re.escape(n)}(?!\w).*?{ABSENCE.pattern}", clean, re.I) for n in rivals)
            add("COMPETITOR_ABSENCE", "error" if after_name or not internal else "warning", line,
                f"do not state what {rivals[0]} lacks; write 'not observed on [page] as of [date]'", clean)
        if not good and not heading_only and not NOT_OBSERVED.search(clean) and not clean.endswith("?"):
            for name in rivals:
                add("COMPETITOR_UNCITED", "warning" if internal else "error", line,
                    f"statement about {name} has no claim citation", clean)
            for name in names(customers):
                add("CUSTOMER_UNCITED", "error", line, f"statement about {name} has no claim citation", clean)
            if company and OUTCOME.search(clean) and not rivals and not names(customers):
                add("OUTCOME_UNCITED", "warning", line, "possible outcome claim without a citation", clean)
        if good and meta.get("audience") == "internal":
            if any(c["status"] == "company-reported" for c in good) and not ATTRIBUTED.search(clean):
                add("ATTRIBUTION", "warning", line, "company-reported claim should say who reports it", clean)

        for item in terms.get("banned", []):
            if re.search(rf"(?<!\w){re.escape(item['term'])}(?!\w)", clean, re.I):
                add("BRAND_TERM", "error", line, f"avoid '{item['term']}'; {item['use']}", clean)
        if clean.count("!") > 0 and meta.get("audience") == "external":
            add("BRAND_STYLE", "warning", line, "avoid exclamation marks", clean)

    for m in re.finditer(r"\[(?:TODO|TBD|PLACEHOLDER|INSERT|NEEDS)[^\]]*\]|\b(?:TODO|TBD)\b", text):
        add("PLACEHOLDER", "error", text.count("\n", 0, m.start()) + 1, "unresolved placeholder", m.group())

    if meta.get("asset_type") == "case-study" and not any(
            by_id.get(i, {}).get("kind") == "customer" for i in cited_all):
        add("CASE_NO_EVIDENCE", "error", 1, "a case study must cite at least one customer claim")

    for cid in sorted(cited_all):
        c = by_id.get(cid)
        if not c or cid in problems:
            continue
        external = meta.get("audience") != "internal"
        if external and c["status"] != "approved":
            blockers.append(f"{cid}: status is {c['status']}, needs human approval")
        if external and c["kind"] == "customer" and c["permission"] != "granted":
            blockers.append(f"{cid}: customer permission is {c['permission']}")

    errors = sum(f["severity"] == "error" for f in found)
    return {"sha256": sha(text), "checked_on": today.isoformat(), "errors": errors,
            "warnings": len(found) - errors, "claims": sorted(cited_all),
            "release_blockers": blockers, "findings": found}


def heading_lines(text):
    return {i for i, l in enumerate(text.splitlines(), 1) if l.startswith("#")}


def asset_name(path):
    return Path(path).stem


def run(path, root=ROOT, log=True, today=None):
    path = Path(path).resolve()
    text = path.read_text(encoding="utf-8")
    report = check(text, ledger(root), load_json(root / "knowledge/brand/terms.json"), today)
    report["asset"] = path.relative_to(root.resolve()).as_posix()
    if log:
        write_report(report, root)
    return report


def write_report(report, root=ROOT):
    out = root / "qa/reports" / f"{asset_name(report['asset'])}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    previous = load_json(out).get("sha256") if out.exists() else None
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if previous != report["sha256"]:
        log_errors([{"stage": "script", "asset": report["asset"], "sha256": report["sha256"][:12], **f}
                    for f in report["findings"]], root)


def log_errors(rows, root=ROOT):
    if not rows:
        return
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    with open(root / "qa/error-log.jsonl", "a", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps({"at": now, **row}, ensure_ascii=False) + "\n")


def release_problems(path, root=ROOT, today=None):
    """Everything that stops this exact draft being released. Empty means ready."""
    path = Path(path).resolve()
    drafts = (root / "content/drafts").resolve()
    if path.parent != drafts or path.suffix != ".md":
        return ["only a .md file directly inside content/drafts/ can be released"]
    if not path.is_file():
        return [f"{path.name} does not exist"]
    report = run(path, root, log=False, today=today)
    out = [f"line {f['line']} {f['code']}: {f['message']}" for f in report["findings"] if f["severity"] == "error"]
    out += report["release_blockers"]
    review_file = root / "qa/reviews" / f"{path.stem}.json"
    if not review_file.exists():
        out.append("no fact-checker-agent review on record")
    else:
        review = load_json(review_file)
        if review.get("sha256") != report["sha256"]:
            out.append("the fact-checker reviewed a different version; run it again")
        elif review.get("result") != "pass":
            out.append("fact-checker result is fail: " + "; ".join(review.get("reasons", []))[:400])
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    try:
        report = run(args[0], log="--no-log" not in argv)
    except (OSError, ValueError, KeyError) as e:
        print(f"QA could not run: {e}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
