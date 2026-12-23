"""The rules themselves: against the second calculation and against the examples in the sources."""

import random

import pytest
from helpers import observe, printed, random_invoice

from whichround.cli import rules_markdown
from whichround.infer import consistent_sources, fitting
from whichround.rules import CATALOGUE, SOURCES, results


@pytest.mark.parametrize("decimals", [0, 2, 3])
def test_every_rule_agrees_with_the_second_calculation(decimals):
    rng = random.Random(decimals)
    for _ in range(300):
        invoice = random_invoice(rng, decimals)
        for rule in CATALOGUE:
            [observation] = observe([printed(invoice, rule, decimals)], decimals)
            assert observation.printed.matches(results(observation.invoice, [rule])[rule]), (rule, invoice)


def test_rules_are_distinct_and_every_choice_has_a_source():
    assert len(CATALOGUE) == len({rule.id for rule in CATALOGUE}) == 168
    for field, named in (
        ("tax_step", "tax_steps"),
        ("tax_mode", "tax_modes"),
        ("amount_mode", "amount_modes"),
    ):
        for value in {getattr(rule, field) for rule in CATALOGUE}:
            assert any(value in getattr(source, named) for source in SOURCES), value
    # "exact" is the absence of a rounding step, so it has no source of its own.
    for value in {rule.amount_step for rule in CATALOGUE} - {"exact"}:
        assert any(value in source.amount_steps for source in SOURCES), value


def test_rules_document_is_current(request):
    assert (request.config.rootpath / "docs/rules.md").read_text(encoding="utf-8") == rules_markdown() + "\n"


def lines(*items, rate):
    return [{"quantity": q, "unit_price": p, "tax_rate": rate} for q, p in items]


VAT1 = lines(("1", "11.11"), ("1", "22.22"), ("1", "33.33"), ("1", "44.44"), rate="10")
# The page writes 5.555 for the third price in two steps, but calculates with 55.555.
ORO = lines(("100", "0.005"), ("100", "23.575"), ("100", "55.555"), rate="9")

# Figures printed in the source, and what must be left of the choices that it describes.
PUBLISHED = [
    (
        "Japan National Tax Agency, invoice Q&A 57",
        0,
        True,
        lines(("1", "60000"), rate="10") + lines(("1", "40000"), rate="8"),
        {"tax": "8416"},  # 5,454 + 2,962
        {("rate", "down")},
    ),
    # The table for one tax code: 1.12 + 2.23 + 3.34 + 4.45 per line, 11.11 in total.
    ("Dynamics 365 Finance, Line", 2, False, VAT1, {"tax": "11.14"}, {("line", "up")}),
    (
        "Dynamics 365 Finance, Total",
        2,
        False,
        VAT1,
        {"tax": "11.11"},
        {("rate", "half_up"), ("rate", "down"), ("rate", "up")},
    ),
    (
        "Stripe Tax",
        2,
        True,
        lines(("1", "79.20"), rate="19"),
        {"net": "66.55", "tax": "12.65", "total": "79.20"},
        {("rate", "half_up")},
    ),
    ("OroCommerce, Unit Price and Item", 2, False, ORO, {"tax": "712.35"}, {("line", "half_up")}),
    ("OroCommerce, Unit Price and Total", 2, False, ORO, {"tax": "712.35"}, {("document", "half_up")}),
    # The page adds 0.05 + 212.18 + 500.
    ("OroCommerce, Row Total and Item", 2, False, ORO, {"tax": "712.23"}, {("line", "half_up")}),
    (
        "GOBL, currency rounding",
        2,
        True,
        lines(("1", "10.00"), rate="21"),
        {"net": "8.26"},
        {("rate", "half_up")},
    ),
]


@pytest.mark.parametrize("name, decimals, include_tax, items, figures, expected", PUBLISHED)
def test_published_examples(name, decimals, include_tax, items, figures, expected):
    invoice = {"prices_include_tax": include_tax, "lines": items, "printed": figures}
    observations = observe([invoice], decimals)
    [source] = [source for source in SOURCES if source.name == name]
    fit = [rule for rule in fitting(observations) if source.allows(rule)]
    assert {(rule.tax_step, rule.tax_mode) for rule in fit} == expected
    assert source in consistent_sources(fit, observations)


def test_public_report_of_two_totals_for_one_order():
    """WooCommerce issue 54525: 2 x 3.54 with 21% tax inside gives net 5.85, the reporter expects 5.86."""
    items = lines(("2", "3.54"), rate="21")
    steps = {}
    for net in ("5.85", "5.86"):
        fit = fitting(observe([{"prices_include_tax": True, "lines": items, "printed": {"net": net}}]))
        steps[net] = {rule.tax_step for rule in fit if rule.tax_mode == "half_up"}
    assert steps == {"5.85": {"line", "rate", "document"}, "5.86": {"unit"}}
