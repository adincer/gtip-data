"""Download the official files, build the dataset and write it in each format."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
import tomllib
import urllib.request
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from . import amend, parse, source
from .parse import Line
from .text import fold

USER_AGENT = "gtip-data"
COLUMNS = [
    "id",
    "code",
    "level",
    "depth",
    "parent_id",
    "parent_code",
    "declarable",
    "unit",
    "description",
    "full_description",
    "decision",
]
SCHEMA = """
CREATE TABLE lines (
    id INTEGER PRIMARY KEY,
    code TEXT UNIQUE,
    level INTEGER,
    depth INTEGER NOT NULL,
    parent_id INTEGER REFERENCES lines (id),
    parent_code TEXT,
    declarable INTEGER NOT NULL,
    unit TEXT,
    description TEXT NOT NULL,
    full_description TEXT NOT NULL,
    decision TEXT NOT NULL
);
CREATE INDEX lines_parent ON lines (parent_id);
CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- "text" holds the folded description: lower case, no accents, dotless i written as i.
CREATE VIRTUAL TABLE search USING fts5 (text, content='');
"""


class BuildError(RuntimeError):
    pass


def read_sources(root: Path) -> dict[str, dict]:
    return tomllib.loads((root / "sources.toml").read_text(encoding="utf-8"))["editions"]


def download(edition: dict, target: Path, timeout: float = 90) -> Path:
    """Fetch the yearly zip once and refuse it if the checksum is not the recorded one."""
    if not target.exists():
        errors = []
        for url in edition["urls"]:
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    body = response.read()
                break
            except OSError as error:
                errors.append(f"{url}: {error}")
        else:
            raise BuildError("could not download the tariff:\n" + "\n".join(errors))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != edition["sha256"]:
        raise BuildError(f"{target} has checksum {digest}, expected {edition['sha256']}")
    return target


def build(edition: dict, archive: Path, root: Path, amended: bool = True) -> list[Line]:
    """Parse one edition. ``amended=False`` leaves out the mid-year decisions."""
    chapters = source.read_chapters(archive)
    for rows in chapters.values():
        for row in rows:
            row.decision = edition["decision"]
    if amended:
        for item in edition.get("amendments", []):
            amend.apply(chapters, root / item["file"], item["decision"])
    titles = source.read_titles(archive)
    parsed = {c: (titles[c], parse.parse_chapter(c, rows)[0]) for c, rows in chapters.items()}
    lines = parse.finish(parsed)
    for line in lines:
        line.decision = line.decision or edition["decision"]
    problems = [p for p in parse.check(lines) if not p.startswith("nothing below: içindekiler")]
    if problems:
        raise BuildError("the parsed tariff is not sound:\n" + "\n".join(problems[:50]))
    return lines


def as_row(line: Line) -> dict:
    return {name: getattr(line, name) for name in COLUMNS}


def write_csv(rows: Iterable[dict], path: Path, columns: list[str] = COLUMNS) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, columns, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            out = {k: int(v) if isinstance(v, bool) else v for k, v in row.items()}
            writer.writerow(out)


def write_json(rows: list[dict], metadata: dict, path: Path) -> None:
    """One line of JSON per tariff line, so that git diffs stay readable."""
    body = ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    head = json.dumps(metadata, ensure_ascii=False)
    path.write_text(f'{{"metadata": {head},\n"lines": [\n{body}\n]}}\n', encoding="utf-8")


def write_sqlite(rows: Iterable[dict], metadata: dict, path: Path) -> None:
    path.unlink(missing_ok=True)
    connection = sqlite3.connect(path)
    with connection:
        connection.executescript(SCHEMA)
        marks = ", ".join(f":{name}" for name in COLUMNS)
        rows = list(rows)
        connection.executemany(f"INSERT INTO lines ({', '.join(COLUMNS)}) VALUES ({marks})", rows)
        connection.executemany(
            "INSERT INTO search (rowid, text) VALUES (?, ?)",
            [(row["id"], fold(row["full_description"])) for row in rows],
        )
        connection.executemany(
            "INSERT INTO metadata VALUES (?, ?)",
            [
                (k, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False))
                for k, v in metadata.items()
            ],
        )
    connection.close()


def compare(old: list[dict], new: list[dict]) -> list[dict]:
    """List 12-digit codes that were added, removed, or changed in text or unit."""
    before = {r["code"]: r for r in old if r["declarable"]}
    after = {r["code"]: r for r in new if r["declarable"]}
    changes = []
    for code in sorted(before.keys() | after.keys()):
        a, b = before.get(code), after.get(code)
        if a and b:
            # Compare folded text without spaces or punctuation: retyping is not a change.
            same_text = _letters(a["full_description"]) == _letters(b["full_description"])
            if same_text and a["unit"] == b["unit"]:
                continue
        changes.append(
            {
                "code": code,
                "change": "changed" if a and b else "added" if b else "removed",
                "old_unit": a and a["unit"],
                "new_unit": b and b["unit"],
                "old_description": a and a["full_description"],
                "new_description": b and b["full_description"],
            }
        )
    return changes


CHANGE_COLUMNS = ["code", "change", "old_unit", "new_unit", "old_description", "new_description"]


def _letters(text: str) -> str:
    return "".join(ch for ch in fold(text) if ch.isalnum() or ch in "%<>≤≥")


def describe(year: str, edition: dict, lines: list[Line]) -> dict:
    def plain(value: object) -> object:
        return value.isoformat() if isinstance(value, date) else value

    keys = ["title", "decision", "gazette", "gazette_date", "valid_from", "gazette_url", "note"]
    amendments = [
        {k: plain(v) for k, v in item.items() if k != "file"}
        for item in edition.get("amendments", [])
    ]
    return {
        "edition": year,
        **{k: plain(edition[k]) for k in keys},
        "source_url": edition["urls"][0],
        "source_sha256": edition["sha256"],
        "amendments": amendments,
        "line_count": len(lines),
        "declarable_count": sum(line.declarable for line in lines),
    }


def write_all(root: Path, cache: Path, years: list[str] | None = None) -> dict[str, dict]:
    editions = read_sources(root)
    built: dict[str, list[dict]] = {}
    summary = {}

    def rows_for(year: str) -> list[dict]:
        if year not in built:
            archive = download(editions[year], cache / f"{year}.zip")
            built[year] = [as_row(line) for line in build(editions[year], archive, root)]
        return built[year]

    for year in years or list(editions):
        edition = editions[year]
        archive = download(edition, cache / f"{year}.zip")
        lines = build(edition, archive, root)
        built[year] = rows = [as_row(line) for line in lines]
        folder = root / "data" / year
        folder.mkdir(parents=True, exist_ok=True)
        metadata = describe(year, edition, lines)
        write_csv(rows, folder / "gtip.csv")
        write_json(rows, metadata, folder / "gtip.json")
        write_sqlite(rows, metadata, folder / "gtip.sqlite")
        (folder / "metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if edition.get("amendments"):
            published = [as_row(ln) for ln in build(edition, archive, root, amended=False)]
            changes = compare(published, rows)
            write_csv(changes, folder / "changes-within-year.csv", CHANGE_COLUMNS)
        if other := edition.get("compare_with"):
            changes = compare(rows_for(other), rows)
            write_csv(changes, folder / f"changes-since-{other}.csv", CHANGE_COLUMNS)
        summary[year] = metadata
    return summary
