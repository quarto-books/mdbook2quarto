"""CLI for mdbook2quarto."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from mdbook2quarto.converter import convert_mdbook


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mdbook2quarto",
        description="Convert mdBook projects to Quarto Book format.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_convert = sub.add_parser("convert", help="Convert an mdBook directory to a Quarto Book.")
    p_convert.add_argument("book_dir", type=Path, help="Path to the mdBook directory (containing book.toml)")
    p_convert.add_argument("-o", "--output", type=Path, required=True, help="Output directory for the Quarto Book")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "convert":
            convert_mdbook(args.book_dir, args.output)
            print(f"[mdbook2quarto] Exported Quarto book to {args.output.resolve()}")
        return 0
    except Exception as exc:
        print(f"[mdbook2quarto] Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
