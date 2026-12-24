# Contributing

## Set up

You need Python 3.10 or later.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[dev]'
```

## Check your change

```sh
ruff check . && ruff format --check . && mypy
pytest
```

The full test suite takes two to seven minutes, depending on the Python version, and longer on a busy
machine.

## Adding a rule

A new rule is the most useful contribution. It needs:

1. **A source that you opened yourself**: documentation, source code or an official text, with a link.
   Record in `SOURCES` what it says and also what it leaves open.
2. The calculation in `src/whichround/rules.py`.
3. The same calculation written separately in `tests/oracle.py`. Write it from the description, not from
   the code.
4. A worked example from the source in `tests/test_rules.py`, if the source has one.
5. A new `docs/rules.md`: `whichround --rules > docs/rules.md`.

The test for pairs then shows whether an invoice exists that separates the rule from every other one.

## Ground rules

- No binary floats in `src/`.
- When several rules fit, the report shows all of them. It never picks a favourite.
- Invented invoices only, in issues, tests and examples. Never a real customer's.
- No tax or legal advice in the output or the documents.

[docs/ENGINEERING_JOURNAL.md](docs/ENGINEERING_JOURNAL.md) records what was tried and rejected.
