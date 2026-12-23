"""The rules themselves: against the second calculation and against the examples in the sources."""

import random
import re
from decimal import Decimal

import pytest
from helpers import observe, printed, random_invoice
from oracle import woocommerce_totals

from whichround.cli import rules_markdown
from whichround.infer import consistent_sources, fitting
from whichround.rules import CATALOGUE, MODES, SOURCES, results


@pytest.mark.parametrize("decimals", [0, 2, 3])
def test_every_rule_agrees_with_the_second_calculation(decimals):
    rng = random.Random(decimals)
    for _ in range(300):
        invoice = random_invoice(rng, decimals)
        for rule in CATALOGUE:
            [observation] = observe([printed(invoice, rule, decimals)], decimals)
            assert observation.printed.matches(results(observation.invoice, [rule])[rule]), (rule, invoice)


def test_rules_are_distinct_and_every_choice_has_a_source():
    assert len(CATALOGUE) == len({rule.id for rule in CATALOGUE}) == 216
    for field, named in (
        ("tax_step", "tax_steps"),
        ("tax_mode", "tax_modes"),
        ("amount_mode", "amount_modes"),
    ):
        for value in {getattr(rule, field) for rule in CATALOGUE}:
            assert any(value in getattr(source, named) for source in SOURCES), value
    for value in {rule.amount_step for rule in CATALOGUE}:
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
    # Two examples from the comments in the program.
    (
        "Odoo 19, round per tax (default)",
        2,
        True,
        lines(("1", "21.53"), ("1", "21.53"), rate="21"),
        {"net": "35.59", "tax": "7.47", "total": "43.06"},
        {("rate", "half_up")},
    ),
    (
        "Odoo 19, round per tax (default)",
        2,
        False,
        lines(("12.12", "12.12"), ("12.12", "12.12"), rate="23"),
        {"net": "293.79", "tax": "67.57"},
        {("rate", "half_up")},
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
    assert steps == {"5.85": {"line", "rate", "document", "line_half", "unit_half"}, "5.86": {"unit"}}


def names(include_tax, items, figures, decimals=2):
    observations = observe(
        [{"prices_include_tax": include_tax, "lines": items, "printed": figures}], decimals
    )
    return {source.name for source in consistent_sources(fitting(observations), observations)}


def test_woocommerce_sends_halves_up_without_tax_in_the_price_and_down_with_it():
    without, inside = "WooCommerce 11.4.1, prices without tax", "WooCommerce 11.4.1, prices with tax"
    half = lines(("1", "0.50"), rate="5")  # tax 2.5 cents
    assert without in names(False, half, {"tax": "0.03"})
    assert not {without, inside} & names(False, half, {"tax": "0.02"})
    half = lines(("1", "0.09"), rate="20")  # 1.5 cents of tax inside
    assert inside in names(True, half, {"tax": "0.01"})
    assert not {without, inside} & names(True, half, {"tax": "0.02"})
    assert not any(re.search(r"WooCommerce.*(later|earlier)", source.name) for source in SOURCES)


def test_woocommerce_is_not_named_when_a_line_has_a_fraction_of_a_cent():
    pair = lines(("1", "1.215"), ("1", "0.496"), rate="19")
    real = {"net": "1.72", "tax": "0.32", "total": "2.04"}  # tax from 1.215 and 0.496: 0.23 + 0.09
    assert woocommerce_totals({"prices_include_tax": False, "lines": pair}, 2) == real
    for figures in (real, {"net": "1.72", "tax": "0.33"}):
        assert not {name for name in names(False, pair, figures) if name.startswith("Woo")}
    one = lines(("1", "1.215"), rate="19")
    real = {"net": "1.02", "tax": "0.19", "total": "1.21"}  # every rule here charges 1.22
    assert woocommerce_totals({"prices_include_tax": True, "lines": one}, 2) == real
    assert not fitting(observe([{"prices_include_tax": True, "lines": one, "printed": real}]))
    # 2 x 1.215 is whole, but WooCommerce does not round the unit price, which would give 2.44.
    assert not {
        name for name in names(False, lines(("2", "1.215"), rate="19"), {"net": "2.44"}) if "Woo" in name
    }


def test_woocommerce_is_named_for_all_its_invoices_with_whole_lines():
    rng = random.Random(11)
    named = 0
    for _ in range(400):
        invoice = random_invoice(rng)
        whole = True
        for line in invoice["lines"]:  # A fixed discount in these invoices is always whole.
            gross = Decimal(line["quantity"]) * Decimal(line["unit_price"]) * 100
            off = gross * Decimal(line.get("discount_percent", "0")) / 100
            whole = whole and gross % 1 == 0 and off % 1 == 0
        found = names(invoice["prices_include_tax"], invoice["lines"], woocommerce_totals(invoice, 2))
        kind = "with" if invoice["prices_include_tax"] else "without"
        assert {n for n in found if "Woo" in n} == (
            {f"WooCommerce 11.4.1, prices {kind} tax"} if whole else set()
        )
        named += whole
    assert 50 < named < 350


def test_odoo_default_is_not_the_method_per_line():
    pair = lines(("1", "21.53"), ("1", "21.53"), rate="21")
    odoo = {
        tax: {n for n in names(True, pair, {"tax": tax}) if n.startswith("Odoo")} for tax in ("7.47", "7.48")
    }
    assert odoo == {"7.47": {"Odoo 19, round per tax (default)"}, "7.48": {"Odoo 19, round per line"}}


def test_hmrc_half_pennies():
    penny, half = "UK VAT Notice 700, 17.5.2, nearest penny", "UK VAT Notice 700, 17.5.2, nearest half penny"
    small = lines(("100", "0.012"), rate="20")  # 0.24 pence of tax for each unit
    assert half in names(False, small, {"tax": "0.50"})
    # The notice forbids nil, although the plain rounding to a penny gives it.
    assert not {penny, half} & names(False, small, {"tax": "0"})
    assert penny in names(False, lines(("100", "0.012"), rate="0"), {"tax": "0"})  # not a taxed unit
    # Three lines with 1.4 pence of tax: 1.5 + 1.5 + 1.5 = 4.5, and the total goes down to 4.
    per_line = "UK VAT Notice 700, 17.5.1, nearest half penny"
    three = lines(*[("1", "0.07")] * 3, rate="20")
    assert per_line in names(False, three, {"tax": "0.04"})
    assert per_line not in names(False, three, {"tax": "0.05"})


def test_frappe_legacy_sends_halves_up_only_with_decimals():
    legacy = "Frappe, Banker's Rounding (legacy), currency with"
    half = lines(("1", "0.125"), rate="0")
    assert legacy + " decimals" in names(False, half, {"net": "0.13"})
    assert not {name for name in names(False, half, {"net": "0.12"}) if name.startswith(legacy)}
    half = lines(("1", "2.5"), rate="0")
    assert legacy + "out decimals" in names(False, half, {"net": "2"}, 0)
    assert not {name for name in names(False, half, {"net": "3"}, 0) if name.startswith(legacy)}


def test_japan_allows_any_method():
    name = "Japan National Tax Agency, invoice Q&A 57"
    [source] = [source for source in SOURCES if source.name == name]
    assert "any method" in source.says and "examples" in source.says
    pair = lines(("1", "25"), rate="10") + lines(("1", "45"), rate="10")  # 7 per rate
    assert name in names(False, pair, {"tax": "7"}, 0)
    assert {rule.tax_mode for rule in CATALOGUE if source.allows(rule)} == set(MODES)
