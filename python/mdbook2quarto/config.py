"""Parse mdBook `book.toml` configuration using `tomllib`."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class BookConfig:
    title: str
    authors: list[str] = field(default_factory=list)
    description: str | None = None
    language: str = "en"
    src_dir: Path = Path("src")
    additional_css: list[str] = field(default_factory=list)


def load_book_config(book_dir: Path) -> BookConfig:
    """Load and validate `book.toml` from `book_dir`."""
    toml_path = book_dir / "book.toml"
    if not toml_path.exists():
        raise FileNotFoundError(f"book.toml not found in {book_dir}")

    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    book = data.get("book", {})
    output_html = data.get("output", {}).get("html", {})

    title = str(book.get("title") or book_dir.name)
    raw_authors = book.get("authors") or []
    authors = [str(a) for a in raw_authors] if isinstance(raw_authors, list) else [str(raw_authors)]
    description = book.get("description")
    language = str(book.get("language") or "en")
    src_dir = Path(str(book.get("src") or "src"))
    additional_css = [str(c) for c in output_html.get("additional-css", [])]

    return BookConfig(
        title=title,
        authors=authors,
        description=str(description) if description is not None else None,
        language=language,
        src_dir=src_dir,
        additional_css=additional_css,
    )
