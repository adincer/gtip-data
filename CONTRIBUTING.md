# Contributing

Reports of a wrong code, unit or description are welcome. Please include the code and a link to the
Official Gazette page that shows the right one.

## Set up

```sh
pip install -e '.[build]' pytest ruff
gtip-data build
pytest
ruff check . && ruff format --check .
```

Without the downloaded files in `.cache/`, the tests that compare against the source are skipped.

## Add a yearly edition

1. Add an `[editions.YEAR]` entry to `sources.toml`: decision, Official Gazette issue, download
   address and `sha256sum` of the file. Set `compare_with` to the previous edition.
2. Run `gtip-data build YEAR`. If the build stops, look at the row it names. New spellings of a unit
   go into `_UNITS` in `text.py`.
3. Add the new CSV to `force-include` in `pyproject.toml`, set the version, and update both READMEs.
4. Read through `changes-since-….csv` before you commit.

## Add a decision made during the year

1. Create `amendments/YEAR-DECISION.tsv`. The existing file explains the format.
2. Add an `[[editions.YEAR.amendments]]` entry to `sources.toml`, in order of date.
3. Run the build and check `changes-within-year.csv` against the decision, code by code.

## Release

Set `version` in `pyproject.toml` to the date the data is valid from, then push a tag such as
`v2026.7.11`, or publish a release with that tag on GitHub. The release workflow rebuilds the data, checks that it matches the committed files, and
attaches the SQLite files.
