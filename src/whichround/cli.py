"""Command line: reads invoices, prints what was found, sets the exit code."""

from __future__ import annotations

import argparse
import errno
import json
import os
import sys
import traceback
from collections import defaultdict
from collections.abc import Iterable, Sequence
from fractions import Fraction
from pathlib import Path
from textwrap import wrap
from typing import Any

from whichround import __version__
from whichround.infer import Search, Suggestion, consistent_sources, misfits, suggest
from whichround.invoice import InputError, Invoice, Observation, parse
from whichround.rules import AMOUNT_MODES, AMOUNT_STEPS, CATALOGUE, MODES, SOURCES, TAX_STEPS, Rule

EXIT_CODES = {"one": 0, "none": 1, "several": 3}
ONE_RULE_NOTE = (
    "Other rules, outside this list, can give the same totals.",
    "Check it on more invoices.",
)
EXIT_HELP = """exit codes:
  0  exactly one of the listed rules fits; rules outside the list can fit too
  1  no known rule fits
  2  the input or the call is wrong
  3  several rules fit and cannot be told apart

This is not tax or legal advice."""


def _money(minor: int, decimals: int) -> str:
    sign = "-" if minor < 0 else ""
    digits = str(abs(minor)).rjust(decimals + 1, "0")
    return f"{sign}{digits[:-decimals]}.{digits[-decimals:]}" if decimals else sign + digits


def _plain(value: Fraction, decimals: int = 0) -> str:
    """The exact decimal. Input numbers and grid numbers always have one with at most 8 places."""
    places = next(p for p in range(decimals, 9) if (value * 10**p).denominator == 1)
    return _money(int(value * 10**places), places)


def _by_mode(pairs: Iterable[tuple[str, str]], steps: dict[str, str]) -> list[str]:
    """Turns (step, mode) pairs into phrases without losing one."""
    modes: defaultdict[str, list[str]] = defaultdict(list)
    for step, mode in pairs:
        modes[step].append(MODES[mode])
    same: defaultdict[tuple[str, ...], list[str]] = defaultdict(list)
    for step, names in modes.items():
        same[tuple(names)].append(steps[step])
    return [f"{' or '.join(names)}: {', '.join(mode)}" for mode, names in same.items()]


def _describe(rules: Sequence[Rule]) -> list[str]:
    amounts: defaultdict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for rule in rules:
        amounts[rule.tax_step, rule.tax_mode].append((rule.amount_step, rule.amount_mode))
    taxes: defaultdict[tuple[tuple[str, str], ...], list[tuple[str, str]]] = defaultdict(list)
    for tax, ways in amounts.items():
        taxes[tuple(ways)].append(tax)
    lines = []
    for amount_rules, tax_rules in taxes.items():
        lines += [f"  Tax rounded {phrase}" for phrase in _by_mode(tax_rules, TAX_STEPS)]
        if len(amount_rules) == len(AMOUNT_STEPS) * len(AMOUNT_MODES):
            lines.append(f"    Line amounts: any of the {len(amount_rules)} known ways")
        else:
            lines += [f"    Line amounts: {phrase}" for phrase in _by_mode(amount_rules, AMOUNT_STEPS)]
    return [part for line in lines for part in wrap(line, 78, subsequent_indent=" " * 6)]


def _names(ids: Sequence[str]) -> str:
    rest = f" and {len(ids) - 10} more" if len(ids) > 10 else ""
    return ", ".join(ids[:10]) + rest


def _wrong_sums(observations: Sequence[Observation]) -> list[Observation]:
    return [
        o
        for o in observations
        if o.printed.net is not None
        and o.printed.tax is not None
        and o.printed.total is not None
        and o.printed.net + o.printed.tax != o.printed.total
    ]


def _and(names: Sequence[str]) -> str:
    return ", ".join([*names[:-2], " and ".join(names[-2:])])


def _suggestion_text(suggestion: Suggestion, search: Search) -> list[str]:
    invoice = suggestion.invoice
    kind = "with" if invoice.prices_include_tax else "without"
    lines = ["", f"To narrow it down, make this invoice in the same system (prices {kind} tax):"]
    for line in invoice.lines:
        discount = f", {_plain(line.discount_percent)}% discount" if line.discount_percent else ""
        price = _plain(line.unit_price, invoice.decimals)
        lines.append(f"  {_plain(line.quantity)} x {price}{discount}, tax {_plain(line.tax_rate)}%")
    adds = " and ".join(_adds(suggestion))
    if adds:
        lines.append(
            f"It uses {adds} that your invoices do not have. The remaining rules agreed on the "
            f"{_and(suggestion.figures)} of all {search.tried_similar} invoices tried without that."
        )
    lines.append(f"Then add the {_and(suggestion.figures)} it prints to your file. The rules left would be:")
    rows = [
        [*(_money(value, invoice.decimals) for value in totals), str(len(rules))]
        for totals, rules in suggestion.outcomes
    ]
    table = [[*suggestion.figures, "rules left"], *rows]
    widths = [max(map(len, column)) for column in zip(*table, strict=True)]
    lines += [
        "  " + "  ".join(cell.rjust(width) for cell, width in zip(row, widths, strict=True)) for row in table
    ]
    return lines


def _adds(suggestion: Suggestion) -> list[str]:
    names = []
    if suggestion.adds_discount:
        names.append("a discount")
    if suggestion.adds_rate:
        names.append("a tax rate")
    return names


def _invoice_json(invoice: Invoice) -> dict[str, Any]:
    lines = []
    for line in invoice.lines:
        item = {"quantity": _plain(line.quantity), "unit_price": _plain(line.unit_price, invoice.decimals)}
        if line.discount_percent:
            item["discount_percent"] = _plain(line.discount_percent)
        lines.append({**item, "tax_rate": _plain(line.tax_rate)})
    return {"prices_include_tax": invoice.prices_include_tax, "lines": lines}


def report(observations: Sequence[Observation]) -> tuple[dict[str, Any], list[str]]:
    """The same answer twice: as data for --json and as lines of text."""
    missed = misfits(observations)
    rules = [rule for rule, ids in missed.items() if not ids]
    count = len(observations)
    decimals = observations[0].invoice.decimals
    status = "none" if not rules else "one" if len(rules) == 1 else "several"
    data: dict[str, Any] = {
        "whichround": __version__,
        "status": status,
        "invoices": count,
        "rules_tried": len(CATALOGUE),
        "candidates": [
            {
                "id": rule.id,
                "tax_step": rule.tax_step,
                "tax_mode": rule.tax_mode,
                "amount_step": rule.amount_step,
                "amount_mode": rule.amount_mode,
            }
            for rule in rules
        ],
    }
    invoices = "1 invoice" if count == 1 else f"{count} invoices"
    if status == "none":
        alone = [o.id for o in observations if all(o.id in ids for ids in missed.values())]
        fewest = min(len(ids) for ids in missed.values())
        closest = {rule: ids for rule, ids in missed.items() if len(ids) == fewest < count}
        wrong = _wrong_sums(observations)
        data["no_fit"] = {
            "net_plus_tax_is_not_total": [o.id for o in wrong],
            "no_rule_fits_alone": alone,
            "closest": [{"id": rule.id, "misses": ids} for rule, ids in closest.items()],
        }
        text = [f"No known rule fits ({len(CATALOGUE)} tried on {invoices})."]
        for o in wrong[:10]:
            net, tax, total = (
                _money(v or 0, decimals) for v in (o.printed.net, o.printed.tax, o.printed.total)
            )
            text.append(f"Invoice {o.id}: printed net {net} + tax {tax} is not the printed total {total}.")
        if alone:
            text.append(f"Not reproduced by any rule, even alone: {_names(alone)}")
        else:
            text.append("Every invoice fits some rule, but no single rule fits them all.")
        if len(closest) == len(CATALOGUE):
            text.append(f"Every known rule reproduces the other {count - fewest}.")
        elif closest:
            text += ["", f"Closest: {len(closest)} rules reproduce {count - fewest} of {count} invoices."]
            by_miss: defaultdict[tuple[str, ...], list[Rule]] = defaultdict(list)
            for rule, ids in closest.items():
                by_miss[tuple(ids)].append(rule)
            for names, group in sorted(by_miss.items()):
                text += [f"All but {_names(names)}:", *_describe(group)]
        text += ["", "The cause can be a rule outside the list, a typing error, or a mix of rules."]
        return data, text

    sources = consistent_sources(rules, observations)
    data["consistent_sources"] = [{"name": s.name, "url": s.url} for s in sources]
    if status == "one":
        data["note"] = " ".join(ONE_RULE_NOTE)
        text = [
            f"One of the {len(CATALOGUE)} listed rules fits {invoices}.",
            *ONE_RULE_NOTE,
            "",
            *_describe(rules),
        ]
    else:
        text = [
            f"{len(rules)} of {len(CATALOGUE)} known rules fit {invoices} equally well. "
            "They cannot be told apart yet.",
            "",
            *_describe(rules),
        ]
    if sources:
        text += ["", "Documented behaviour that is still possible:", *(f"  {s.name}" for s in sources)]
    if status == "several":
        search = suggest(rules, observations)
        found = search.suggestion
        data["search"] = {"tried_with_same_features": search.tried_similar, "tried": search.tried}
        data["search"]["missing_figures"] = list(search.missing)
        data["suggestion"] = found and {
            "adds": _adds(found),
            "invoice": _invoice_json(found.invoice),
            "outcomes": [
                {
                    **dict(zip(found.figures, (_money(v, decimals) for v in totals), strict=True)),
                    "candidates": [rule.id for rule in group],
                }
                for totals, group in found.outcomes
            ],
        }
        if found:
            text += _suggestion_text(found, search)
        elif search.missing:
            text += [
                "",
                f"No invoice that separates them by the printed {_and(search.figures)} was found among "
                f"{search.tried} tried.",
                f"The {' or the '.join(search.missing)} could: add one of them to an invoice in your file "
                "and run again.",
            ]
        else:
            text += [
                "",
                f"No invoice that separates them was found among {search.tried} tried. "
                "That is not proof that they always agree.",
            ]
    return data, text


def rules_markdown() -> str:
    def table(rows: Iterable[Sequence[str]]) -> list[str]:
        head, *body = (f"| {' | '.join(row)} |" for row in rows)
        return [head, "|" + "---|" * head.count(" | ") + "---|", *body, ""]

    def limits(names: tuple[str, ...]) -> str:
        return ", ".join(f"`{name}`" for name in names) or "not settled"

    return "\n".join(
        [
            "# Rules and sources",
            "",
            "Written by `whichround --rules`. A test compares this file with the program.",
            "",
            f"A rule is one choice from each table below: {len(CATALOGUE)} rules in all. Each choice has a "
            "source. Not every combination has one, and an answer does not mean that someone documented it.",
            "",
            "## Where tax is rounded",
            "",
            *table([("Name", "Meaning"), *((f"`{k}`", v) for k, v in TAX_STEPS.items())]),
            "The sum is rounded once more at the end, which matters for quantities such as 0.5. "
            "`line_tenth` exists only with `down`, and the two `half` steps only with the three modes to the "
            "nearest. After these three the sum is rounded down, as UK VAT Notice 700 describes. `unit_half` "
            "never rounds the tax of a taxed unit to nil.",
            "",
            "Tax per unit starts from the amount of the line after its discount, divided by the quantity. "
            "That amount is not rounded first, even if the rule rounds line amounts. Only `unit` in the "
            "table for amounts changes it, because it rounds the price itself.",
            "",
            "Two gaps in paragraph 17.5.2 of that notice, on VAT per unit:",
            "",
            "- It also allows three decimals of a pound: 0.0024 pounds become 0.002. No rule here does that.",
            "- It forbids nil when rounding to the nearest penny, but its only example, 0.0024 to 0.005 "
            "pounds, is for the half penny. `unit` has no such floor. If it rounds the tax of a taxed unit "
            "to nil, the entry for the nearest penny is not offered.",
            "",
            "## How line amounts are rounded",
            "",
            *table([("Name", "Meaning"), *((f"`{k}`", v) for k, v in AMOUNT_STEPS.items())]),
            "`discount` follows the Peppol limit of two decimals for both the allowance and the line; the "
            "order of the two roundings is this project's reading. For `unit`, the source rounds the unit "
            "price; taking a percentage discount off first is also a reading. "
            "The sum is rounded once more at the end, in the mode for amounts, also for `exact`. "
            "That mode can differ from the mode for tax. "
            f"It is one of {limits(AMOUNT_MODES)}.",
            "",
            "## Modes",
            "",
            *table([("Name", "Meaning"), *((f"`{k}`", v) for k, v in MODES.items())]),
            "## Sources",
            "",
            "Each page or file was opened and read on 23 December 2026. Products change; check the link. "
            "The last four columns show what the text settles.",
            "",
            *table(
                [
                    ("Source", "What it says", "Tax step", "Tax mode", "Amount step", "Amount mode"),
                    *(
                        (
                            f"[{s.name}]({s.url})",
                            s.says,
                            limits(s.tax_steps),
                            limits(s.tax_modes),
                            limits(s.amount_steps),
                            limits(s.amount_modes),
                        )
                        for s in SOURCES
                    ),
                ]
            ),
        ]
    ).rstrip()


def _show(answer: str, end: str = "\n") -> None:
    # A name that the terminal's encoding lacks is escaped instead of ending the run.
    encoding = sys.stdout.encoding or "utf-8"
    try:
        print(answer.encode(encoding, "backslashreplace").decode(encoding), end=end, flush=True)
    except OSError as error:
        # Python flushes once more when it ends, which must not fail again.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        # The reader has left, as `head` does. Windows can report that as EINVAL.
        if error.errno not in (errno.EPIPE, errno.EINVAL):
            print(f"whichround: cannot write the answer: {error.strerror}", file=sys.stderr)
            raise SystemExit(2) from error


def main(argv: Sequence[str] | None = None) -> int:
    """Python ends with 1 after a crash. Here 1 means "no rule fits", so a crash must end with 2."""
    try:
        return _run(argv)
    except Exception:
        traceback.print_exc()
        return 2


def _run(argv: Sequence[str] | None) -> int:
    parser = argparse.ArgumentParser(
        prog="whichround",
        description="Finds which rounding rules could have produced finished invoices.",
        epilog=EXIT_HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("file", nargs="?", help="JSON file with invoices, or - for standard input")
    parser.add_argument("--json", action="store_true", help="print the answer as JSON")
    parser.add_argument("--rules", action="store_true", help="print the known rules and their sources")
    parser.add_argument("--version", action="version", version=f"whichround {__version__}")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        if sys.stdout is not None:
            _show("", end="")  # --help and --version are still waiting to be written.
        raise
    if sys.stdout is None or (args.file == "-" and sys.stdin is None):  # Closed by the caller, as with >&-
        print("whichround: standard input or output is closed", file=sys.stderr)
        return 2
    if args.rules:
        _show(rules_markdown())
        return 0
    if args.file is None:
        parser.error("name a JSON file, or - for standard input")
    try:
        raw = sys.stdin.buffer.read() if args.file == "-" else Path(args.file).read_bytes()
        observations = parse(raw.decode("utf-8-sig"))
    except (OSError, UnicodeDecodeError, InputError) as error:
        # The message can quote a key from the file, which must not reach the terminal as a control code.
        shown = "".join(c if c.isprintable() else ascii(c)[1:-1] for c in str(error))
        print(f"whichround: {shown}", file=sys.stderr)
        return 2
    data, text = report(observations)
    answer = json.dumps(data, indent=2) if args.json else "\n".join(text)
    _show(answer)
    return EXIT_CODES[data["status"]]
