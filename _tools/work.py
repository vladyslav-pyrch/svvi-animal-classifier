"""Create one change record at a time and validate its prerequisite receipts."""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGES = (("01_scope", "scope.md"), ("02_change", "change.md"),
          ("03_verify", "verification.md"))


def check_record(record: Path, previous: int) -> tuple[bool, str]:
    """Accept an edited record with a current, explicit, evidenced verdict."""
    receipt = record.with_name("check.md")
    if not receipt.is_file():
        return False, "awaiting check.md"
    lines = receipt.read_text(encoding="utf-8-sig").splitlines()
    verdict = lines[0].strip() if lines else ""
    if verdict.startswith("fail: ") and verdict[6:].strip():
        return False, verdict
    if verdict != "pass" or not "".join(lines[1:]).strip():
        return False, "expected pass with evidence on the following lines, or fail: reason"
    if receipt.stat().st_mtime_ns < max(previous, record.stat().st_mtime_ns):
        return False, "stale check.md, recheck after the latest edit or upstream verdict"
    content = record.read_text(encoding="utf-8-sig").strip()
    template = (ROOT / "_templates" / record.name).read_text(encoding="utf-8")
    if not content or any(prompt in content for prompt in re.findall(r"\[[^\]\n]+\]", template)):
        return False, "empty record or unfilled template prompt"
    return True, "pass"


def run(action: str, slug: str) -> int:
    """Stop at the earliest unfinished step without overwriting existing work."""
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug) or re.fullmatch(
        r"con|prn|aux|nul|(?:com|lpt)[0-9]", slug
    ):
        raise ValueError("use a unique, lowercase kebab-case name such as upload-errors")
    prior = 0
    for index, (stage, name) in enumerate(STAGES):
        folder = ROOT / "workflow" / stage
        record = folder / "output" / slug / name
        if index == 0 and action == "start" and record.parent.exists():
            raise ValueError("name already in use, run status to resume")
        if not record.is_file():
            if (index == 0 and action == "start") or (index > 0 and action == "next"):
                record.parent.mkdir(parents=True, exist_ok=True)
                template = (ROOT / "_templates" / name).read_text(encoding="utf-8")
                with record.open("x", encoding="utf-8", newline="\n") as out:
                    out.write(template)
                print("Read", (folder / "CONTEXT.md").relative_to(ROOT))
                print("Fill", record.relative_to(ROOT))
                return 0
            print(stage, "missing record, run", "start" if index == 0 else "next", slug)
            return 1
        passed, reason = check_record(record, prior)
        print(record.relative_to(ROOT), reason)
        if not passed:
            return 1
        prior = record.with_name("check.md").stat().st_mtime_ns
    print(slug, "complete")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("start", "status", "next"))
    parser.add_argument("slug")
    args = parser.parse_args()
    try:
        raise SystemExit(run(args.action, args.slug))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
