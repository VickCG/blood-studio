"""Check shared agent instructions and relative Markdown file links."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]


def check(root):
    for name in ("AGENTS.md", "README.md"):
        path = root / name
        if not path.is_file() or not path.read_text(encoding="utf-8").strip():
            yield f"Missing or empty: {name}"
    claude = root / "CLAUDE.md"
    if not claude.is_file() or claude.read_text(encoding="utf-8").strip() != "@AGENTS.md":
        yield "CLAUDE.md must import @AGENTS.md as its only instruction"
    for doc in root.rglob("*.md"):
        if {".git", "private"}.intersection(doc.relative_to(root).parts):
            continue
        for link in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
            target = link.split("#", 1)[0]
            if not target or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                continue
            path = (doc.parent / target).resolve()
            if root not in path.parents or not path.exists():
                yield f"{doc.relative_to(root)}: invalid local link {link}"


if __name__ == "__main__":
    errors = list(check(ROOT))
    if errors:
        sys.exit("\n".join(errors))
    print("Shared agent instructions and local Markdown links passed.")
