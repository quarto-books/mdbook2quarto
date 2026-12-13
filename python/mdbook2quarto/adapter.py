"""Pluggable adapter interface for book-specific mdBook -> Quarto transformations."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Protocol

from mdbook2quarto.config import BookConfig
from mdbook2quarto.summary import SummaryItem, SummaryPart

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class MdBookAdapter(Protocol):
    name: str

    def matches(self, config: BookConfig, book_dir: Path) -> bool:
        """Return True if this adapter should be automatically selected for `book_dir`."""
        ...

    def transform_chapter(self, md: str, item: SummaryItem, part: SummaryPart) -> str:
        """Post-process a converted top-level chapter Markdown string."""
        ...


def has_h1_heading(md: str) -> bool:
    """Return True if `md` contains a level-1 heading outside fenced code blocks."""
    in_fence = False
    for line in md.splitlines():
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = _HEADING_RE.match(line)
        if m and len(m.group(1)) == 1:
            return True
    return False


def ensure_yaml_title_if_no_h1(md: str, title: str, numbered: bool) -> str:
    """
    Non-invasive fallback for chapters without an H1 heading:
    injects YAML frontmatter `title:` (and `{.unnumbered}` if needed) without altering body headings.
    """
    if has_h1_heading(md):
        if not numbered:
            lines = md.splitlines()
            in_fence = False
            for idx, line in enumerate(lines):
                s = line.lstrip()
                if s.startswith("```") or s.startswith("~~~"):
                    in_fence = not in_fence
                    continue
                if not in_fence:
                    m = _HEADING_RE.match(line)
                    if m and len(m.group(1)) == 1:
                        if ".unnumbered" not in line:
                            lines[idx] = (
                                line.rstrip()[:-1] + " .unnumbered}"
                                if line.rstrip().endswith("}")
                                else line + " {.unnumbered}"
                            )
                        return "\n".join(lines) + ("\n" if md.endswith("\n") else "")
        return md

    escaped = title.replace("\\", "\\\\").replace('"', '\\"')
    if md.startswith("---\n"):
        return md
    header = f'---\ntitle: "{escaped}"\n---\n\n'
    return header + md


class DefaultAdapter:
    """Generic adapter for standard mdBook projects."""

    name = "default"

    def matches(self, config: BookConfig, book_dir: Path) -> bool:
        return True

    def transform_chapter(self, md: str, item: SummaryItem, part: SummaryPart) -> str:
        return ensure_yaml_title_if_no_h1(md, item.title, item.numbered)
