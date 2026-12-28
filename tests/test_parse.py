import pytest

from gtip_data import amend
from gtip_data.parse import ParseError, SourceRow, check, finish, parse_chapter


def rows(*cells):
    return [SourceRow(*cell, where=f"row {i}") for i, cell in enumerate(cells)]


def tree(chapter, *cells):
    lines, notes = parse_chapter(chapter, rows(*cells))
    return finish({chapter: ("Fasıl", lines)}), notes


HORSES = (
    ("01.01", " Canlı atlar, eşek-", ""),
    ("", "ler ve katırlar:", ""),
    ("", " - Atlar:", ""),
    ("0101.21.00.00.00", " - - Damızlıklar", "Baş"),
    ("0101.29", " - - Diğerleri :", ""),
    ("0101.29.10.00.00", " - - - Kesimlik", " Baş"),
    ("0101.29.90.00.00", " - - - Diğerleri", " Baş"),
)


def test_hierarchy_runs_through_lines_without_a_code():
    lines, notes = tree("01", *HORSES)
    assert notes == []
    assert check(lines) == []
    last = lines[-1]
    assert last.parent_code == "010129"
    assert (
        last.full_description == "Canlı atlar, eşekler ve katırlar > Atlar > Diğerleri > Diğerleri"
    )
    stud = next(ln for ln in lines if ln.code == "010121000000")
    assert stud.parent_code == "0101"
    assert lines[stud.parent_id - 1].code is None


def test_dashes_inside_an_unfinished_full_code_are_text():
    lines, _ = tree(
        "39",
        ("39.01", "Etilen", ""),
        ("3901.20.10.00.00", " - Polietilen;", ""),
        ("", "   - 50 mgr. aluminyum,", ""),
        ("", "   içeren", "-"),
    )
    assert len(lines) == 3
    assert lines[-1].description == "Polietilen; - 50 mgr. aluminyum, içeren"


def test_text_after_the_unit_or_a_blank_row_still_belongs_to_the_line():
    lines, notes = tree(
        "72",
        ("72.08", "Yassı", ""),
        ("7208.90.20.00.00", " - Kesilmiş", "-"),
        ("", "   başka şekillerde", ""),
        ("", "", ""),
        ("", "(1) Dipnot", ""),
        ("", "olarak kabul edilir", ""),
    )
    assert lines[-1].description == "Kesilmiş başka şekillerde"
    assert len(notes) == 2


def test_heading_printed_with_two_extra_zeros():
    lines, _ = tree(
        "02",
        ("0209.00", "Yağlar", ""),
        ("0209.10.00.00.00", " - Domuz", "-"),
        ("0209.90.00.00.00", " - Diğerleri", "-"),
    )
    assert lines[1].code == "0209"
    assert check(lines) == []


def test_heading_that_really_is_undivided_keeps_its_zeros():
    lines, _ = tree("48", ("4801.00", "Gazete", ""), ("4801.00.00.10.00", " - Rulo", "-"))
    assert lines[1].code == "480100"


def test_reserved_headings_are_skipped():
    lines, notes = tree("65", ("[65.03]", "", ""), *[("65.04", "Şapkalar", "")])
    assert [ln.code for ln in lines] == ["65", "6504"]
    assert notes == []


def test_code_in_the_wrong_chapter_is_refused():
    with pytest.raises(ParseError):
        parse_chapter("01", rows(("02.01", "Et", "")))


def test_check_reports_problems():
    lines, _ = tree(
        "01",
        ("01.01", "Atlar", ""),
        ("0101.30.00.00.00", " - Eşekler", "Baş"),
        ("0101.21.00.00.00", " - Damızlıklar", ""),
        ("0101.21.00.00.00", " - Tekrar", "Baş"),
    )
    report = "\n".join(check(lines))
    for problem in ("duplicate code", "no unit", "out of order"):
        assert problem in report


def test_amendment_replaces_a_range(tmp_path):
    path = tmp_path / "a.tsv"
    path.write_text(
        "# note\n@replace\t0101.29.10.00.00..0101.29.90.00.00\t\n"
        "\t- - - Yeni\t\n0101.29.10.00.11\t- - - - Bir\tBaş\n",
        encoding="utf-8",
    )
    chapters = {"01": rows(*HORSES)}
    amend.apply(chapters, path, "99")
    lines, _ = parse_chapter("01", chapters["01"])
    assert [(ln.code, ln.decision) for ln in lines[-2:]] == [(None, "99"), ("010129100011", "99")]
    assert not any(ln.code == "010129900000" for ln in lines)


def test_amendment_for_a_missing_code_is_refused(tmp_path):
    path = tmp_path / "a.tsv"
    path.write_text("@replace\t0101.99.00.00.00\t\n", encoding="utf-8")
    with pytest.raises(amend.AmendmentError):
        amend.apply({"01": rows(*HORSES)}, path, "99")
