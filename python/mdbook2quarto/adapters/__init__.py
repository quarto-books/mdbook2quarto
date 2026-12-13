"""Registry of mdBook adapters."""

from __future__ import annotations

from pathlib import Path

from mdbook2quarto.adapter import DefaultAdapter, MdBookAdapter
from mdbook2quarto.adapters.lean4_metaprogramming import Lean4MetaprogrammingAdapter
from mdbook2quarto.config import BookConfig

_BOOK_ADAPTERS: list[MdBookAdapter] = [
    Lean4MetaprogrammingAdapter(),
]
_DEFAULT_ADAPTER = DefaultAdapter()


def resolve_adapter(config: BookConfig, book_dir: Path) -> MdBookAdapter:
    for adapter in _BOOK_ADAPTERS:
        if adapter.matches(config, book_dir):
            return adapter
    return _DEFAULT_ADAPTER
