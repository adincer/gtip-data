"""Read the Ministry's zip file of Excel sheets."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path

from .parse import SourceRow
from .text import squash

SHEET = re.compile(r"(?:^|/)(\d\d) fas.{1,3}l \d{4}\.xls$")


def _names(archive: zipfile.ZipFile) -> dict[str, str]:
    """Chapter number to member name. Skips the folder of chapter notes."""
    found: dict[str, str] = {}
    for name in archive.namelist():
        match = SHEET.search(name)
        if match:
            if match.group(1) in found:
                raise ValueError(f"two sheets for chapter {match.group(1)}")
            found[match.group(1)] = name
    return found


def _text(value: object) -> str:
    return value if isinstance(value, str) else ("" if value is None else f"{value:g}")


def read_chapters(path: Path) -> dict[str, list[SourceRow]]:
    import xlrd

    chapters: dict[str, list[SourceRow]] = {}
    with zipfile.ZipFile(path) as archive:
        for chapter, name in sorted(_names(archive).items()):
            book = xlrd.open_workbook(file_contents=archive.read(name), logfile=io.StringIO())
            # Several workbooks carry a second sheet left over from an older tariff.
            # Only the first sheet is current.
            sheet = book.sheet_by_index(0)
            rows = []
            started = False
            for i in range(sheet.nrows):
                cells = [_text(v) for v in sheet.row_values(i)[:3]] + [""] * 3
                if cells[0].strip() == "POZİSYON NO":
                    started = True
                    continue
                if not started or [c.strip() for c in cells[:2]] == ["1", "2"]:
                    continue
                rows.append(SourceRow(cells[0], cells[1], cells[2], f"{chapter}:{i + 1}"))
            chapters[chapter] = rows
    return chapters


def read_titles(path: Path) -> dict[str, str]:
    """Chapter titles from the table of contents."""
    import xlrd

    with zipfile.ZipFile(path) as archive:
        name = next(n for n in archive.namelist() if n.lower().endswith("indekiler.xls"))
        book = xlrd.open_workbook(file_contents=archive.read(name), logfile=io.StringIO())
    titles: dict[str, list[str]] = {}
    current: list[str] | None = None
    sheet = book.sheet_by_index(0)
    for i in range(sheet.nrows):
        cells = [squash(_text(v)) for v in sheet.row_values(i)[:2]]
        cells += [""] * (2 - len(cells))
        if re.fullmatch(r"\d{1,2}", cells[0]) and cells[1]:
            current = titles.setdefault(cells[0].zfill(2), [])
            current.append(cells[1])
        elif current is not None and not cells[0] and cells[1]:
            if not re.search(r"[.…]{3,}$", current[-1]):
                current.append(cells[1])
        else:
            current = None
    return {k: squash(re.sub(r"[.…\s]+$", "", " ".join(v))) for k, v in titles.items()}
