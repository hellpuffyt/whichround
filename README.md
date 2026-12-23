# whichround

Finds which rounding rules could have produced the invoices you already have.

Two systems calculate the same invoice and differ by a cent, because each rounds in a different place
or in a different way, and nobody wrote down how. You give whichround a few finished invoices: lines,
tax rates and the printed totals. It tries 168 rules and answers one of three things:

- **One rule fits.** It names the rule.
- **Several fit.** It says that it cannot tell them apart, and suggests the next invoice to make so
  that you can.
- **None fits.** It says so, and shows which rules come closest.

**This is not tax or legal advice.** It shows how totals can be reproduced. It does not say which
rule you are allowed or required to use.

Two earlier projects work on the same problem from the other side, starting from rules you already know:

- [invoice-rounding-witness](https://github.com/gbesse/invoice-rounding-witness) takes a rounding mode
  that you declare and explains the gap between tax per line and tax per category.
- [RoundGuard](https://github.com/beibeihk/roundguard) takes declared rounding variants and finds the
  largest gap between them, with an input that shows it. That input is close in spirit to the
  suggested invoice here. RoundGuard backs its maximum with proofs; whichround only searches.

whichround starts from the finished invoices and looks for the rules. It shares no code with either.

## Install

You need Python 3.10 or later. There are no other dependencies. The package is not on PyPI.

```sh
git clone https://github.com/hellpuffyt/whichround.git
cd whichround
python3 -m venv .venv
. .venv/bin/activate
pip install .
```

On Windows, activate with `.venv\Scripts\activate`.

## Quick start

One invoice with three lines at 20% tax, printed tax 1.59. Eighty of the 168 rules give that figure:

```sh
whichround examples/several.json
```

```text
80 of 168 known rules fit 1 invoice equally well. They cannot be told apart yet.

  Tax rounded per unit or per line: half up, half to even, half down, up
  Tax rounded once per tax rate or once per invoice: up
    Line amounts: any of the 8 known ways

Documented behaviour that is still possible:
  UK VAT Notice 700, 17.5.1, nearest penny
  UK VAT Notice 700, 17.5.2, nearest penny
  Japan National Tax Agency, invoice Q&A 57
  Odoo 19, round per line
  WooCommerce 11.5 and later, default
  Adobe Commerce, Unit Price
  Adobe Commerce, Row Total
  Adobe Commerce, Total
  OroCommerce, Unit Price and Item
  OroCommerce, Row Total and Item
  Dynamics 365 Finance, Line
  Dynamics 365 Finance, Total
  Frappe, Banker's Rounding
  Frappe, Commercial Rounding

To narrow it down, make this invoice in the same system (prices without tax):
  1 x 1.00, tax 20%
  2 x 1.11, tax 20%
  3 x 1.22, tax 20%
Then add what it prints to your file. The rules left would be:
   net   tax  total  rules left
  6.88  1.36   8.24          24
  6.88  1.37   8.25          24
  6.88  1.38   8.26          16
  6.88  1.39   8.27           8
  6.88  1.41   8.29           8
```

Make the suggested invoice in the system you are studying, add what it prints to the file, and run
again. After three such rounds the example is settled:

```sh
whichround examples/one.json
```

```text
One known rule fits 4 invoices (168 tried).

  Tax rounded per line: half up
    Line amounts: each line is rounded: half up

Documented behaviour that is still possible:
  UK VAT Notice 700, 17.5.1, nearest penny
  Odoo 19, round per line
  WooCommerce 11.5 and later, default
  Adobe Commerce, Row Total
  OroCommerce, Row Total and Item
  Dynamics 365 Finance, Line
  Frappe, Commercial Rounding
```

And when the invoices contradict every known rule:

```sh
whichround examples/none.json
```

```text
No known rule fits (168 tried on 3 invoices).
Every invoice fits some rule, but no single rule fits them all.

Closest: 112 rules reproduce 2 of 3 invoices.
All but B-1:
  Tax rounded once per tax rate or once per invoice: half up, half to even, half down
    Line amounts: any of the 8 known ways
All but B-2:
  Tax rounded per unit or per line: half up, half to even, half down
    Line amounts: any of the 8 known ways
All but B-3:
  Tax rounded once per tax rate or once per invoice: up
    Line amounts: any of the 8 known ways

The cause can be a rule outside the list, a typing error, or a mix of rules.
```

All invoices in this repository are invented.

## Input

```json
{
  "currency_decimals": 2,
  "invoices": [
    {
      "id": "A-1",
      "prices_include_tax": false,
      "lines": [
        { "quantity": 3, "unit_price": 1.15, "discount_percent": 10, "tax_rate": 20 }
      ],
      "printed": { "net": 3.11, "tax": 0.62, "total": 3.73 }
    }
  ]
}
```

| Key | Meaning |
|---|---|
| `currency_decimals` | Decimals of the currency, 0 to 4. Default 2 |
| `id` | Optional name for the report. Default: the position in the file |
| `prices_include_tax` | Whether `unit_price` contains the tax. The tool does not guess this |
| `quantity`, `unit_price`, `tax_rate` | Required for each line. The rate is a percentage |
| `discount_percent`, `discount` | Optional: a percentage, and an amount for the whole line |
| `printed` | At least one of `net`, `tax`, `total`, for the whole invoice |

Numbers may be JSON numbers or strings. They are read as text and calculated as exact fractions, never
as binary floats. Unknown keys are refused, so that a typing error cannot change the answer.

## Options and exit codes

| Call | Purpose |
|---|---|
| `whichround FILE` | Report as text. `-` reads standard input |
| `whichround FILE --json` | The same as JSON: `status`, `candidates`, `consistent_sources`, `suggestion` or `no_fit` |
| `whichround --rules` | The known rules and their sources |

| Exit code | Meaning |
|---|---|
| 0 | Exactly one known rule fits |
| 1 | No known rule fits |
| 2 | The input or the call is wrong |
| 3 | Several rules fit and cannot be told apart |

The suggested invoice in the JSON report has the same form as the input. Add `printed` and it can go
straight into your file.

## The rules

A rule says where tax is rounded (per unit, line, tax rate or invoice), in which mode (half up, half to
even, half down, down, up), and how line amounts are rounded before that.
[docs/rules.md](docs/rules.md) lists every choice with its source: UK VAT Notice 700, the Japanese tax
agency's invoice Q&A, Peppol BIS Billing, and the documentation or source code of Stripe Tax, Odoo,
WooCommerce, Adobe Commerce, OroCommerce, Dynamics 365, GOBL and Frappe. Each was opened and read; the list also
says what a source leaves open.

"Documented behaviour that is still possible" means that a source agrees with at least one remaining
rule. It does not mean that the invoice came from that product.

## How the next invoice is chosen

The tool calculates a fixed list of small invoices under all remaining rules and picks the one whose
largest group of equal results is smallest. It looks first at invoices with only the tax rates that
yours have, and with discounts only if yours have them. If nothing there separates the rules, it adds a
discount, then a tax rate, and says so. For example, "per tax rate" and "per invoice" are the same
thing until an invoice has two rates.

If no invoice in the list separates the rules, the answer is "not found", which is no proof that they
always agree.

## What is tested

- The totals come from a second calculation in [tests/oracle.py](tests/oracle.py), which shares no code
  with the tool and uses `decimal` where the tool uses fractions. All 168 rules agree with it on 900
  random invoices.
- For every rule, invoices printed by the second calculation keep the true rule among the candidates.
- For each of the 14,028 pairs of rules, with and without tax in the prices, the suggested invoice gives
  two different results in the second calculation too. This was done for a currency with two decimals.
- Starting from one invoice and following the suggestions ends at the true rule for all 168 rules. It
  took 6 invoices in the median and 8 at most, the first one included.
- Any order of lines and invoices gives the same report.
- Worked examples printed in the sources give the documented rule.

Both calculations have the same author, so they can share a misreading of a source.

## Limits

- **Only the listed rules.** A fit means "within this list". Rounding line amounts down, cash
  rounding, tax on tax, several taxes on one line and discounts on the whole invoice are not in it.
- **Exact decimals.** Some of the products named here calculate with binary floats. Near an exact half
  cent they can print a figure that differs from their own rule. Then the tool may drop the true rule
  or report that none fits.
- **One rule for all invoices in a file.** If a setting changed between two invoices, the answer is
  "none fits".
- **Net plus tax must equal the total.** A system that rounds the three separately is not covered.
- **No negative numbers.** Credit notes and returns are refused, because modes such as "half up" mean
  different things below zero.
- **Only invoice totals are read.** Printed line totals are not used, since a rounded line on paper
  does not show that the system calculated with it.
- **Intermediate precision** such as the four decimals of GOBL's `precise` model counts as exact.
- **You make the suggested invoice.** If your system cannot issue it, the tool offers no second choice.

At most 1,000 invoices, 1,000 lines each and 20,000 lines in all.

## More

[Engineering journal](docs/ENGINEERING_JOURNAL.md) · [Contributing](CONTRIBUTING.md) ·
[Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [MIT licence](LICENSE)
