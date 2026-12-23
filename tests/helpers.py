"""Invented invoices for the tests. Totals are always printed by the independent calculation."""

import json
import random

from oracle import invoice_totals

from whichround.invoice import parse

RATES = ("5", "5.5", "7", "8", "8.1", "10", "12.5", "19", "20", "21", "25")


def random_invoice(
    rng: random.Random, decimals: int = 2, include_tax: bool | None = None, rates=RATES
) -> dict:
    lines = []
    for _ in range(rng.randint(1, 5)):
        line = {
            "quantity": rng.choice(["1", "2", "3", "7", "12", "0.5", "1.25"]),
            "unit_price": f"{rng.randint(100, 9999)}",
            "tax_rate": rng.choice(rates),
        }
        if decimals:
            line["unit_price"] = (
                f"{line['unit_price'][:-decimals] or 0}.{line['unit_price'][-decimals:]:0>{decimals}}"
            )
        if rng.random() < 0.4:
            line["discount_percent"] = rng.choice(["5", "10", "12.5", "33"])
        if rng.random() < 0.2:
            line["discount"] = "0.02" if decimals else "1"
        lines.append(line)
    chosen = rng.random() < 0.5 if include_tax is None else include_tax
    return {"prices_include_tax": chosen, "lines": lines}


def printed(invoice: dict, rule, decimals: int = 2) -> dict:
    """The invoice as a system with this rule would print it."""
    steps = rule.tax_step, rule.tax_mode, rule.amount_step, rule.amount_mode
    return {**invoice, "printed": invoice_totals(invoice, decimals, *steps)}


def document(invoices: list, decimals: int = 2) -> dict:
    return {"currency_decimals": decimals, "invoices": invoices}


def observe(invoices: list, decimals: int = 2):
    return parse(json.dumps(document(invoices, decimals)))
