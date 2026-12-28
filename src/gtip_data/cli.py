from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .tariff import Entry, Tariff, editions, load


def _show(tariff: Tariff, entry: Entry) -> None:
    for above in tariff.ancestors(entry):
        print(f"{above.formatted:<18}{'  ' * (above.depth + 1)}{above.description}")
    print(f"{entry.formatted:<18}{'  ' * (entry.depth + 1)}{entry.description}")
    if entry.declarable:
        print(f"\nunit: {entry.unit or 'none'}    decision: {entry.decision}")
    for child in tariff.children(entry):
        print(f"{child.formatted:<18}{'  ' * (child.depth + 1)}{child.description}")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gtip-data", description="Turkish customs tariff data")
    commands = parser.add_subparsers(dest="command", required=True)

    show = commands.add_parser("show", help="show a code, what is above it and what is below it")
    show.add_argument("code")
    find = commands.add_parser("search", help="search the Turkish descriptions")
    find.add_argument("words", nargs="+")
    find.add_argument("--limit", type=int, default=20)
    for command in (show, find):
        command.add_argument("--edition", help=f"one of {', '.join(editions())}")

    make = commands.add_parser("build", help="rebuild data/ from the official files")
    make.add_argument("editions", nargs="*")
    make.add_argument("--root", type=Path, default=Path("."), help="repository folder")
    commands.add_parser(
        "check-updates", help="exit with 10 if the Ministry lists a newer tariff"
    ).add_argument("--root", type=Path, default=Path("."), help="repository folder")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    if args.command in {"show", "search"}:
        try:
            tariff = load(args.edition)
        except ValueError as error:
            print(error, file=sys.stderr)
            return 2
        if args.command == "show":
            entry = tariff.get(args.code)
            if entry is None:
                print(f"{args.code} is not in the {tariff.edition} tariff", file=sys.stderr)
                return 1
            _show(tariff, entry)
            return 0
        found = tariff.search(" ".join(args.words), args.limit)
        for entry in found:
            print(f"{entry.formatted}  {entry.full_description}")
        return 0 if found else 1

    from . import build, updates

    if args.command == "build":
        summary = build.write_all(args.root, args.root / ".cache", args.editions or None)
        for year, info in summary.items():
            print(f"{year}: {info['line_count']} lines, {info['declarable_count']} full codes")
        return 0

    new = updates.missing(updates.fetch(), list(build.read_sources(args.root)))
    for year, url in new.items():
        print(f"{year}: {url}")
    return 10 if new else 0
