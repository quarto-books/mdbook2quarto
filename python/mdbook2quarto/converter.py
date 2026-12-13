"""Convert an mdBook project into a Quarto Book directory."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

from mdbook2quarto.adapters import resolve_adapter
from mdbook2quarto.config import BookConfig, load_book_config
from mdbook2quarto.lexer import transform_markdown
from mdbook2quarto.summary import SummaryItem, SummaryPart, load_summary

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def _clean_slug(name: str) -> str:
    stem = Path(name).stem
    s = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-").lower()
    return s or "section"


def _yaml_quote(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def _adjust_heading_levels(md: str, min_level: int) -> str:
    """Shift headings inside an included section so its top heading starts at `min_level`."""
    lines = md.splitlines()
    first_level: int | None = None
    in_fence = False
    for line in lines:
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                first_level = len(m.group(1))
                break
    if first_level is None or first_level >= min_level:
        return md

    delta = min_level - first_level
    out: list[str] = []
    in_fence = False
    for line in lines:
        s = line.lstrip()
        if s.startswith("```") or s.startswith("~~~"):
            in_fence = not in_fence
            out.append(line)
            continue
        if not in_fence:
            m = _HEADING_RE.match(line)
            if m:
                new_lvl = min(6, len(m.group(1)) + delta)
                out.append(f"{'#' * new_lvl} {m.group(2)}")
                continue
        out.append(line)
    return "\n".join(out) + ("\n" if md.endswith("\n") else "")


def _build_link_map(parts: list[SummaryPart]) -> dict[str, str]:
    """
    Map every source `.md` path (normalized POSIX relative to `src_dir`)
    to its target `.qmd` path (relative to output book root).
    """
    mapping: dict[str, str] = {}

    def register_children(children: list[SummaryItem], parent_qmd: str) -> None:
        for child in children:
            if child.path:
                norm = Path(child.path).as_posix()
                mapping[norm] = parent_qmd
            register_children(child.children, parent_qmd)

    first_chapter = True
    for part in parts:
        for item in part.items:
            if not item.path:
                continue
            norm = Path(item.path).as_posix()
            if first_chapter and not item.numbered and Path(norm).name.lower() in {"readme.md", "intro.md", "introduction.md", "index.md"}:
                target_qmd = "index.qmd"
            else:
                target_qmd = Path(norm).with_suffix(".qmd").as_posix()
            first_chapter = False
            mapping[norm] = target_qmd
            register_children(item.children, target_qmd)

    return mapping


def _make_link_mapper(
    src_file: Path,
    src_dir: Path,
    current_qmd: str,
    link_map: dict[str, str],
) -> callable:
    current_dir = Path(current_qmd).parent

    def _map(href: str) -> str:
        parsed = urlparse(href)
        if parsed.scheme or parsed.netloc or not parsed.path:
            return href
        if not parsed.path.endswith(".md"):
            return href
        resolved = (src_file.parent / parsed.path).resolve()
        try:
            rel_src = resolved.relative_to(src_dir.resolve()).as_posix()
        except ValueError:
            return href
        target_qmd = link_map.get(rel_src)
        if not target_qmd:
            return href
        rel_target = Path(os.path.relpath(target_qmd, start=current_dir)).as_posix()
        return f"{rel_target}#{parsed.fragment}" if parsed.fragment else rel_target

    return _map


def _render_quarto_yml(config: BookConfig, chapter_entries: list[str | tuple[str, list[str]]]) -> str:
    lines = [
        "project:",
        "  type: book",
        "",
        "book:",
        f"  title: {_yaml_quote(config.title)}",
    ]
    if len(config.authors) == 1:
        lines.append(f"  author: {_yaml_quote(config.authors[0])}")
    elif len(config.authors) > 1:
        lines.append("  author:")
        for a in config.authors:
            lines.append(f"    - {_yaml_quote(a)}")
    if config.description:
        lines.append(f"  description: {_yaml_quote(config.description)}")
    lines.append("  chapters:")

    for entry in chapter_entries:
        if isinstance(entry, str):
            lines.append(f"    - {entry}")
        else:
            part_title, sub_files = entry
            lines.append(f"    - part: {_yaml_quote(part_title)}")
            lines.append("      chapters:")
            for sf in sub_files:
                lines.append(f"        - {sf}")

    lines.extend([
        "",
        "format:",
        "  html:",
        "    theme: cosmo",
        "    toc: true",
    ])
    return "\n".join(lines) + "\n"


def _copy_non_markdown_assets(src_dir: Path, output_dir: Path) -> None:
    for item in src_dir.rglob("*"):
        if item.is_file() and item.suffix.lower() != ".md":
            rel = item.relative_to(src_dir)
            dest = output_dir / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, dest)


def convert_mdbook(book_dir: Path, output_dir: Path) -> None:
    """Convert an mdBook directory at `book_dir` into a Quarto Book at `output_dir`."""
    book_dir = book_dir.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    config = load_book_config(book_dir)
    adapter = resolve_adapter(config, book_dir)
    src_dir = (book_dir / config.src_dir).resolve()
    parts = load_summary(src_dir)
    link_map = _build_link_map(parts)

    chapter_entries: list[str | tuple[str, list[str]]] = []
    has_index = "index.qmd" in link_map.values()

    if not has_index:
        index_content = f"# {config.title} {{.unnumbered}}\n"
        if config.description:
            index_content += f"\n{config.description}\n"
        (output_dir / "index.qmd").write_text(index_content, encoding="utf-8")
        chapter_entries.append("index.qmd")

    def render_section_tree(
        item: SummaryItem,
        parent_qmd: str,
        section_dir: Path,
        heading_level: int,
        used_names: set[str],
    ) -> list[str]:
        includes: list[str] = []
        if item.path:
            src_file = (src_dir / item.path).resolve()
            if src_file.is_file():
                raw = src_file.read_text(encoding="utf-8")
                mapper = _make_link_mapper(src_file, src_dir, parent_qmd, link_map)
                transformed = transform_markdown(raw, src_file, mapper)
                transformed = _adjust_heading_levels(transformed, heading_level)

                base = _clean_slug(item.path)
                slug = base
                idx = 2
                while slug in used_names:
                    slug = f"{base}-{idx}"
                    idx += 1
                used_names.add(slug)

                inc_rel = (section_dir / f"_{slug}.qmd").as_posix()
                inc_full = output_dir / inc_rel
                inc_full.parent.mkdir(parents=True, exist_ok=True)
                inc_full.write_text(transformed.rstrip() + "\n", encoding="utf-8")
                includes.append(f"{{{{< include {inc_rel} >}}}}")

        for child in item.children:
            includes.extend(
                render_section_tree(child, parent_qmd, section_dir, min(6, heading_level + 1), used_names)
            )
        return includes

    for part in parts:
        part_files: list[str] = []
        for item in part.items:
            if not item.path:
                continue
            norm = Path(item.path).as_posix()
            target_qmd = link_map[norm]
            src_file = (src_dir / norm).resolve()
            if not src_file.is_file():
                continue

            raw = src_file.read_text(encoding="utf-8")
            mapper = _make_link_mapper(src_file, src_dir, target_qmd, link_map)
            transformed = transform_markdown(raw, src_file, mapper)
            transformed = adapter.transform_chapter(transformed, item, part)

            chunks = [transformed.rstrip()]
            if item.children:
                sec_dir = Path(target_qmd).with_suffix("")
                used_names: set[str] = set()
                for child in item.children:
                    chunks.extend(render_section_tree(child, target_qmd, sec_dir, 2, used_names))

            out_file = output_dir / target_qmd
            out_file.parent.mkdir(parents=True, exist_ok=True)
            out_file.write_text("\n\n".join(c for c in chunks if c) + "\n", encoding="utf-8")
            part_files.append(target_qmd)

        if part_files:
            if part.title:
                chapter_entries.append((part.title, part_files))
            else:
                chapter_entries.extend(part_files)

    quarto_yml = _render_quarto_yml(config, chapter_entries)
    (output_dir / "_quarto.yml").write_text(quarto_yml, encoding="utf-8")
    _copy_non_markdown_assets(src_dir, output_dir)
