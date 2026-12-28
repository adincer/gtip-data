"""Apply a later decision to the rows of the yearly tariff."""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

from .parse import CODE, DASHES, SourceRow, clean_code


class AmendmentError(ValueError):
    pass


def read(path: Path) -> list[tuple[str, str, list[SourceRow]]]:
    """Return ``(first code, last code, new rows)`` for every ``@replace`` block."""
    blocks: list[tuple[str, str, list[SourceRow]]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        cells = line.split("\t")
        if len(cells) != 3:
            raise AmendmentError(f"{path.name}:{number}: expected 3 columns, got {len(cells)}")
        if cells[0] == "@replace":
            first, _, last = cells[1].partition("..")
            blocks.append((first, last or first, []))
        elif not blocks:
            raise AmendmentError(f"{path.name}:{number}: row before the first @replace")
        else:
            blocks[-1][2].append(SourceRow(*cells, where=f"{path.name}:{number}"))
    return blocks


def _starts_line(row: SourceRow) -> bool:
    return bool(CODE.match(clean_code(row.code)) or DASHES.match(row.text)) or not (
        row.code.strip() or row.text.strip()
    )


def apply(chapters: dict[str, list[SourceRow]], path: Path, decision: str) -> None:
    """Edit ``chapters`` in place. Fails if a code to replace is missing."""
    for first, last, new in read(path):
        rows = chapters[re.sub(r"\D", "", first)[:2]]
        codes = [clean_code(row.code) for row in rows]
        try:
            start, end = codes.index(first), codes.index(last)
        except ValueError:
            raise AmendmentError(f"{path.name}: {first}..{last} is not in the tariff") from None
        if end < start:
            raise AmendmentError(f"{path.name}: {first}..{last} runs backwards")
        end += 1
        while end < len(rows) and not _starts_line(rows[end]):
            end += 1
        rows[start:end] = [replace(row, decision=decision) for row in new]
