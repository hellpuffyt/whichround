"""Properties of the answer: the true rule stays, suggestions separate, order does not matter."""

import json
import random
from decimal import Decimal
from itertools import combinations

import pytest
from helpers import observe, printed, random_invoice
from oracle import invoice_totals

from whichround import infer
from whichround.cli import _invoice_json, report
from whichround.infer import fitting, suggest
from whichround.rules import CATALOGUE, results

START = {
    "id": "start",
    "lines": [{"quantity": "1", "unit_price": "1.00", "tax_rate": "20"}],
}


@pytest.fixture(scope="module")
def remembered():
    """Runs the real search, but builds each list of invoices and each result only once."""
    pools, known = {}, {}
    build = infer._invoices

    def invoices(rates, discounts, include_tax, decimals):
        key = tuple(rates), tuple(discounts), include_tax, decimals
        if key not in pools:
            pools[key] = list(build(*key))
            known.update((id(invoice), results(invoice, CATALOGUE)) for invoice in pools[key])
        return iter(pools[key])

    def recall(invoice, rules):
        if id(invoice) not in known:
            return results(invoice, rules)
        return {rule: known[id(invoice)][rule] for rule in rules}

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(infer, "_invoices", invoices)
        patch.setattr(infer, "results", recall)
        yield


def second(rule, invoice, decimals=2):
    """Net, tax and total from the independent calculation, for an invoice made by the tool."""
    steps = rule.tax_step, rule.tax_mode, rule.amount_step, rule.amount_mode
    figures = invoice_totals(_invoice_json(invoice), decimals, *steps)
    return tuple(int(figures[key].replace(".", "")) for key in ("net", "tax", "total"))


@pytest.mark.parametrize("rule", CATALOGUE, ids=lambda rule: rule.id)
def test_true_rule_always_stays(rule):
    rng = random.Random(rule.id)
    for _ in range(5):
        invoices = [printed(random_invoice(rng), rule) for _ in range(rng.randint(1, 6))]
        assert rule in fitting(observe(invoices))


@pytest.mark.parametrize("include_tax", [False, True], ids=["without tax", "with tax"])
def test_every_pair_gets_an_invoice_that_separates_it(remembered, include_tax):
    figures = {"net": "1.00", "tax": "0.20", "total": "1.20"}
    start = observe([{**START, "prices_include_tax": include_tax, "printed": figures}])
    checked = {}
    for pair in combinations(CATALOGUE, 2):
        suggestion = suggest(pair, start).suggestion
        assert suggestion is not None, pair
        assert len(suggestion.outcomes) == 2
        for expected, [rule] in suggestion.outcomes:
            key = rule, id(suggestion.invoice)
            if key not in checked:
                checked[key] = second(rule, suggestion.invoice)
            assert checked[key] == expected


@pytest.mark.parametrize("include_tax", [False, True], ids=["without tax", "with tax"])
def test_following_the_suggestions_ends_at_the_true_rule(remembered, include_tax):
    needed = []
    answers = {}  # Many true rules share their first invoices.
    for truth in CATALOGUE:
        invoices = [printed({**START, "prices_include_tax": include_tax}, truth)]
        for step in range(20):
            key = json.dumps(invoices)
            if key not in answers:
                rules = fitting(observe(invoices))
                answers[key] = rules, suggest(rules, observe(invoices)).suggestion if len(rules) > 1 else None
            rules, suggestion = answers[key]
            assert truth in rules
            if len(rules) == 1:
                break
            assert suggestion is not None
            assert sorted(r.id for _, group in suggestion.outcomes for r in group) == sorted(
                r.id for r in rules
            )
            assert len(suggestion.outcomes) > 1
            [figures] = [figures for figures, group in suggestion.outcomes if truth in group]
            assert second(truth, suggestion.invoice) == figures
            invoices.append(printed({"id": str(step), **_invoice_json(suggestion.invoice)}, truth))
        assert rules == [truth]
        needed.append(len(invoices))
    # Quoted in the README: median and maximum number of invoices, the first one included.
    assert (sorted(needed)[len(needed) // 2], max(needed)) == (6, 8)


@pytest.mark.parametrize(
    "figure, include_tax, settled",
    # With tax in the prices the total never shows how tax was rounded. Without it, the net never does.
    [("total", True, False), ("tax", True, False), ("net", False, False), ("total", False, True)],
)
def test_suggestions_use_only_the_printed_figure(remembered, figure, include_tax, settled):
    def only(invoice, truth):
        done = printed(invoice, truth)
        return {**done, "printed": {figure: done["printed"][figure]}}

    others = sorted({"net", "tax", "total"} - {figure})
    ends = set()
    for truth in CATALOGUE[::27]:
        invoices = [only({**START, "prices_include_tax": include_tax}, truth)]
        left = len(CATALOGUE) + 1
        while True:
            rules = fitting(observe(invoices))
            assert truth in rules
            assert len(rules) < left  # Otherwise the same invoice would be suggested for ever.
            left = len(rules)
            if left == 1:
                break
            search = suggest(rules, observe(invoices))
            if search.suggestion is None:
                assert sorted(search.missing) == others
                # Naming it is not enough: with that figure, the search has to go on.
                full = printed({**START, "id": "full", "prices_include_tax": include_tax}, truth)
                again = observe([*invoices, full])
                assert suggest(fitting(again), again).suggestion or len(fitting(again)) == 1
                break
            assert search.missing == ()
            assert search.suggestion.figures == (figure,)
            assert len(search.suggestion.outcomes) > 1
            left_by_figure = dict(search.suggestion.outcomes)
            invoices.append(only({"id": str(left), **_invoice_json(search.suggestion.invoice)}, truth))
            value = int(invoices[-1]["printed"][figure].replace(".", ""))
            assert set(left_by_figure[(value,)]) == set(fitting(observe(invoices)))
        ends.add(len(rules) == 1)
    assert ends == {True} if settled else False in ends


def test_a_figure_that_only_some_invoices_print_is_the_second_choice():
    lines = [{"quantity": "3", "unit_price": "1.15", "tax_rate": "20"}]
    invoice = {"prices_include_tax": True, "lines": lines}
    observations = observe(
        [
            {**invoice, "id": "a", "printed": {"total": "3.45", "tax": "0.58"}},
            {**invoice, "id": "b", "printed": {"total": "3.45"}},
        ]
    )
    assert suggest(CATALOGUE, observations).suggestion.figures == ("total",)
    # These two differ only in the tax, so the total cannot help.
    pair = [
        r
        for r in CATALOGUE
        if r.id in ("tax:line/up amounts:line/half_up", "tax:line/down amounts:line/half_up")
    ]
    assert suggest(pair, observations).suggestion.figures == ("tax", "total")


@pytest.mark.parametrize("decimals", [0, 3])
def test_suggestions_work_in_other_currencies(remembered, decimals):
    start = {**START, "prices_include_tax": False, "lines": [{**START["lines"][0], "unit_price": "100"}]}
    for truth in CATALOGUE[::13]:
        observations = observe([printed(start, truth, decimals)], decimals)
        suggestion = suggest(fitting(observations), observations).suggestion
        assert suggestion is not None
        for figures, group in suggestion.outcomes:
            assert all(second(rule, suggestion.invoice, decimals) == figures for rule in group)


def test_order_of_lines_and_invoices_does_not_matter(remembered):
    rng = random.Random(7)
    for round_number in range(8):
        truth = rng.choice(CATALOGUE)
        invoices = [
            {"id": f"i{n}", **printed(random_invoice(rng, rates=("5", "20")), truth)} for n in range(3)
        ]
        if round_number % 3 == 0:  # also when nothing fits
            invoices[0]["printed"] = {"tax": "99999.99"}
        expected = report(observe(invoices))
        for _ in range(2):
            rng.shuffle(invoices)
            for invoice in invoices:
                rng.shuffle(invoice["lines"])
            assert report(observe(invoices)) == expected


def test_suggestion_first_stays_within_what_the_invoices_have():
    lines = [{"quantity": "1", "unit_price": "1.00", "tax_rate": "20"}]
    observations = observe(
        [{"prices_include_tax": False, "lines": lines, "printed": {"net": "1.00", "tax": "0.20"}}]
    )
    by_step = [rule for rule in CATALOGUE if rule.id.startswith(("tax:line/half_up", "tax:rate/half_up"))]
    same_amounts = [rule for rule in by_step if rule.id.endswith("amounts:exact/half_up")]
    near = suggest(same_amounts, observations).suggestion
    assert not near.adds_rate and not near.adds_discount
    assert {line.tax_rate for line in near.invoice.lines} == {20}
    # With one rate, "per rate" and "per invoice" are the same thing. Only a second rate can separate them.
    rate = next(rule for rule in CATALOGUE if rule.id == "tax:rate/half_up amounts:exact/half_up")
    document = next(rule for rule in CATALOGUE if rule.id == "tax:document/half_up amounts:exact/half_up")
    far = suggest([rate, document], observations).suggestion
    assert far.adds_rate and len({line.tax_rate for line in far.invoice.lines}) > 1


def test_many_known_rates_still_allow_two_lines_with_one_rate():
    """ "Per line" and "per rate" differ only when two lines share a rate."""
    lines = [{"quantity": "1", "unit_price": "1.00", "tax_rate": rate} for rate in ("5", "8", "19", "20")]
    observations = observe(
        [{"prices_include_tax": False, "lines": lines, "printed": {"net": "4.00", "tax": "0.52"}}]
    )
    names = ("tax:line/half_up amounts:exact/half_up", "tax:rate/half_up amounts:exact/half_up")
    found = suggest([rule for rule in CATALOGUE if rule.id in names], observations).suggestion
    assert found is not None
    assert not found.adds_rate


def test_many_rates_do_not_make_the_search_longer():
    def tried(count):
        lines = [
            {"quantity": "1", "unit_price": "1.00", "tax_rate": str(n / 10)} for n in range(1, count + 1)
        ]
        invoices = [
            {"prices_include_tax": False, "lines": lines, "printed": {"net": f"{count}.00", "tax": "1"}}
        ]
        observations = observe(invoices)
        return suggest(CATALOGUE[:1], observations).tried

    assert tried(999) == tried(infer.MAX_RATES) > tried(2)


def test_the_search_uses_the_most_frequent_rates():
    rates = [str(n) for n in range(1, 21)] + ["19"] * 2
    lines = [{"quantity": "1", "unit_price": "1.00", "tax_rate": rate} for rate in rates]
    observations = observe(
        [{"prices_include_tax": False, "lines": lines, "printed": {"net": "22.00", "tax": "2.48"}}]
    )
    found = suggest(CATALOGUE, observations).suggestion
    assert {line.tax_rate for line in found.invoice.lines} <= {1, 2, 3, 4, 5, 6, 7, 19}


def test_no_separating_invoice_is_reported_as_not_found():
    observations = observe([{**START, "prices_include_tax": False, "printed": {"net": "1.00"}}])
    search = suggest(CATALOGUE[:1], observations)
    assert search.suggestion is None
    assert search.tried > search.tried_similar > 0


def test_changed_totals_are_noticed():
    """A total no rule can produce must never be explained away."""
    rng = random.Random(3)
    for _ in range(40):
        invoice = random_invoice(rng)
        possible = {tuple(printed(invoice, rule)["printed"].values()) for rule in CATALOGUE}
        net, tax, _ = next(iter(possible))
        wrong = {"net": net, "tax": str(Decimal(tax) + 5)}
        assert fitting(observe([{**invoice, "printed": wrong}])) == []
