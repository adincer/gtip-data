"""Look up and search a built edition. Needs nothing outside the standard library."""

from __future__ import annotations

import csv
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .text import fold


@dataclass(frozen=True, slots=True)
class Entry:
    id: int
    code: str | None
    level: int | None
    depth: int
    parent_id: int | None
    parent_code: str | None
    declarable: bool
    unit: str | None
    description: str
    full_description: str
    decision: str

    @property
    def formatted(self) -> str:
        """The code as printed in the tariff, e.g. ``0101.21.00.00.00``."""
        return format_code(self.code or "")


def format_code(code: str) -> str:
    if len(code) == 4:
        return f"{code[:2]}.{code[2:]}"
    return ".".join([code[:4], *(code[i : i + 2] for i in range(4, len(code), 2))]).strip(".")


def _words(text: str) -> str:
    """Folded words, each with a space in front, so that `` word`` matches a word start."""
    return "".join(f" {word}" for word in re.findall(r"\w+", fold(text)))


def _data_folder() -> Path:
    packaged = Path(__file__).parent / "data"
    return packaged if packaged.is_dir() else Path(__file__).parents[2] / "data"


def editions() -> list[str]:
    return sorted(path.parent.name for path in _data_folder().glob("*/gtip.csv"))


def load(year: str | int | None = None) -> Tariff:
    """Load one edition, by default the newest."""
    available = editions()
    wanted = str(year) if year else available[-1]
    if wanted not in available:
        raise ValueError(f"no edition {wanted}; available: {', '.join(available)}")
    return Tariff.from_csv(_data_folder() / wanted / "gtip.csv", wanted)


class Tariff:
    def __init__(self, entries: list[Entry], edition: str = "") -> None:
        self.edition = edition
        self.entries = entries
        self._by_id = {e.id: e for e in entries}
        self._by_code = {e.code: e for e in entries if e.code}
        self._children: dict[int | None, list[Entry]] = {}
        for entry in entries:
            self._children.setdefault(entry.parent_id, []).append(entry)
        self._folded: list[tuple[str, str]] | None = None

    @classmethod
    def from_csv(cls, path: Path, edition: str = "") -> Tariff:
        def number(value: str) -> int | None:
            return int(value) if value else None

        with path.open(encoding="utf-8", newline="") as file:
            entries = [
                Entry(
                    id=int(row["id"]),
                    code=row["code"] or None,
                    level=number(row["level"]),
                    depth=int(row["depth"]),
                    parent_id=number(row["parent_id"]),
                    parent_code=row["parent_code"] or None,
                    declarable=row["declarable"] == "1",
                    unit=row["unit"] or None,
                    description=row["description"],
                    full_description=row["full_description"],
                    decision=row["decision"],
                )
                for row in csv.DictReader(file)
            ]
        return cls(entries, edition)

    def __iter__(self) -> Iterator[Entry]:
        return iter(self.entries)

    def __len__(self) -> int:
        return len(self.entries)

    def get(self, code: str) -> Entry | None:
        """Find a code written with or without dots.

        ``0101.21`` has no line of its own in the tariff, because it is only printed as
        ``0101.21.00.00.00``. Such a code finds the full code that pads it with zeros.
        """
        digits = re.sub(r"\D", "", code)
        if not digits:
            return None
        return self._by_code.get(digits) or self._by_code.get(digits.ljust(12, "0"))

    def startswith(self, prefix: str) -> list[Entry]:
        """Every full 12-digit code under a prefix."""
        digits = re.sub(r"\D", "", prefix)
        if not digits:
            return []
        return [e for e in self.entries if e.declarable and e.code.startswith(digits)]

    def children(self, entry: Entry) -> list[Entry]:
        return self._children.get(entry.id, [])

    def ancestors(self, entry: Entry) -> list[Entry]:
        """From the chapter down to the direct parent."""
        found = []
        while entry.parent_id is not None:
            entry = self._by_id[entry.parent_id]
            found.append(entry)
        return found[::-1]

    def search(self, query: str, limit: int | None = 20) -> list[Entry]:
        """Find 12-digit codes whose full description has a word starting with each query word.

        Case, accents and dotted or dotless i do not matter. Codes that match in their own text
        come before codes that match only through a heading above them.
        """
        words = re.findall(r"\w+", fold(query))
        if not words:
            return []
        if self._folded is None:
            self._folded = [
                (_words(e.description), _words(e.full_description)) for e in self.entries
            ]
        ranked = []
        for entry, (own, full) in zip(self.entries, self._folded, strict=True):
            if entry.declarable and all(f" {word}" in full for word in words):
                ranked.append((-sum(f" {word}" in own for word in words), entry.id, entry))
        ranked.sort(key=lambda item: item[:2])
        return [entry for *_, entry in ranked[:limit]]
