"""Book-specific adapter for `leanprover-community/lean4-metaprogramming-book`."""

from __future__ import annotations

import re
from pathlib import Path

from mdbook2quarto.adapter import ensure_yaml_title_if_no_h1, has_h1_heading
from mdbook2quarto.config import BookConfig
from mdbook2quarto.summary import SummaryItem, SummaryPart

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


class Lean4MetaprogrammingAdapter:
    """Normalizes `Solutions` chapters so exercises are H2 (`##`) under an H1 chapter title."""

    name = "lean4-metaprogramming-book"

    def matches(self, config: BookConfig, book_dir: Path) -> bool:
        return config.title.strip() == "Metaprogramming in Lean 4" or book_dir.name == "lean4-metaprogramming-book"

    def transform_chapter(self, md: str, item: SummaryItem, part: SummaryPart) -> str:
        is_solutions = (part.title or "").strip().lower() == "solutions" or (
            item.path is not None and "solutions/" in Path(item.path).as_posix()
        )
        if not is_solutions:
            return ensure_yaml_title_if_no_h1(md, item.title, item.numbered)

        lines = md.splitlines()
        out: list[str] = []
        in_fence = False
        dropped_redundant_solutions_h1 = False

        for line in lines:
            s = line.lstrip()
            if s.startswith("```") or s.startswith("~~~"):
                in_fence = not in_fence
                out.append(line)
                continue
            if in_fence:
                out.append(line)
                continue

            m = _HEADING_RE.match(line)
            if m:
                level = len(m.group(1))
                text = m.group(2).strip()
                # `03_expressions.md` starts with `# Solutions` followed by `## Expressions: Solutions`
                if level == 1 and text.lower() == "solutions" and not dropped_redundant_solutions_h1:
                    dropped_redundant_solutions_h1 = True
                    continue
                # Promote H2 (`## Expressions: Solutions`) -> H1 (`# ...`) and H3 (`### 1.`) -> H2 (`## 1.`)
                if level >= 2:
                    new_level = level - 1
                    out.append(f"{'#' * new_level} {text}")
                    continue
            out.append(line)

        result = "\n".join(out).lstrip("\n") + ("\n" if md.endswith("\n") else "")
        if not has_h1_heading(result):
            title = item.title if "solution" in item.title.lower() else f"{item.title}: Solutions"
            result = f"# {title}\n\n{result}"
        return result
