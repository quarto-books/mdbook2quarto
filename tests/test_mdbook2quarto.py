"""Unit tests for mdbook2quarto."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))

from mdbook2quarto.converter import convert_mdbook
from mdbook2quarto.lexer import transform_markdown
from mdbook2quarto.summary import parse_summary


class TestMdBook2Quarto(unittest.TestCase):
    def test_parse_summary_parts_and_nesting(self) -> None:
        summary = """
# Summary

[Introduction](intro.md)

# Basics

- [Getting Started](ch1.md)
  - [Installation](ch1/install.md)
  - [Draft Section]()
- [Next](ch2.md)
"""
        parts = parse_summary(summary)
        self.assertEqual(len(parts), 2)
        self.assertIsNone(parts[0].title)
        self.assertFalse(parts[0].items[0].numbered)
        self.assertEqual(parts[1].title, "Basics")
        self.assertEqual(len(parts[1].items), 2)
        self.assertEqual(parts[1].items[0].children[0].path, "ch1/install.md")

    def test_fence_aware_lexer_preserves_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            inc = tmp_path / "sample.lean"
            inc.write_text("-- ANCHOR: demo\ndef x := 1\n-- ANCHOR_END: demo\n", encoding="utf-8")
            md_file = tmp_path / "ch.md"

            src = (
                "See [other](other.md#sec) and inline `other.md` and `{{#include missing.lean}}`.\n\n"
                "Inline math \\(a + b\\) and display:\n\n"
                "\\[x^2\\]\n\n"
                "```lean\n"
                "-- literal other.md and \\(x\\) inside code fence\n"
                "{{#include sample.lean}}\n"
                "```\n\n"
                "```lean\n"
                "{{#include sample.lean:demo}}\n"
                "```\n\n"
                "```admonish warning \"Watch out\"\n"
                "Check [other](other.md).\n"
                "```\n"
            )
            # Test external include outside fence
            src_with_outside_inc = src + "\n{{#include sample.lean:demo}}\n"
            out = transform_markdown(src_with_outside_inc, md_file, lambda h: h.replace(".md", ".qmd"))

            self.assertIn("[other](other.qmd#sec)", out)
            self.assertIn("`other.md`", out)
            self.assertIn("`{{#include missing.lean}}`", out)
            self.assertIn("$a + b$", out)
            self.assertIn("$$x^2$$", out)
            self.assertIn("-- literal other.md and \\(x\\) inside code fence", out)
            self.assertIn("{{#include sample.lean}}", out)  # untouched inside fence!
            self.assertIn('::: {.callout-warning title="Watch out"}\nCheck [other](other.qmd).\n:::', out)
            self.assertTrue(out.rstrip().endswith("def x := 1"))

    def test_end_to_end_convert_and_quarto_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            book = root / "book"
            src = book / "src"
            (src / "ch1").mkdir(parents=True)
            (book / "book.toml").write_text(
                '[book]\ntitle = "Sample Book"\nauthors = ["Alice"]\n',
                encoding="utf-8",
            )
            (src / "SUMMARY.md").write_text(
                "[Introduction](intro.md)\n\n- [Chapter One](ch1.md)\n  - [Sub](ch1/sub.md)\n",
                encoding="utf-8",
            )
            (src / "intro.md").write_text("# Introduction\n\nGo to [Sub](ch1/sub.md#sub).\n", encoding="utf-8")
            (src / "ch1.md").write_text("# Chapter One\n\nIntro.\n", encoding="utf-8")
            (src / "ch1" / "sub.md").write_text("# Sub {#sub}\n\nHello.\n", encoding="utf-8")

            out_dir = root / "out"
            convert_mdbook(book, out_dir)

            self.assertTrue((out_dir / "_quarto.yml").exists())
            self.assertTrue((out_dir / "index.qmd").exists())
            self.assertTrue((out_dir / "ch1" / "_sub.qmd").exists())
            self.assertIn("{{< include ch1/_sub.qmd >}}", (out_dir / "ch1.qmd").read_text(encoding="utf-8"))
            self.assertIn("[Sub](ch1.qmd#sub)", (out_dir / "index.qmd").read_text(encoding="utf-8"))

            quarto_bin = shutil.which("quarto") or str(Path.home() / ".local" / "bin" / "quarto")
            if Path(quarto_bin).exists():
                subprocess.run([quarto_bin, "render"], cwd=out_dir, check=True)
                self.assertTrue((out_dir / "_book" / "index.html").exists())


if __name__ == "__main__":
    unittest.main()
