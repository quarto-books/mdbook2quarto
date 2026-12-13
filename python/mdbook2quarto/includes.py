"""Resolve mdBook `{{#include ...}}` and `{{#rustdoc_include ...}}` directives."""

from __future__ import annotations

import re
from pathlib import Path

_ANCHOR_START_RE = re.compile(r"ANCHOR:\s*([A-Za-z0-9_-]+)")
_ANCHOR_END_RE = re.compile(r"ANCHOR_END:\s*([A-Za-z0-9_-]+)")


def _extract_anchor(lines: list[str], anchor: str) -> str:
    capturing = False
    collected: list[str] = []
    for line in lines:
        m_end = _ANCHOR_END_RE.search(line)
        if m_end and m_end.group(1) == anchor:
            capturing = False
            continue
        m_start = _ANCHOR_START_RE.search(line)
        if m_start and m_start.group(1) == anchor:
            capturing = True
            continue
        if capturing:
            if _ANCHOR_START_RE.search(line) or _ANCHOR_END_RE.search(line):
                continue
            collected.append(line)
    return "\n".join(collected)


def resolve_include(spec: str, current_file: Path) -> str:
    """Resolve an mdBook include spec (`path`, `path:start:end`, or `path:anchor`)."""
    parts = spec.strip().split(":")
    rel_path = parts[0]
    target = (current_file.parent / rel_path).resolve()
    if not target.is_file():
        return f"<!-- missing include: {spec} -->"

    text = target.read_text(encoding="utf-8")
    lines = text.splitlines()

    if len(parts) == 1:
        return text

    if len(parts) == 2:
        sel = parts[1].strip()
        if sel.isdigit():
            idx = max(1, int(sel)) - 1
            return lines[idx] if idx < len(lines) else ""
        return _extract_anchor(lines, sel)

    # `path:start:end` (1-based inclusive, empty start or end allowed)
    start_str, end_str = parts[1].strip(), parts[2].strip()
    start_idx = max(1, int(start_str)) - 1 if start_str.isdigit() else 0
    end_idx = int(end_str) if end_str.isdigit() else len(lines)
    return "\n".join(lines[start_idx:end_idx])
