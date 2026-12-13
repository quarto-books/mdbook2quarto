# mdbook2quarto

Convert **mdBook** (`book.toml` + `SUMMARY.md` + `src/*.md`) projects into standard **Quarto Book** (`_quarto.yml` + `.qmd` chapters with `{{< include >}}` sections).

## Features

- **Strict Config & TOC Parsing**: Parses `book.toml` with Python's `tomllib` and `SUMMARY.md` with an indentation-aware list/part parser.
- **Fence-Aware Markdown Lexer**: Distinguishes fenced code blocks, inline code spans, and prose so `{{#include}}` directives, internal `.md` links, and MathJax delimiters (`\(...\)`, `\[...\]`) are never corrupted inside literal code examples.
- **Chapter + Per-Section `{{< include >}}` Granularity**: Preserves clean `1..N` chapter numbering in `_quarto.yml` while storing subsections in `_<section>.qmd` files.
- **Zero External Dependencies**: Pure Python 3.11+ standard library.

## Usage

```bash
PYTHONPATH=mdbook2quarto/python python3 -m mdbook2quarto.cli convert <mdbook-dir> -o <output-dir>
```

## License

This project is licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See [LICENSE](LICENSE) for the full license text.
