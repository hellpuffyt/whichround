# whichround

Two systems calculate the same invoice and differ by a cent, because each rounds in a different place or
in a different way, and nobody wrote down how. whichround finds the rounding rules that could have
produced the invoices you already have.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/one-rule-fits-dark.png">
  <img src="docs/images/one-rule-fits-light.png" width="760" alt="Terminal output of whichround on four invoices. One of the 216 listed rules fits, and it says that rules outside the list can give the same totals. The rule: tax rounded per line, half up, after each line amount is rounded half up. Below it, the documented products that behave this way, such as Odoo 19 with rounding per line and Adobe Commerce with Row Total.">
</picture>

You give it a few finished invoices: lines, tax rates and the printed totals. It tries 216 rules and
answers one of three things:

- **One rule fits.** It names the rule. That means one of the 216 listed rules. A rule outside the list
  can give the same totals, so check the answer on more invoices.
- **Several fit.** It says that it cannot tell them apart, and suggests the next invoice to make so
  that you can.
- **None fits.** It says so, and shows which rules come closest.

**This is not tax or legal advice.** It shows how totals can be reproduced. It does not say which
rule you are allowed or required to use.

The pictures show real output, drawn by a script. [docs/images](docs/images/README.md) has the commands.
All invoices in this repository are invented.

## Install

You need Python 3.10 or later. There are no other dependencies. The package is not on PyPI.

```sh
git clone https://github.com/hellpuffyt/whichround.git
cd whichround
python3 -m venv .venv
. .venv/bin/activate
pip install .
```

On Windows, use `py` if `python3` is not found, and activate with `.venv\Scripts\activate`.

## A 60-second example

One invoice with three lines at 20% tax, printed tax 1.59. Of the 216 rules, 104 give that figure:

```sh
whichround examples/several.json
```

```text
104 of 216 known rules fit 1 invoice equally well. They cannot be told apart yet.

  Tax rounded per unit or per line: half up, half to even, half down, up
  Tax rounded per unit to half of the smallest coin: half up, half to even,
      half down
  Tax rounded once per tax rate or once per invoice: up
    Line amounts: any of the 8 known ways

Documented behaviour that is still possible:
  UK VAT Notice 700, 17.5.1, nearest penny
  UK VAT Notice 700, 17.5.2, nearest penny
  UK VAT Notice 700, 17.5.2, nearest half penny
  Japan National Tax Agency, invoice Q&A 57
  Odoo 19, round per line
  WooCommerce 11.4.1, prices without tax
  Adobe Commerce, Unit Price
  Adobe Commerce, Row Total
  Adobe Commerce, Total
  OroCommerce, Unit Price and Item
  OroCommerce, Row Total and Item
  Dynamics 365 Finance, Line
  Dynamics 365 Finance, Total
  Frappe, Banker's Rounding (legacy), currency with decimals
  Frappe, Banker's Rounding
  Frappe, Commercial Rounding

To narrow it down, make this invoice in the same system (prices without tax):
  2 x 1.01, tax 20%
  5 x 1.48, tax 20%
Then add the net, tax and total it prints to your file. The rules left would be:
   net   tax  total  rules left
  9.42  1.87  11.29          24
  9.42  1.88  11.30          24
  9.42  1.89  11.31          24
  9.42  1.90  11.32          24
  9.42  1.92  11.34           8
```

Make the suggested invoice in the system you are studying, add what it prints to the file, and run
again. After three such rounds the example is down to one listed rule, as in the picture above:

```sh
whichround examples/one.json
```

```text
One of the 216 listed rules fits 4 invoices.
Other rules, outside this list, can give the same totals.
Check it on more invoices.

  Tax rounded per line: half up
    Line amounts: each line is rounded: half up

Documented behaviour that is still possible:
  UK VAT Notice 700, 17.5.1, nearest penny
  Odoo 19, round per line
  Adobe Commerce, Row Total
  OroCommerce, Row Total and Item
  Dynamics 365 Finance, Line
  Frappe, Banker's Rounding (legacy), currency with decimals
  Frappe, Commercial Rounding
```

And when the invoices contradict every known rule:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/no-rule-fits-dark.png">
  <img src="docs/images/no-rule-fits-light.png" width="760" alt="Terminal output of whichround on three invoices that no known rule reproduces. It says that every invoice fits some rule but no single rule fits them all, lists the 136 closest rules by the invoice that each group misses, and ends with exit code 1.">
</picture>

<details>
<summary>The same as text</summary>

```sh
whichround examples/none.json
```

```text
No known rule fits (216 tried on 3 invoices).
Every invoice fits some rule, but no single rule fits them all.

Closest: 136 rules reproduce 2 of 3 invoices.
All but B-1:
  Tax rounded once per tax rate or once per invoice: half up, half to even,
      half down
    Line amounts: any of the 8 known ways
All but B-2:
  Tax rounded per unit or per unit to half of the smallest coin or per line:
      half up, half to even, half down
    Line amounts: any of the 8 known ways
All but B-3:
  Tax rounded once per tax rate or once per invoice: up
    Line amounts: any of the 8 known ways

The cause can be a rule outside the list, a typing error, or a mix of rules.
```

</details>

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
| 0 | Exactly one of the listed rules fits. Rules outside the list can fit too |
| 1 | No known rule fits |
| 2 | The input or the call is wrong |
| 3 | Several rules fit and cannot be told apart |

If one rule fits, the JSON report has a `note` that says the same about rules outside the list.

The suggested invoice in the JSON report has the same form as the input. Add `printed` and it can go
straight into your file.

## How it works

A rule says where tax is rounded (per unit, line, tax rate or invoice), in which mode (half up, half to
even, half down, down, up), and how line amounts are rounded before that. The tool calculates every
invoice under every rule with exact fractions and keeps the rules that give the printed figures.

[docs/rules.md](docs/rules.md) lists every choice with its source: UK VAT Notice 700, the Japanese tax
agency's invoice Q&A, Peppol BIS Billing, and the documentation or source code of Stripe Tax, Odoo,
WooCommerce, Adobe Commerce, OroCommerce, Dynamics 365, GOBL and Frappe. Each was opened and read; the
list also says what a source leaves open.

"Documented behaviour that is still possible" means that a source agrees with at least one remaining
rule. It does not mean that the invoice came from that product.

### How the next invoice is chosen

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/next-invoice-dark.png">
  <img src="docs/images/next-invoice-light.png" width="760" alt="The suggested next invoice: 2 x 1.01 and 5 x 1.48, tax 20%, prices without tax. A table lists the five possible results. Four of them would leave 24 rules, one would leave 8.">
</picture>

The tool calculates a fixed list of small invoices under all remaining rules and picks the one whose
largest group of equal results is smallest. It looks first at invoices with only the tax rates that
yours have, and with discounts only if yours have them. If nothing there separates the rules, it adds a
discount, then a tax rate, and says so. For example, "per tax rate" and "per invoice" are the same
thing until an invoice has two rates.

It compares only the figures that your invoices print. If they show just the total, two rules count as
separated only if their totals differ. The report names the figures to add. If some invoices print more
figures than others, the figures that all of them print come first, then the figures that any of them
prints.

One figure is not always enough. With tax in the prices, the total never shows how the tax was rounded.
Then the answer says that no invoice was found and names the missing figures, in the JSON report as
`missing_figures`. One of them is enough. Add it to an invoice and run again.

If no invoice in the list separates the rules, the answer is "not found", which is no proof that they
always agree.

If your invoices have more than 8 different tax rates, the search uses the 8 most frequent ones. This
keeps its time bounded. The rules themselves are always checked against all your lines.

## What it does not do

- **Only the listed rules.** A fit means "within this list", also when exactly one rule fits. A system
  with a rule outside the list can print the same totals on your invoices and a different one on the
  next. More invoices make that less likely, but never prove the rule. Rounding line amounts down, cash
  rounding, tax on tax, several taxes on one line and discounts on the whole invoice are not in it.
- **WooCommerce only with whole cents.** It taxes the unrounded line but adds up rounded lines, and
  no rule here combines the two. So its name is offered only if no line, before or after its discount,
  has a fraction of a cent. For other invoices the missing name does not rule WooCommerce out, and its
  true totals may fit no rule, or a different one.
- **Two gaps in UK VAT Notice 700, 17.5.2.** VAT per unit to three decimals of a pound (£0.0024 becomes
  £0.002) is not in the list. For the nearest penny the notice forbids nil without an example of what to
  charge instead, so that entry is not offered when a taxed unit would get nil.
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
- **Size.** At most 1,000 invoices, 1,000 lines each and 20,000 lines in all. This is checked after the whole file
  is read, so a file of several gigabytes can use up the memory.

## Similar projects

The first four start from rules that you already know. tekikaku starts from a finished invoice, as
whichround does, but asks whether it follows the Japanese rules. whichround shares no code with them.

| Project | What it does |
|---|---|
| [invoice-rounding-witness](https://github.com/gbesse/invoice-rounding-witness) | Takes a rounding mode that you declare and explains the gap between tax per line and tax per category |
| [RoundGuard](https://github.com/beibeihk/roundguard) | Takes declared rounding variants and finds the largest gap between them, with an input that shows it, or answers "unknown". A completed maximum is exact on the given grid; whichround only searches. Its input is close in spirit to the suggested invoice here |
| [receipt-rounding-reconciliation](https://github.com/netcodermike/receipt-rounding-reconciliation) | Compares tax per line with tax per receipt under a chosen mode |
| [invoice-rounding-ledger](https://github.com/nripankadas07/invoice-rounding-ledger) | Compares tax per line with tax per rate and allocates the difference to the lines |
| [tekikaku](https://github.com/Thomasbonh/tekikaku) | Checks a Japanese invoice, from text or PDF, for its six required particulars. It tells whether the tax fits one rounding per rate, down, up or half up, and if not, names rounding per line as the probable cause. It also checks registration numbers and dates, which whichround does not. whichround compares more rules, for any tax rate and over several invoices, and suggests the next one |

## Tests

- The totals come from a second calculation in [tests/oracle.py](tests/oracle.py), which shares no code
  with the tool and uses `decimal` where the tool uses fractions. All 216 rules agree with it on 900
  random invoices.
- For every rule, invoices printed by the second calculation keep the true rule among the candidates.
- For each of the 23,220 pairs of rules, with and without tax in the prices, the suggested invoice gives
  two different results in the second calculation too. This was done for a currency with two decimals and
  invoices that print net, tax and total.
- Starting from one invoice and following the suggestions ends at the true rule for all 216 rules, if the
  invoices print net, tax and total. It took 6 invoices in the median and 8 at most, the first one included.
- With only one printed figure, every suggestion leaves fewer rules, until one is left or the report names
  the missing figures. This was done for eight of the rules in four cases.
- Any order of lines and invoices gives the same report.
- Worked examples printed in the sources give the documented rule.

Both calculations have the same author, so they can share a misreading of a source.

## More

[Engineering journal](docs/ENGINEERING_JOURNAL.md) · [Contributing](CONTRIBUTING.md) ·
[Code of conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

## Licence

[MIT](LICENSE)
