"""Fence-aware and inline-code-aware Markdown lexer/rewriter for mdBook -> Quarto."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from mdbook2quarto.includes import resolve_include

_FENCE_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})(.*)$")
_INCLUDE_DIRECTIVE_RE = re.compile(r"^\{\{#(?:rustdoc_)?include\s+([^}]+)\}\}\s*$")
_INLINE_INCLUDE_RE = re.compile(r"\{\{#(?:rustdoc_)?include\s+([^}]+)\}\}")
_TITLE_DIRECTIVE_RE = re.compile(r"^\{\{#title\s+([^}]+)\}\}\s*$")
_ADMONISH_INFO_RE = re.compile(r"^admonish\s+([A-Za-z0-9_-]+)(?:\s+(.*))?$")
_MD_LINK_RE = re.compile(r"(!?\[[^\]]*\])\(([^)\s]+)(\s+\"[^\"]*\")?\)")

_ADMONISH_MAP = {
    "note": "callout-note",
    "info": "callout-note",
    "tip": "callout-tip",
    "hint": "callout-tip",
    "warning": "callout-warning",
    "caution": "callout-caution",
    "danger": "callout-caution",
    "important": "callout-important",
    "example": "callout-note",
}


def _rewrite_prose_segment(
    segment: str,
    current_file: Path,
    link_mapper: Callable[[str], str],
) -> str:
    """Rewrite inline includes, links, and MathJax delimiters in a non-code prose segment."""
    out = _INLINE_INCLUDE_RE.sub(
        lambda m: resolve_include(m.group(1), current_file),
        segment,
    )
    # MathJax inline/display delimiters -> Pandoc/Quarto `$...$` / `$$...$$`
    out = out.replace(r"\(", "$").replace(r"\)", "$")
    out = out.replace(r"\[", "$$").replace(r"\]", "$$")

    def _replace_link(m: re.Match[str]) -> str:
        prefix = m.group(1)
        href = m.group(2)
        title_part = m.group(3) or ""
        if prefix.startswith("!"):
            return m.group(0)
        new_href = link_mapper(href)
        return f"{prefix}({new_href}{title_part})"

    return _MD_LINK_RE.sub(_replace_link, out)


def rewrite_inline_preserving_code(
    line: str,
    current_file: Path,
    link_mapper: Callable[[str], str],
) -> str:
    """Scan a line, preserving `` `...` `` code spans verbatim while rewriting prose."""
    n = len(line)
    i = 0
    out: list[str] = []
    prose_start = 0

    while i < n:
        if line[i] == "`":
            # Count opening backticks
            j = i
            while j < n and line[j] == "`":
                j += 1
            tick_len = j - i
            # Find matching closing backticks of exact length
            close_idx = -1
            k = j
            while k < n:
                if line[k] == "`":
                    m = k
                    while m < n and line[m] == "`":
                        m += 1
                    if m - k == tick_len:
                        close_idx = m
                        break
                    k = m
                else:
                    k += 1

            if close_idx != -1:
                if i > prose_start:
                    out.append(_rewrite_prose_segment(line[prose_start:i], current_file, link_mapper))
                out.append(line[i:close_idx])
                i = close_idx
                prose_start = i
                continue
            i = j
        else:
            i += 1

    if prose_start < n:
        out.append(_rewrite_prose_segment(line[prose_start:], current_file, link_mapper))

    return "".join(out)


def transform_markdown(
    text: str,
    current_file: Path,
    link_mapper: Callable[[str], str],
) -> str:
    """
    Transform mdBook Markdown into Quarto Markdown using a fence-aware lexer:
    - Preserves fenced code blocks and inline code spans verbatim
    - Converts `admonish` fences into Quarto callouts
    - Resolves `{{#include ...}}` outside code blocks
    - Rewrites internal `.md` links and MathJax delimiters in prose
    """
    lines = text.splitlines()
    out_lines: list[str] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    admonish_kind: str | None = None
    admonish_title: str | None = None
    admonish_buf: list[str] = []

    for line in lines:
        if not in_fence:
            m_fence = _FENCE_RE.match(line)
            if m_fence:
                indent, fence, info = m_fence.group(1), m_fence.group(2), m_fence.group(3).strip()
                in_fence = True
                fence_char = fence[0]
                fence_len = len(fence)

                m_adm = _ADMONISH_INFO_RE.match(info)
                if m_adm:
                    kind_key = m_adm.group(1).lower()
                    admonish_kind = _ADMONISH_MAP.get(kind_key, "callout-note")
                    raw_title = (m_adm.group(2) or "").strip()
                    if raw_title.startswith('"') and raw_title.endswith('"') and len(raw_title) >= 2:
                        raw_title = raw_title[1:-1]
                    admonish_title = raw_title or None
                    admonish_buf = []
                else:
                    admonish_kind = None
                    out_lines.append(line)
                continue

            # Outside code fences: check directives
            m_title = _TITLE_DIRECTIVE_RE.match(line.strip())
            if m_title:
                out_lines.append(f"# {m_title.group(1).strip()}")
                continue

            m_inc = _INCLUDE_DIRECTIVE_RE.match(line.strip())
            if m_inc:
                included = resolve_include(m_inc.group(1), current_file)
                out_lines.extend(included.splitlines())
                continue

            out_lines.append(rewrite_inline_preserving_code(line, current_file, link_mapper))
        else:
            # Inside fenced block: check for matching closing fence
            stripped = line.lstrip()
            is_close = (
                len(stripped) >= fence_len
                and stripped[0] == fence_char
                and all(c == fence_char for c in stripped.rstrip())
                and len(stripped.rstrip()) >= fence_len
            )
            if is_close:
                in_fence = False
                if admonish_kind is not None:
                    title_attr = f' title="{admonish_title}"' if admonish_title else ""
                    out_lines.append(f"::: {{.{admonish_kind}{title_attr}}}")
                    out_lines.extend(
                        rewrite_inline_preserving_code(l, current_file, link_mapper) for l in admonish_buf
                    )
                    out_lines.append(":::")
                    admonish_kind = None
                    admonish_title = None
                    admonish_buf = []
                else:
                    out_lines.append(line)
            else:
                if admonish_kind is not None:
                    admonish_buf.append(line)
                else:
                    out_lines.append(line)

    return "\n".join(out_lines) + ("\n" if text.endswith("\n") else "")
