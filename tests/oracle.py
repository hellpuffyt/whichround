"""A second calculation, written from the descriptions in docs/rules.md.

It shares no code with whichround: plain dictionaries in, decimal.Decimal and the rounding modes of the
standard library inside. The tool itself uses fractions and its own rounding function. Every quotient is
taken once, at the end, so a value that ends exactly on a half cent is never blurred by a division.
"""

import decimal
from decimal import Decimal as D

CONTEXT = decimal.Context(prec=400, traps=[decimal.InvalidOperation, decimal.DivisionByZero])
MODE = {
    "half_up": decimal.ROUND_HALF_UP,
    "half_even": decimal.ROUND_HALF_EVEN,
    "half_down": decimal.ROUND_HALF_DOWN,
    "down": decimal.ROUND_DOWN,
    "up": decimal.ROUND_UP,
}


def cents(value, mode, decimals):
    return value.quantize(D(1).scaleb(-decimals), MODE[mode], CONTEXT)


def woocommerce_totals(invoice, decimals):
    """WooCommerce 11.4.1, from calculate_item_totals: tax and net of a line are rounded apart."""
    with decimal.localcontext(CONTEXT):
        included = invoice["prices_include_tax"]
        net = tax = D(0)
        for line in invoice["lines"]:
            keep = (100 - D(line.get("discount_percent", "0"))) / 100
            amount = D(line["quantity"]) * D(line["unit_price"]) * keep - D(line.get("discount", "0"))
            rate = D(line["tax_rate"])
            over = 100 + rate if included else D(100)
            tax += cents(amount * rate / over, "half_down" if included else "half_up", decimals)
            net += cents(amount * 100 / over if included else amount, "half_up", decimals)
        return {"net": str(net), "tax": str(tax), "total": str(net + tax)}


def invoice_totals(invoice, decimals, tax_step, tax_mode, amount_step, amount_mode):
    with decimal.localcontext(CONTEXT):
        included = invoice["prices_include_tax"]
        charged = D(0)
        rounded_tax = D(0)
        per_rate = {}
        for line in invoice["lines"]:
            q, p, rate = D(line["quantity"]), D(line["unit_price"]), D(line["tax_rate"])
            keep = (100 - D(line.get("discount_percent", "0"))) / 100
            off = D(line.get("discount", "0"))
            plain = q * p * keep - off
            taxed = plain
            if amount_step == "exact":
                amount = plain
            elif amount_step == "line":
                amount = cents(plain, amount_mode, decimals)
            elif amount_step == "discount":
                whole_discount = cents(q * p - plain, amount_mode, decimals)
                amount = cents(q * p - whole_discount, amount_mode, decimals)
            elif amount_step == "unit":
                amount = taxed = q * cents(p * keep, amount_mode, decimals) - off
            charged += amount
            over = 100 + rate if included else D(100)
            if tax_step == "unit":
                rounded_tax += q * cents(taxed * rate / (q * over), tax_mode, decimals)
            elif tax_step == "line":
                rounded_tax += cents(amount * rate / over, tax_mode, decimals)
            elif tax_step == "unit_half":
                exact = taxed * rate / (q * over)
                nearest = cents(exact * 2, tax_mode, decimals) / 2
                smallest = D(5).scaleb(-decimals - 1)
                rounded_tax += q * (smallest if exact > 0 and nearest == 0 else nearest)
            elif tax_step == "line_half":
                rounded_tax += cents(amount * rate * 2 / over, tax_mode, decimals) / 2
            elif tax_step == "line_tenth":
                rounded_tax += cents(amount * rate / over, tax_mode, decimals + 1)
            else:
                per_rate[rate] = per_rate.get(rate, D(0)) + amount
        if tax_step == "rate":
            for rate, amount in per_rate.items():
                over = 100 + rate if included else D(100)
                rounded_tax += cents(amount * rate / over, tax_mode, decimals)
        if tax_step == "document":
            top, bottom = D(0), D(1)
            for rate, amount in per_rate.items():
                over = 100 + rate if included else D(100)
                top, bottom = top * over + amount * rate * bottom, bottom * over
            rounded_tax = top / bottom
        last_mode = "down" if tax_step in ("unit_half", "line_half", "line_tenth") else tax_mode
        tax = cents(rounded_tax, last_mode, decimals)
        charged = cents(charged, amount_mode, decimals)
        net, total = (charged - tax, charged) if included else (charged, charged + tax)
        return {"net": str(net), "tax": str(tax), "total": str(total)}
