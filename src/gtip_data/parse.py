"""Turn the rows of the official tariff sheets into a tree of tariff lines."""

from __future__ import annotations

import itertools
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from .text import join_lines, normalize_unit, repair, squash, vocabulary

CODE = re.compile(r"^\d\d\.\d\d$|^\d{4}\.\d\d(?:\.\d\d){0,3}$")
RESERVED = re.compile(r"^[\[(']+\s*\d\d\.\d\d\s*[\])']+$")
DASHES = re.compile(r"^\s*((?:[-–]\s*)+)(?=\D|\d)(.*)$", re.S)
FULL_CODE = 12


class ParseError(ValueError):
    pass


@dataclass
class SourceRow:
    """One spreadsheet row, reduced to the three columns the tariff says apply in practice."""

    code: str
    text: str
    unit: str
    where: str = ""
    decision: str = ""


@dataclass
class Line:
    """One entry of the tariff. ``code`` is ``None`` for printed sub-headings without a code."""

    chapter: str
    code: str | None
    depth: int
    description: str = ""
    unit: str | None = None
    unit_raw: str | None = None
    source: str = ""
    decision: str = ""
    id: int = 0
    parent_id: int | None = None
    parent_code: str | None = None
    full_description: str = ""
    declarable: bool = False
    _lines: list[str] = field(default_factory=list, repr=False)
    _closed: bool = field(default=False, repr=False)

    @property
    def level(self) -> int | None:
        return len(self.code) if self.code else None


def clean_code(raw: str) -> str:
    """Normalise a printed position number, e.g. ``' 8462.29 00 00 00'`` to ``8462.29.00.00.00``."""
    return re.sub(r"[.\s]+", ".", raw.strip()).strip(".")


def split_dashes(text: str) -> tuple[int, str]:
    match = DASHES.match(text)
    if not match:
        return 0, squash(text)
    return len(re.findall(r"[-–]", match.group(1))), squash(match.group(2))


def _new_line(chapter: str, code: str | None, depth: int, body: str, row: SourceRow) -> Line:
    return Line(chapter, code, depth, source=row.where, decision=row.decision, _lines=[body])


def parse_chapter(chapter: str, rows: Iterable[SourceRow]) -> tuple[list[Line], list[str]]:
    """Group rows into lines. Returns the lines and any rows that belong to no line (notes)."""
    lines: list[Line] = []
    leftovers: list[str] = []
    current: Line | None = None
    previous: Line | None = None  # last line, unless a note came after it

    for row in rows:
        raw_code, text = row.code.strip(), row.text
        if RESERVED.match(raw_code) or (not raw_code and not text.strip()):
            # A blank row ends a line, unless it is a full code still waiting for its unit.
            if current and (current._closed or len(current.code or "") < FULL_CODE):
                current = None
            continue
        code = clean_code(raw_code)
        if CODE.match(code):
            digits = code.replace(".", "")
            if not digits.startswith(chapter):
                raise ParseError(f"{row.where}: {code} is outside chapter {chapter}")
            depth, body = split_dashes(text)
            current = _new_line(chapter, digits, depth, body, row)
            lines.append(current)
        elif raw_code:
            leftovers.append(f"{row.where}: {squash(raw_code + ' ' + text)}")
            current = previous = None
            continue
        else:
            depth, body = split_dashes(text)
            # A full code stays open until its unit is printed, so dashes inside its text
            # (a list of limits, a chemical name) do not start a new line.
            is_open = bool(
                current and current.code and len(current.code) == FULL_CODE and not current._closed
            )
            if depth and not is_open:
                current = _new_line(chapter, None, depth, body, row)
                lines.append(current)
            elif current is None or current._closed:
                # Some texts run on past a blank row or past the row that carries the unit.
                if previous is None or not text.strip()[0].islower():
                    leftovers.append(f"{row.where}: {squash(text)}")
                    current = previous = None
                    continue
                current = previous
                current._lines.append(text.strip())
            else:
                current._lines.append(text.strip())
        previous = current
        if row.unit.strip():
            current.unit_raw = squash(row.unit)
            current.unit = normalize_unit(row.unit)
            current._closed = True
    _fix_split_headings(lines)
    return lines, leftovers


def _fix_split_headings(lines: list[Line]) -> None:
    """Print ``0209.00`` as heading ``02.09`` when the heading also holds ``0209.10``."""
    for i, line in enumerate(lines):
        if line.depth == 0 and line.level == 6 and line.code.endswith("00"):
            for below in lines[i + 1 :]:
                if below.depth == 0:
                    break
                if below.code and not below.code.startswith(line.code):
                    line.code = line.code[:4]
                    break


def finish(chapters: dict[str, tuple[str, list[Line]]]) -> list[Line]:
    """Join descriptions, number the lines and link every line to its parent."""
    words = vocabulary([t for _, lines in chapters.values() for ln in lines for t in ln._lines])
    out: list[Line] = []
    for chapter, (title, lines) in sorted(chapters.items()):
        root = Line(chapter, chapter, -1, title, source="içindekiler.xls", full_description=title)
        root.id = len(out) + 1
        out.append(root)
        stack = [root]
        for line in lines:
            if line._lines:
                line.description = join_lines(line._lines, words)
                line.description = repair(re.sub(r"\s*:$", "", line.description))
            while stack[-1].depth >= line.depth:
                stack.pop()
            parent = stack[-1]
            line.id = len(out) + 1
            line.parent_id = parent.id
            line.parent_code = next(ln.code for ln in reversed(stack) if ln.code)
            line.declarable = line.level == FULL_CODE
            above = [ln.description for ln in stack[1:]]
            line.full_description = " > ".join([*above, line.description])
            stack.append(line)
            out.append(line)
    return out


def check(lines: list[Line]) -> list[str]:
    """Return structural problems; an empty list means the tree is sound."""
    problems = []
    seen: dict[str, Line] = {}
    parents = {ln.parent_id for ln in lines}
    for line in lines:
        label = f"{line.source} {line.code or ''} {line.description[:50]!r}"
        if not line.description:
            problems.append(f"no description: {label}")
        if line.code:
            if line.code in seen:
                problems.append(f"duplicate code: {label}")
            seen[line.code] = line
            if line.parent_code and not line.code.startswith(line.parent_code):
                problems.append(f"parent {line.parent_code} is not a prefix: {label}")
        if line.declarable and line.id in parents:
            problems.append(f"full code has children: {label}")
        if line.declarable and line.unit_raw is None and line.chapter != "99":
            problems.append(f"no unit: {label}")
        if not line.declarable and line.id not in parents:
            problems.append(f"nothing below: {label}")
        if not line.declarable and line.unit_raw is not None:
            problems.append(f"unit on a group: {label}")
    codes = [ln.code for ln in lines if ln.declarable]
    for before, after in itertools.pairwise(codes):
        if before >= after:
            problems.append(f"out of order: {before} then {after}")
    return problems
