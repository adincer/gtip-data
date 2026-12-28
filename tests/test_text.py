from collections import Counter

import pytest

from gtip_data.text import UnknownUnit, fold, join_lines, normalize_unit, repair


@pytest.mark.parametrize("word", ["IŞIK", "ışık", "Işık", "isik", "İŞİK"])
def test_fold_ignores_case_accents_and_dots(word):
    assert fold(word) == "isik"


def test_words_split_by_a_hyphen_are_joined():
    assert join_lines(["yakıt ele-", "  manları"], Counter()) == "yakıt elemanları"
    assert join_lines(["kau -", "çuk"], Counter()) == "kauçuk"


def test_hyphen_stays_when_the_tariff_uses_it_elsewhere():
    assert join_lines(["etilen-", "bütilen"], Counter({"etilen-butilen": 2})) == "etilen-bütilen"


def test_hyphen_before_a_name_or_number_stays():
    assert join_lines(["Atlantik ringası-", "Clupea"], Counter()) == "Atlantik ringası-Clupea"
    assert join_lines(["N,N-", "2-amin"], Counter()) == "N,N-2-amin"


def test_repair_only_touches_a_capital_i_inside_a_lower_case_word():
    assert repair("DiğerIeri; III. IŞIK (£ C10)") == "Diğerleri; III. IŞIK (≤ C10)"


@pytest.mark.parametrize(
    ("raw", "unit"),
    [("-", None), (" Baş", "baş"), ("m³ (1)", "m3"), ("1000 Ad.", "1000 adet"), ("Çift", "çift")],
)
def test_units(raw, unit):
    assert normalize_unit(raw) == unit


def test_unknown_unit_stops_the_build():
    with pytest.raises(UnknownUnit):
        normalize_unit("fıçı")
