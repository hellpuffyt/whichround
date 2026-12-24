"""Finds the rules that fit, and an invoice that would separate them."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from fractions import Fraction
from itertools import chain

from whichround.invoice import FIGURES, Invoice, Line, Observation
from whichround.rules import CATALOGUE, SOURCES, Rule, Source, lines_are_whole, results, unit_tax_becomes_nil

EXTRA_RATES = tuple(Fraction(rate) for rate in (5, 10, 12, 20, 25))
DISCOUNTS = tuple(Fraction(percent) for percent in ("10", "5", "12.5", "15"))
SHAPES = 200
# The time of the search grows with the number of rates, so it uses only the most frequent ones.
MAX_RATES = 8


def misfits(observations: Sequence[Observation]) -> dict[Rule, list[str]]:
    """For each rule, the ids of the invoices that it does not reproduce."""
    found: dict[Rule, list[str]] = {rule: [] for rule in CATALOGUE}
    for observation in observations:
        for rule, totals in results(observation.invoice, CATALOGUE).items():
            if not observation.printed.matches(totals):
                found[rule].append(observation.id)
    return found


def fitting(observations: Sequence[Observation]) -> list[Rule]:
    return [rule for rule, missed in misfits(observations).items() if not missed]


def consistent_sources(rules: Sequence[Rule], observations: Sequence[Observation]) -> list[Source]:
    kinds = {o.invoice.prices_include_tax for o in observations}
    has_decimals = observations[0].invoice.decimals > 0
    whole = all(lines_are_whole(o.invoice) for o in observations)

    def possible(source: Source, rule: Rule) -> bool:
        return source.allows(rule) and not (
            source.forbids_nil and any(unit_tax_becomes_nil(o.invoice, rule) for o in observations)
        )

    return [
        source
        for source in SOURCES
        if (source.prices_include_tax is None or kinds == {source.prices_include_tax})
        and source.has_decimals in (None, has_decimals)
        and (whole or not source.whole_lines_only)
        and any(possible(source, rule) for rule in rules)
    ]


@dataclass(frozen=True)
class Suggestion:
    invoice: Invoice
    # The printed figures that the invoice was chosen by.
    figures: tuple[str, ...]
    # Each possible result, one number for each of these figures, with the rules that lead to it.
    outcomes: tuple[tuple[tuple[int, ...], tuple[Rule, ...]], ...]
    adds_discount: bool
    adds_rate: bool


@dataclass(frozen=True)
class Search:
    suggestion: Suggestion | None
    # How many invoices were tried without anything that the given invoices lack.
    tried_similar: int
    tried: int
    # The figures the search was judged by, and those that could help although no invoice shows them.
    figures: tuple[str, ...]
    missing: tuple[str, ...] = ()


def _invoices(
    rates: Sequence[Fraction], discounts: Sequence[Fraction], include_tax: bool, decimals: int
) -> Iterator[Invoice]:
    """A fixed list of small invoices: every price in a run of 200, alone and combined."""
    zero = Fraction(0)

    def line(price: int, quantity: int, rate: Fraction, discount: Fraction) -> Line:
        return Line(Fraction(quantity), Fraction(100 + price % SHAPES, 10**decimals), discount, zero, rate)

    for number in range(SHAPES):
        for quantity in (1, 3):
            for rate in rates:
                # The division shifts the pairing, so that every discount meets odd and even prices.
                discount = discounts[(number + number // 8) % len(discounts)]
                yield Invoice((line(number, quantity, rate, discount),), include_tax, decimals)
    for size in (2, 3):
        for number in range(SHAPES):
            # The multipliers have no factor in common with 200, so each line runs through every price.
            # Every second invoice has one rate only. Otherwise "per line" could look like "per rate".
            step = number % 2
            lines = [
                line(
                    number * (1, 37, 73)[index] + 11 * index,
                    1 + (number * (1, 3, 7)[index] + index) % 6,
                    rates[(number // 2 + index * step) % len(rates)],
                    discounts[(number + number // 8 + index) % len(discounts)],
                )
                for index in range(size)
            ]
            yield Invoice(tuple(sorted(lines)), include_tax, decimals)


def _groups(
    invoice: Invoice, rules: Sequence[Rule], figures: Sequence[str]
) -> dict[tuple[int, ...], list[Rule]]:
    """The rules that give the same result in these figures. The others would not be seen on paper."""
    places = [FIGURES.index(name) for name in figures]
    groups: defaultdict[tuple[int, ...], list[Rule]] = defaultdict(list)
    for rule, totals in results(invoice, rules).items():
        groups[tuple(totals[place] for place in places)].append(rule)
    return groups


def _best(
    rules: Sequence[Rule], invoices: Iterator[Invoice], figures: Sequence[str]
) -> tuple[Invoice | None, int]:
    """The invoice whose largest group of rules with equal results is smallest."""
    best: Invoice | None = None
    best_score = (len(rules), -1)
    tried = 0
    for invoice in invoices:
        tried += 1
        groups = _groups(invoice, rules, figures)
        score = (max(map(len, groups.values())), -len(groups))
        if score < best_score:
            best, best_score = invoice, score
            if len(groups) == len(rules):
                break
    return best, tried


def suggest(rules: Sequence[Rule], observations: Sequence[Observation]) -> Search:
    """Looks for an invoice that separates the rules by what the given invoices print."""
    printed = [frozenset(o.printed.figures()) for o in observations]
    # What every invoice prints comes first. A figure that only some print is the second choice.
    for shown in dict.fromkeys((frozenset.intersection(*printed), frozenset.union(*printed))):
        if shown:
            search = _search(rules, observations, tuple(sorted(shown)))
            if search.suggestion:
                return search
    # Two figures give the third, so a figure can only be missing if there is just one.
    if len(shown) == 1 and _search(rules, observations, FIGURES).suggestion:
        return replace(search, missing=tuple(name for name in FIGURES if name not in shown))
    return search


def _search(rules: Sequence[Rule], observations: Sequence[Observation], figures: tuple[str, ...]) -> Search:
    """Looks first for an invoice that needs nothing the given invoices do not already have."""
    lines = [line for o in observations for line in o.invoice.lines]
    times = Counter(line.tax_rate for line in lines if line.tax_rate)
    known = set(times)
    seen = sorted(sorted(times, key=lambda rate: (-times[rate], rate))[:MAX_RATES]) or [Fraction(0)]
    more = sorted({*seen, *EXTRA_RATES})
    has_discount = any(line.discount_percent or line.discount for line in lines)
    kinds = sorted({o.invoice.prices_include_tax for o in observations})
    decimals = observations[0].invoice.decimals
    none: tuple[Fraction, ...] = (Fraction(0),)
    levels = [(seen, none, False, False)]
    if has_discount:
        levels = [(seen, DISCOUNTS, False, False)]
    else:
        levels.append((seen, DISCOUNTS, True, False))
    levels.append((more, none, False, True))
    levels.append((more, DISCOUNTS, not has_discount, True))
    tried = similar = 0
    for level, (rates, discounts, adds_discount, adds_rate) in enumerate(levels):
        pools = [_invoices(rates, discounts, kind, decimals) for kind in kinds]
        invoice, count = _best(rules, chain.from_iterable(pools), figures)
        tried += count
        if level == 0:
            similar = count
        if invoice:
            groups = _groups(invoice, rules, figures)
            outcomes = tuple((result, tuple(groups[result])) for result in sorted(groups))
            used_rates = {line.tax_rate for line in invoice.lines}
            return Search(
                Suggestion(invoice, figures, outcomes, adds_discount, adds_rate and not used_rates <= known),
                similar,
                tried,
                figures,
            )
    return Search(None, similar, tried, figures)
