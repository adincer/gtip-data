"""Checks on the committed files, and on the source files if they have been downloaded."""

import csv
import json
import re
import sqlite3
from pathlib import Path

import pytest

from gtip_data import build, editions, load, source, updates
from gtip_data.cli import main
from gtip_data.parse import clean_code

ROOT = Path(__file__).parents[1]
SOURCES = build.read_sources(ROOT)
needs_source = pytest.mark.skipif(
    not all((ROOT / f".cache/{year}.zip").exists() for year in SOURCES),
    reason="run `gtip-data build` first",
)


@pytest.fixture(scope="module")
def tariff():
    return load("2026")


def test_every_source_has_data():
    assert editions() == sorted(SOURCES)


@pytest.mark.parametrize("year", sorted(SOURCES))
def test_files_agree(year):
    folder = ROOT / "data" / year
    data = json.loads((folder / "gtip.json").read_text(encoding="utf-8"))
    entries = load(year).entries
    assert data["metadata"] == json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
    assert data["metadata"]["line_count"] == len(entries) == len(data["lines"])
    for entry, row in zip(entries, data["lines"], strict=True):
        assert {name: getattr(entry, name) for name in build.COLUMNS} == row


def test_code_lookup(tariff):
    assert "Akıllı telefonlar" in tariff.get("8517.13").description
    assert tariff.get("0101.21") is tariff.get("0101.21.00.00.00") is not None
    assert tariff.get("9999") is None
    assert tariff.get("") is None
    assert tariff.get("0101.21").formatted == "0101.21.00.00.00"
    assert tariff.get("8517").formatted == "85.17"


def test_stale_second_sheets_are_not_read(tariff):
    # 84.69 (typewriters) left the tariff in 2017 but is still on a leftover sheet.
    assert tariff.get("84.69") is None


def test_july_2026_decision_is_applied(tariff):
    assert tariff.get("8517.62.00.90.11").description == "Akıllı saatler"
    assert tariff.get("8517.62.00.90.11").decision == "11507"
    assert tariff.get("8517.62.00.90.00") is None
    assert tariff.get("3917.32.00.20.00") is None
    assert tariff.get("3917.32.00.80.00").decision == "10781"


def test_search(tariff):
    codes = [e.code for e in tariff.search("KABLOSUZ kulaklik")]
    assert codes == ["851830009011"]
    watches = [e.code for e in tariff.search("akıllı saat")]
    assert watches == ["851713000011", "851762009011"]
    assert tariff.search("...") == []
    assert len(tariff.search("diğer", limit=5)) == 5


def test_command_line(capsys):
    assert main(["show", "9503.00.10.00.13"]) == 0
    assert "Skuterler" in capsys.readouterr().out
    assert main(["show", "1234"]) == 1
    assert main(["show", "0101", "--edition", "1999"]) == 2


def test_update_check_reads_the_listing():
    page = (
        '<a href="https://ticaret.gov.tr/data/x/2027 TGTC.zip">Excel</a>'
        '<a href="/data/x/2026%20TGTC.zip">Excel</a>'
        '<a href="/data/x/2020 TGTC CUMHURBAŞKANLIĞI.zip">Excel</a>'
    )
    new = updates.missing(page, ["2024", "2026"])
    assert new == {"2027": "https://ticaret.gov.tr/data/x/2027%20TGTC.zip"}
    with pytest.raises(RuntimeError):
        updates.missing("<html></html>", ["2026"])


@needs_source
@pytest.mark.parametrize("year", sorted(SOURCES))
def test_no_code_in_the_excel_files_is_lost(year):
    archive = ROOT / f".cache/{year}.zip"
    printed = {
        re.sub(r"\D", "", clean_code(row.code))
        for rows in source.read_chapters(archive).values()
        for row in rows
        if re.fullmatch(r"\s*\d{4}([. ]\d\d){4}\s*", row.code)
    }
    lines = build.build(SOURCES[year], archive, ROOT, amended=False)
    assert {line.code for line in lines if line.declarable} == printed
    assert len(printed) > 15_000


@needs_source
def test_sqlite(tmp_path):
    lines = build.build(SOURCES["2026"], ROOT / ".cache/2026.zip", ROOT)
    path = tmp_path / "gtip.sqlite"
    build.write_sqlite([build.as_row(ln) for ln in lines], {"edition": "2026"}, path)
    with sqlite3.connect(path) as db:
        found = db.execute(
            "SELECT code FROM search JOIN lines ON lines.id = search.rowid "
            "WHERE search MATCH 'kablosuz kulaklik*' AND declarable"
        ).fetchall()
    assert found == [("851830009011",)]


@needs_source
def test_committed_data_is_what_the_code_builds(tmp_path):
    rows = [build.as_row(ln) for ln in build.build(SOURCES["2026"], ROOT / ".cache/2026.zip", ROOT)]
    build.write_csv(rows, tmp_path / "gtip.csv")
    committed = (ROOT / "data/2026/gtip.csv").read_text(encoding="utf-8")
    assert (tmp_path / "gtip.csv").read_text(encoding="utf-8") == committed


def test_change_lists_match_the_data(tariff):
    with (ROOT / "data/2026/changes-within-year.csv").open(encoding="utf-8") as file:
        changes = list(csv.DictReader(file))
    for row in changes:
        assert (tariff.get(row["code"]) is None) == (row["change"] == "removed")
