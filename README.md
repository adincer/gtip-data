# gtip-data

The Turkish customs tariff as data you can load: every 12-digit GTİP code with its Turkish
description, its unit and its place in the hierarchy. [Türkçe](README.tr.md)

The Ministry of Trade publishes the tariff as a zip of about 100 old Excel sheets made for printing.
Descriptions run over several rows, words are split with hyphens, sub-headings have no code, and
some files still carry a sheet from an older tariff. This project turns that into clean tables.

| Edition | Full codes | State |
| --- | --- | --- |
| [`data/2026`](data/2026) | 15,763 | Decision 10781, with decision 11507 of 11 July 2026 applied |
| [`data/2024`](data/2024) | 15,716 | Decision 8040, as published on 30 December 2023 |

> This is not an official source and not legal advice. Check the
> [Official Gazette](https://www.resmigazete.gov.tr) before you file a declaration.

## Get the data

Each edition has the same lines in each format:

- `gtip.csv`: UTF-8, one row per line of the tariff
- `gtip.json`: the same rows, plus the source, checksum and decisions
- `gtip.sqlite`: with a full-text index. It is attached to each release, and `gtip-data build`
  makes it too.

`data/2026` also lists what changed: `changes-since-2024.csv`, and `changes-within-year.csv` for the
July 2026 decision.

| Column | Meaning |
| --- | --- |
| `id` | Position in the tariff. Only valid within one edition |
| `code` | Digits only. Empty for a printed sub-heading that has no code |
| `level` | Number of digits: 2, 4, 6, 8 or 12 |
| `depth` | Number of dashes printed before the text. Headings are 0, chapters are -1 |
| `parent_id` | The line above in the hierarchy, with or without a code |
| `parent_code` | The nearest line above that has a code |
| `declarable` | 1 for a full 12-digit code |
| `unit` | Supplementary unit such as `adet` or `m2`. Empty if the tariff prints `-` |
| `description` | The text of this line alone, often just "Diğerleri" (other) |
| `full_description` | The text from the heading down, joined with ` > ` |
| `decision` | The decision this line comes from |

Two things to know:

- **Read codes as text.** Chapters 01 to 09 start with a zero, which Excel drops if it reads the
  column as a number.
- **Not every 4 or 6-digit code has a line.** If a subheading is not divided further, the tariff
  prints only the full code: `0101.21` appears as `010121000000`. `Tariff.get("0101.21")` handles
  this.

## Use it from Python or the command line

```sh
pip install git+https://github.com/adincer/gtip-data
gtip-data show 8517.13
gtip-data search akilli saat
```

```python
from gtip_data import load

tariff = load()  # the newest edition
phone = tariff.get("8517.13")
phone.full_description
tariff.children(phone)
tariff.search("KABLOSUZ kulaklik")  # case, accents and ı/i do not matter
tariff.startswith("9503")  # all full codes under a heading
```

There are no dependencies. Search matches word beginnings, not meaning.

## Search with SQLite

The index holds lower-case text without accents, with `ı` written as `i`, so fold your search words
the same way:

```sql
SELECT code, full_description
FROM search JOIN lines ON lines.id = search.rowid
WHERE search MATCH 'kablosuz kulaklik*' AND declarable;
```

## What is left out

- **Duty rates.** The Excel files have a rate column from Law 474, but the tariff's own explanatory
  notes say only the code, description and unit columns apply in practice. The rates you pay come
  from the import regime decisions, which change more often.
- **Section and chapter notes**, which matter for classification.
- **Footnotes** on units, for example "measured at 15 °C".

## How it is checked

The build stops if a code appears twice, a code is out of order, a code is not under its own prefix,
a line has no text, a 12-digit code has no unit (chapter 99 has none), or a unit is unknown. Tests
also compare every code in the Excel files with the output.

Decision 11507 exists only as a scan, so [its table](amendments/2026-11507.tsv) was typed by hand.
All the codes it adds were then compared with a separate OCR reading of the scan.

Known changes to the source text: split words are joined, `DiğerIeri` with a capital I becomes
`Diğerleri`, `£ C10` becomes `≤ C10` (a font error), and units get one spelling each. Other spelling
mistakes are kept.

## Rebuild and update

```sh
git clone https://github.com/adincer/gtip-data && cd gtip-data
pip install -e '.[build]'
gtip-data build          # downloads the official files and checks their checksums
gtip-data check-updates  # is there a newer yearly file?
```

A scheduled workflow runs the update check and opens an issue when a new yearly file appears.
Decisions during the year are not on the Ministry's list, so someone has to notice them. If you see
one, please open an issue. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to add either.

## Licence

The code is under the [MIT licence](LICENSE). The tariff text is official legislation. We understand
Article 31 of Turkish Law 5846 to allow its free reuse, and we claim no rights over it. See
[DATA_LICENSE.md](DATA_LICENSE.md).
