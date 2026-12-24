"""Release one checked draft: python3 scripts/promote.py content/drafts/<name>.md

Re-runs every release check, then writes two files to content/approved/:
<name>.md (with citations, for audit) and <name>.public.md (clean copy to publish).
The PreToolUse hook asks a human to confirm before Claude can run this.
"""
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pmm_qa as qa


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    draft = Path(argv[0]).resolve()
    problems = qa.release_problems(draft)
    if problems:
        print("NOT RELEASED\n- " + "\n- ".join(problems))
        return 1
    text = draft.read_text(encoding="utf-8")
    out = qa.ROOT / "content/approved"
    out.mkdir(parents=True, exist_ok=True)
    (out / draft.name).write_text(text, encoding="utf-8")
    (out / f"{draft.stem}.public.md").write_text(qa.public_text(text), encoding="utf-8")
    with open(qa.ROOT / "qa/release-log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                            "asset": draft.name, "sha256": qa.sha(text)}) + "\n")
    print(f"Released content/approved/{draft.name} and {draft.stem}.public.md. Nothing has been published.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
