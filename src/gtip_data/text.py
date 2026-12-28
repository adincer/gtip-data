"""Text helpers: Turkish-aware folding, line joining and unit names."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter

_TURKISH = str.maketrans({"ı": "i", "İ": "i", "I": "i"})


def fold(text: str) -> str:
    """Lower-case ``text`` and drop accents so that ``IŞIK``, ``ışık`` and ``isik`` match."""
    decomposed = unicodedata.normalize("NFKD", text.translate(_TURKISH).lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def repair(text: str) -> str:
    """Undo two typing slips of the source: ``DiğerIeri`` (capital I for l) and ``£`` for ``≤``."""
    text = re.sub(r"(?<=[a-zçğıöşü])I(?=[a-zçğıöşü])", "l", text)
    return text.replace("£", "≤")


_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*")
_BROKEN = re.compile(r"([^\W\d_]+)\s?-$")
_NEXT_WORD = re.compile(r"^([^\W\d_]+)")


def vocabulary(lines: list[str]) -> Counter[str]:
    """Count the words that appear away from a line break."""
    words: Counter[str] = Counter()
    for line in lines:
        found = [m.group(0) for m in _WORD.finditer(line)]
        # The first and last word of a line may be half of a broken word.
        for word in found[1:-1]:
            words[fold(word)] += 1
    return words


# Real hyphens at a line break that no other line of the tariff confirms.
_KEEP_HYPHEN = {
    "butadien-stiren",
    "chloroethyl-aminler",
    "nikel-cinko",
    "phoshono-thioates",
    "phosphonyl-difluorides",
    "turev-turevleri",
}


def join_lines(lines: list[str], words: Counter[str]) -> str:
    """Join the printed lines of one description, repairing words split by a hyphen.

    The source wraps long descriptions by hand, so ``ele-`` / ``manları`` has to become
    ``elemanları`` while the hyphen in ``etilen-`` / ``bütilen`` has to stay. Other text in the
    tariff decides; if it is silent, the word is joined.
    """
    out = squash(lines[0]) if lines else ""
    for line in lines[1:]:
        line = squash(line)
        if not line:
            continue
        broken, following = _BROKEN.search(out), _NEXT_WORD.match(line)
        if broken and following and following.group(1)[0].islower():
            left, right = broken.group(1), following.group(1)
            joined, hyphenated = words[fold(left + right)], words[fold(f"{left}-{right}")]
            keep = hyphenated > joined or fold(f"{left}-{right}") in _KEEP_HYPHEN
            out = out[: broken.end(1)] + ("-" if keep else "") + line
        elif out.endswith("-") and re.search(r"\w-$", out):
            out += line
        else:
            out = f"{out} {line}"
    return out


# Spellings found in the source, mapped to one name each.
_UNITS = {
    "adet": "adet",
    "100 adet": "100 adet",
    "1000 ad.": "1000 adet",
    "1000 ad": "1000 adet",
    "1000 adet": "1000 adet",
    "baş": "baş",
    "çift": "çift",
    "gr": "g",
    "gram": "g",
    "gi f/s": "g F/S",
    "gif/s": "g F/S",
    "karat": "karat",
    "ct/i": "ct/l",
    "ct/l": "ct/l",
    "hücre adet": "hücre adedi",
    "kg": "kg",
    "kg %90 sdt": "kg %90 sdt",
    "kg h2o2": "kg H2O2",
    "kgh2o2": "kg H2O2",
    "kg k2o": "kg K2O",
    "kgk2o": "kg K2O",
    "kgkoh": "kg KOH",
    "kgnaoh": "kg NaOH",
    "kg n": "kg N",
    "kg p2o5": "kg P2O5",
    "kgp2o5": "kg P2O5",
    "kg u": "kg U",
    "kg met.am": "kg met.am.",
    "kg met.am.": "kg met.am.",
    "kg-net eda": "kg net eda",
    "kg/net eda": "kg net eda",
    "litre": "l",
    "lt alk.%100": "l alk. %100",
    "lt alk. % 100": "l alk. %100",
    "m": "m",
    "metre": "m",
    "m2": "m2",
    "m3": "m3",
    "1 000 m3": "1000 m3",
    "1000 m3": "1000 m3",
    "1000 kwh": "1000 kWh",
    "1000 kws": "1000 kWh",  # misprint in the source; the unit list only knows kWh
    "tj": "TJ",
}


class UnknownUnit(ValueError):
    pass


def normalize_unit(raw: str) -> str | None:
    """Return the canonical unit, or ``None`` where the tariff prints ``-`` (no extra unit)."""
    text = re.sub(r"\s*\(\d\)\s*$", "", squash(raw)).replace("²", "2").replace("³", "3")
    if text in {"", "-"}:
        return None
    key = text.replace("İ", "i").lower()
    if key not in _UNITS:
        raise UnknownUnit(raw)
    return _UNITS[key]
