"""The rules that whichround knows, where they come from, and what each one computes."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from whichround.invoice import Invoice

# How line amounts are rounded before anything is added up.
AMOUNT_STEPS = {
    "exact": "not rounded before the invoice total",
    "line": "each line is rounded",
    "discount": "the discount is rounded, then each line",
    "unit": "the unit price after a percentage discount is rounded",
}
# Where the tax is rounded. The invoice total tax is always rounded at the end as well.
TAX_STEPS = {
    "unit": "per unit",
    "line": "per line",
    "line_tenth": "per line to a tenth of the smallest coin",
    "rate": "once per tax rate",
    "document": "once per invoice",
}
MODES: dict[str, str] = {
    "half_up": "half up",
    "half_even": "half to even",
    "half_down": "half down",
    "down": "down",
    "up": "up",
}
AMOUNT_MODES = ("half_up", "half_even")


@dataclass(frozen=True)
class Rule:
    tax_step: str
    tax_mode: str
    amount_step: str
    amount_mode: str

    @property
    def id(self) -> str:
        return f"tax:{self.tax_step}/{self.tax_mode} amounts:{self.amount_step}/{self.amount_mode}"


TAX_RULES = [
    (step, mode)
    for step in TAX_STEPS
    for mode in MODES
    # Only rounding down to a tenth is documented.
    if step != "line_tenth" or mode == "down"
]
CATALOGUE = tuple(
    Rule(tax_step, tax_mode, amount_step, amount_mode)
    for tax_step, tax_mode in TAX_RULES
    for amount_step in AMOUNT_STEPS
    for amount_mode in AMOUNT_MODES
)


@dataclass(frozen=True)
class Source:
    """A document or program that was read. An empty field means that it does not settle the point."""

    name: str
    url: str
    says: str
    tax_steps: tuple[str, ...] = ()
    tax_modes: tuple[str, ...] = ()
    amount_steps: tuple[str, ...] = ()
    amount_modes: tuple[str, ...] = ()
    # Set if the text applies only to prices with tax (True) or without tax (False).
    prices_include_tax: bool | None = None

    def allows(self, rule: Rule) -> bool:
        return all(
            not allowed or value in allowed
            for allowed, value in (
                (self.tax_steps, rule.tax_step),
                (self.tax_modes, rule.tax_mode),
                (self.amount_steps, rule.amount_step),
                (self.amount_modes, rule.amount_mode),
            )
        )


_NEAREST = ("half_up", "half_even", "half_down")
_HMRC = "https://www.gov.uk/guidance/vat-guide-notice-700"
_ADOBE = "https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/site-store/taxes/taxes"
_ORO = "https://doc.oroinc.com/user/back-office/system/configuration/commerce/taxation/tax-calculation/"
_D365 = (
    "https://learn.microsoft.com/en-us/dynamics365/finance/localizations/global/"
    "tax-calculation-rounding-rules"
)
_NTA = "https://www.nta.go.jp/taxes/shiraberu/zeimokubetsu/shohi/keigenzeiritsu/pdf/qa/57.pdf"
_WOO = "https://github.com/woocommerce/woocommerce/blob/{}/plugins/woocommerce/includes/wc-core-functions.php"
_ODOO = "https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_tax.py"
_GOBL = "https://docs.gobl.org/overview/rounding"
_FRAPPE = "https://github.com/frappe/frappe/blob/develop/frappe/utils/data.py"

SOURCES = (
    Source(
        "UK VAT Notice 700, 17.5",
        _HMRC,
        "An invoice trader may round the total VAT on an invoice down to a whole penny.",
        ("document",),
        ("down",),
    ),
    Source(
        "UK VAT Notice 700, 17.5.1, tenth of a penny",
        _HMRC,
        "VAT per line is rounded down to 0.1 pence; the final total may be rounded down to a penny.",
        ("line_tenth",),
        ("down",),
    ),
    Source(
        "UK VAT Notice 700, 17.5.1, nearest penny",
        _HMRC,
        "VAT per line is rounded to the nearest penny. The text does not settle exact halves.",
        ("line",),
        _NEAREST,
    ),
    Source(
        "UK VAT Notice 700, 17.5.2, nearest penny",
        _HMRC,
        "VAT per unit is rounded to the nearest penny. The text does not settle exact halves.",
        ("unit",),
        _NEAREST,
    ),
    Source(
        "Japan National Tax Agency, invoice Q&A 57",
        _NTA,
        "One rounding per tax rate per invoice. Up, down or half up is the issuer's choice; "
        "rounding per item is not accepted.",
        ("rate",),
        ("up", "down", "half_up"),
    ),
    Source(
        "Peppol BIS Billing 3.0",
        "https://docs.peppol.eu/poacc/billing/3.0/bis/",
        "Line allowance and line net amounts have two decimals; tax per category and rate is rounded "
        "to two decimals (BR-CO-17). The text read does not settle exact halves.",
        ("rate",),
        _NEAREST,
        ("line", "discount"),
        prices_include_tax=False,
    ),
    Source(
        "Stripe Tax",
        "https://docs.stripe.com/tax/calculating",
        "Amounts with the same rate are taxed together, then rounded half up.",
        ("rate",),
        ("half_up",),
    ),
    Source(
        "Odoo 19, round per line",
        _ODOO,
        "The line amount and its tax are each rounded, half up by default.",
        ("line",),
        ("half_up",),
        ("line",),
        ("half_up",),
    ),
    Source(
        "WooCommerce 11.5 and later, default",
        _WOO.format("trunk"),
        "Tax is rounded per line, half up, unless rounding at subtotal level is switched on.",
        ("line",),
        ("half_up",),
    ),
    Source(
        "WooCommerce 11.4 and earlier, prices with tax",
        _WOO.format("11.4.0"),
        "The same, but exact halves of tax go down when prices include tax (read in 11.4.0 and 10.0.0).",
        ("line",),
        ("half_down",),
        prices_include_tax=True,
    ),
    Source(
        "Adobe Commerce, Unit Price",
        _ADOBE,
        "Tax is rounded for each item and then added. The mode is not stated.",
        ("unit",),
    ),
    Source(
        "Adobe Commerce, Row Total",
        _ADOBE,
        "Tax is rounded for each line and then added. The mode is not stated.",
        ("line",),
    ),
    Source(
        "Adobe Commerce, Total",
        _ADOBE,
        "Unrounded tax is added up and rounded once for the order. The mode is not stated.",
        ("document",),
    ),
    Source(
        "OroCommerce, Unit Price and Item",
        _ORO,
        "The unit price is rounded, then the tax of each line.",
        ("line",),
        ("half_up",),
        ("unit",),
        ("half_up",),
    ),
    Source(
        "OroCommerce, Unit Price and Total",
        _ORO,
        "The unit price is rounded, then the tax once at the end.",
        ("document",),
        ("half_up",),
        ("unit",),
        ("half_up",),
    ),
    Source(
        "OroCommerce, Row Total and Item",
        _ORO,
        "The line is rounded, then the tax of each line.",
        ("line",),
        ("half_up",),
        ("line",),
        ("half_up",),
    ),
    Source(
        "OroCommerce, Row Total and Total",
        _ORO,
        "The line is rounded, then the tax once at the end.",
        ("document",),
        ("half_up",),
        ("line",),
        ("half_up",),
    ),
    Source(
        "Dynamics 365 Finance, Line",
        _D365,
        "Tax is rounded per line. The method is Normal (half up in the example), Downward or Rounding-up.",
        ("line",),
        ("half_up", "down", "up"),
    ),
    Source(
        "Dynamics 365 Finance, Total",
        _D365,
        "Tax is calculated across all lines of a document for each tax code, with the same three methods.",
        ("rate",),
        ("half_up", "down", "up"),
    ),
    Source(
        "GOBL, currency rounding",
        _GOBL,
        "Lines are rounded to the currency; tax is calculated on the total per rate. Halves go up.",
        ("rate",),
        ("half_up",),
        ("line", "discount"),
        ("half_up",),
    ),
    Source(
        "Frappe, Banker's Rounding",
        _FRAPPE,
        "The rounding method is one setting for the whole system; this one sends halves to even.",
        (),
        ("half_even",),
        (),
        ("half_even",),
    ),
    Source(
        "Frappe, Commercial Rounding",
        _FRAPPE,
        "The rounding method is one setting for the whole system; this one sends halves away from zero.",
        (),
        ("half_up",),
        (),
        ("half_up",),
    ),
)


def round_to_int(value: Fraction, mode: str) -> int:
    if value < 0:  # A rounded unit price can fall just below a fixed discount.
        return -round_to_int(-value, mode)
    whole, rest = divmod(value.numerator, value.denominator)
    twice = 2 * rest - value.denominator
    up = {
        "half_up": twice >= 0,
        "half_down": twice > 0,
        "half_even": twice > 0 or (twice == 0 and whole % 2 == 1),
        "down": False,
        "up": rest > 0,
    }[mode]
    return whole + up


def _amounts(invoice: Invoice, step: str, mode: str) -> tuple[tuple[Fraction, Fraction], ...]:
    """For each line, the amount and the amount of one unit, in minor units."""
    scale = 10**invoice.decimals
    result = []
    for line in invoice.lines:
        price = line.unit_price * scale
        fixed = line.discount * scale
        gross = line.quantity * price
        percent = line.discount_percent / 100
        amount = gross * (1 - percent) - fixed
        unit = amount / line.quantity
        if step == "line":
            amount = Fraction(round_to_int(amount, mode))
        elif step == "discount":
            amount = Fraction(round_to_int(gross - round_to_int(gross * percent + fixed, mode), mode))
        elif step == "unit":
            amount = line.quantity * round_to_int(price * (1 - percent), mode) - fixed
            unit = amount / line.quantity
        result.append((amount, unit))
    return tuple(result)


def _tax(invoice: Invoice, step: str, mode: str, amounts: tuple[tuple[Fraction, Fraction], ...]) -> int:
    parts: list[Fraction] = []
    by_rate: defaultdict[Fraction, Fraction] = defaultdict(Fraction)
    for line, (amount, unit) in zip(invoice.lines, amounts, strict=True):
        rate = line.tax_rate / 100
        share = rate / (1 + rate) if invoice.prices_include_tax else rate
        by_rate[line.tax_rate] += amount * share
        if step == "unit":
            parts.append(line.quantity * round_to_int(unit * share, mode))
        elif step == "line":
            parts.append(Fraction(round_to_int(amount * share, mode)))
        elif step == "line_tenth":
            parts.append(Fraction(round_to_int(amount * share * 10, mode), 10))
    if step == "rate":
        parts.extend(Fraction(round_to_int(tax, mode)) for tax in by_rate.values())
    elif step == "document":
        parts.extend(by_rate.values())
    return round_to_int(sum(parts, Fraction(0)), mode)


def results(invoice: Invoice, rules: Sequence[Rule]) -> dict[Rule, tuple[int, int, int]]:
    """Net, tax and total in minor units under each rule."""
    amounts_by_rule = {}
    found = {}
    for rule in rules:
        key = (rule.amount_step, rule.amount_mode)
        if key not in amounts_by_rule:
            amounts = _amounts(invoice, *key)
            charged = round_to_int(sum((amount for amount, _ in amounts), Fraction(0)), rule.amount_mode)
            amounts_by_rule[key] = amounts, charged
        amounts, charged = amounts_by_rule[key]
        tax = _tax(invoice, rule.tax_step, rule.tax_mode, amounts)
        if invoice.prices_include_tax:
            found[rule] = charged - tax, tax, charged
        else:
            found[rule] = charged, tax, charged + tax
    return found
