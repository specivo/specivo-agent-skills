#!/usr/bin/env python3
"""Generate the per-client wrappers from the single source of truth.

`shared/conventions.md` is the canonical, vendor-neutral body. Edit THAT file,
then run this script to regenerate:

  claude/SKILL.md      Claude Agent Skills format (YAML frontmatter + body)
  cursor/.cursorrules  Cursor rules (plain body)
  codex/AGENTS.md      Codex / generic AGENTS.md (plain body)

Usage:  python scripts/build.py [--check]

  --check  exit non-zero if any wrapper is stale (for CI), writing nothing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BODY = ROOT / "shared" / "conventions.md"

# Claude Agent Skills frontmatter. Keep `name` = the skill's load name (the
# folder it is symlinked to under ~/.claude/skills/<name>/).
FRONTMATTER = """---
name: specivo
description: Use whenever the user mentions Specivo, asks to create/update/search issues, work with wiki pages, log time or AI usage, manage sprints, versions or recurring tasks, or interact with a Specivo project tracker in any way. Also trigger proactively when Specivo MCP tools (mcp__specivo__*) are available and the conversation involves project tracking, issue workflows, knowledge base search, or when finishing work that should be recorded against a ticket. Covers every Specivo interaction pattern so agents behave consistently across projects without re-learning conventions each session.
---
"""

GENERATED_NOTE = (
    "<!-- Specivo agent conventions. Auto-generated from shared/conventions.md — "
    "edit that file and run `python scripts/build.py`. -->\n"
)

# target path -> text builder(body)
TARGETS = {
    ROOT / "claude" / "SKILL.md": lambda body: FRONTMATTER + "\n" + body,
    ROOT / "cursor" / ".cursorrules": lambda body: GENERATED_NOTE + "\n" + body,
    ROOT / "codex" / "AGENTS.md": lambda body: GENERATED_NOTE + "\n" + body,
}


def main() -> int:
    check = "--check" in sys.argv[1:]
    body = BODY.read_text()
    stale = []
    for path, build in TARGETS.items():
        want = build(body)
        have = path.read_text() if path.exists() else None
        if have == want:
            continue
        rel = path.relative_to(ROOT)
        if check:
            stale.append(str(rel))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(want)
            print(f"wrote {rel}")
    if check and stale:
        print("stale (run scripts/build.py): " + ", ".join(stale), file=sys.stderr)
        return 1
    if check:
        print("all wrappers up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
