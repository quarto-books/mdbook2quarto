"""Parse mdBook `SUMMARY.md` into a structured chapter/section tree."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class SummaryItem:
    title: str
    path: str | None  # None for draft items `[Title]()`
    numbered: bool = True
    children: list[SummaryItem] = field(default_factory=list)


@dataclass
class SummaryPart:
    title: str | None  # None for default/preamble group before any `# Part`
    items: list[SummaryItem] = field(default_factory=list)


_PART_RE = re.compile(r"^#\s+(.+?)\s*$")
_LIST_ITEM_RE = re.compile(r"^([ \t]*)(?:[-*+]|\d+[.)])\s+\[([^\]]+)\]\(([^)]*)\)\s*$")
_PREFIX_LINK_RE = re.compile(r"^\[([^\]]+)\]\(([^)]*)\)\s*$")
_SEPARATOR_RE = re.compile(r"^-{3,}\s*$")


def parse_summary(summary_text: str) -> list[SummaryPart]:
    """Parse `SUMMARY.md` text into a list of `SummaryPart`s."""
    parts: list[SummaryPart] = []
    current_part = SummaryPart(title=None)
    stack: list[tuple[int, SummaryItem]] = []
    seen_numbered = False

    def ensure_current_part() -> None:
        if current_part not in parts:
            parts.append(current_part)

    for raw_line in summary_text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or _SEPARATOR_RE.match(stripped):
            continue

        part_match = _PART_RE.match(stripped)
        if part_match:
            title = part_match.group(1).strip()
            # Ignore top-level "# Summary" heading if it precedes everything
            if not parts and not current_part.items and title.lower() == "summary":
                continue
            current_part = SummaryPart(title=title)
            parts.append(current_part)
            stack.clear()
            continue

        list_match = _LIST_ITEM_RE.match(line)
        if list_match:
            indent = len(list_match.group(1).replace("\t", "    "))
            title = list_match.group(2).strip()
            href = list_match.group(3).strip() or None
            item = SummaryItem(title=title, path=href, numbered=True)
            seen_numbered = True
            ensure_current_part()

            while stack and stack[-1][0] >= indent:
                stack.pop()

            if stack:
                stack[-1][1].children.append(item)
            else:
                current_part.items.append(item)
            stack.append((indent, item))
            continue

        # Unnumbered prefix/suffix chapters: `[Title](path.md)` without list marker
        prefix_match = _PREFIX_LINK_RE.match(stripped)
        if prefix_match:
            title = prefix_match.group(1).strip()
            href = prefix_match.group(2).strip() or None
            item = SummaryItem(title=title, path=href, numbered=False)
            ensure_current_part()
            current_part.items.append(item)
            stack.clear()
            continue

    if not seen_numbered and parts:
        for p in parts:
            for it in p.items:
                it.numbered = False

    return [p for p in parts if p.items]


def load_summary(src_dir: Path) -> list[SummaryPart]:
    """Load and parse `SUMMARY.md` from `src_dir`."""
    summary_path = src_dir / "SUMMARY.md"
    if not summary_path.exists():
        raise FileNotFoundError(f"SUMMARY.md not found in {src_dir}")
    return parse_summary(summary_path.read_text(encoding="utf-8"))
