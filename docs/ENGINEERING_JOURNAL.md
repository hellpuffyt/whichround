# Engineering journal

Decisions, rejected approaches, mistakes and evidence for version 0.1.0, December 2026.

## 1. Is there room for this tool?

The search was repeated on 23 December 2026, the day the work started: GitHub repositories (about ten
queries such as "invoice rounding", "tax rounding" and "rounding policy inference"), the full list of PyPI
names, and web search.

| Project | What was read | Difference |
|---|---|---|
| [invoice-rounding-witness](https://github.com/gbesse/invoice-rounding-witness) | README, `core.py` | The user declares the mode. It compares tax per line with tax per category and takes no printed totals |
| [RoundGuard](https://github.com/beibeihk/roundguard) | README, source code | The user declares the variants. It finds the largest gap on a grid and returns an input that attains it, or answers "unknown" |
| [receipt-rounding-reconciliation](https://github.com/netcodermike/receipt-rounding-reconciliation) | README, list of functions | Compares per line with per receipt under a chosen mode |
| [invoice-rounding-ledger](https://github.com/nripankadas07/invoice-rounding-ledger) | README, list of functions | Compares scopes and allocates the difference |

A review later pointed to [tekikaku](https://github.com/Thomasbonh/tekikaku) (README and `lib/tax.ts`
read), which this search had missed. It takes a finished Japanese invoice and tests its tax against one
rounding per rate, in three modes.

None of them searches a wider list of rules for the ones that fit several invoices. "None found" is a
statement about these searches, not about the world.

**The name.** The working name was too close to the first project. `whichround` returned nothing on PyPI,
npm, crates.io, in GitHub repository names and as a GitHub user, and has no address under .com, .dev, .io
or .org. GitHub code search finds a file called `whichRound.js` in an unrelated sports site. Web search
finds no product.

## 2. Which rules, and what counts as a source

Every choice in the list had to come from a page or file that was opened. This changed the list in both
directions:

- **WooCommerce.** The first note, from memory, was "exact halves go down when prices include tax". The
  files of 11.4.1, the current release, confirm it, and send halves up when prices are entered without tax.
  A first draft listed "11.5 and later", read from the main branch. That version does not exist yet, so it
  was removed.
- **HMRC** describes a method not planned at all: tax per line rounded down to a tenth of a penny, then the
  total to a penny. It became the step `line_tenth`, only with `down`, because nothing else is documented.
  It also allows the nearest 0.5 pence per line or per unit: `line_half` and `unit_half`.
- **Peppol, HMRC and Adobe** do not say what happens to an exact half, or which mode applies. The list says
  "not settled" instead of filling the gap.
- **Oracle's** page with rounding examples could not be read (the server returned an empty shell), so it is
  not cited.
- **Rounding line amounts down** is probably in use somewhere. No source was read, so it is not in the list.

The list is a product of choices: 27 ways to round tax times 8 ways to round amounts. Not every product
has a source of its own. The report therefore separates "rules that fit" from "documented behaviour that
is still possible".

HMRC's rounding per unit to a tenth of a penny (17.5.2), GOBL's two extra decimals, and Dynamics 365's
"tax code combinations" were read and left out.

## 3. Decisions

| Question | Decision |
|---|---|
| Decimals or fractions | Fractions. Taking 21% tax out of a price divides by 1.21, which has no exact decimal |
| JSON numbers | The parser hands over the text of each number, so `0.1` never becomes a binary float |
| A rule for "calculates with binary floats" | Rejected. It would put floats in a tool that promises exactness, and there is no single float behaviour to model. It is a stated limit |
| Negative amounts | Refused. Below zero, "half up" can mean away from zero or towards plus infinity |
| Printed line totals | Not read. A system can print a rounded line and calculate with the unrounded one |
| Exit code when several rules fit | 3, not 0. A script must not mistake "cannot tell" for an answer |
| Unknown keys in the input | Refused. A misspelt `discount_percent` would otherwise change the answer silently |

## 4. The suggested invoice

The first grid of small invoices gave only 110 different series of results for the 168 rules of that time. The grid was at fault, not the
rules: discount and price were picked with the same counter, so a 10% discount met only even prices, and
invoices with several lines never had the same rate twice. The second fault made "per line" look the same
as "per tax rate". With the pairing shifted, every rule has its own series of results.

A fixed list was chosen over random search, so that the same input gives the same suggestion on every
machine.

The list is searched in levels. A suggestion is only useful if the user can issue it, so the first level
uses the tax rates already seen and no discount unless one was seen. This matters because some rules
really are the same within a level: with 20% tax and prices in whole cents, the tax on a line never ends
on an exact half cent, so half up and half to even cannot differ per line.

## 5. Evidence

A test that lets the tool print the invoices and then recognise them proves little. All printed totals in
the tests come from `tests/oracle.py`. It uses `decimal` and the rounding modes of the standard library.
A decimal quotient such as 1/3 is cut off somewhere, and a sum of such quotients could land next to a
half instead of on it. So it collects everything over one denominator and divides once.

Ten faults were put into copies of the first version, one at a time. The unchanged copy passed.

| Fault | Noticed |
|---|---|
| Half up behaves as half down | yes |
| Half to even goes to odd | yes |
| Up also raises whole amounts | yes |
| Tax inside a price is calculated as if it were outside | yes |
| Tenth of a coin becomes a hundredth when the sum is scaled back | yes |
| Fixed discount is not rounded together with the percentage | yes |
| A rule that misses one invoice still counts as fitting | yes |
| Price and discount use one counter again | yes |
| Lines never share a rate when several rates are known | not at first; a test was added, then yes |
| Lines are not sorted when read | no, because sorting changed nothing. The sorting was removed |

Runs of the 286 tests that existed before the second review below, on the development machine (macOS,
Apple silicon, at low priority beside other work, so the times say little). Each run was split into four
parts: every pair of rules, following the suggestions, the other tests of the search, and the tests of
the rules and the command line.

```text
Python 3.10: 2 passed in 44.49s, 2 passed in 53.21s, 225 passed in 142.94s, 57 passed in 55.16s
Python 3.12: 2 passed in 27.55s, 2 passed in 27.66s, 225 passed in 70.47s, 57 passed in 30.32s
Python 3.14: 2 passed in 28.68s, 2 passed in 29.69s, 225 passed in 95.76s, 57 passed in 32.23s
```

The workflow file for GitHub Actions has not run yet. Linux and Windows are untested until it does.

## 6. What a review changed

A separate review compared the list with the sources again. The arithmetic
held. These points about the sources did not, and were fixed, each with a test:

| Found | Change |
|---|---|
| WooCommerce 11.5 was listed but is not released | Two entries for 11.4.1: prices without tax and with tax |
| The default of Odoo 19, `round_globally`, was missing | Added, with two examples from the comments in its source as tests |
| HMRC's nearest 0.5 pence was missing, and 17.5.2 was offered for a tax of nil, which it forbids | Two steps added (168 rules became 216); 17.5.2 is dropped when a taxed unit is rounded to nil |
| Frappe's default, "Banker's Rounding (legacy)", was missing | Added. In its code, halves go up with decimals and to even without |
| The time of the search grew with the number of tax rates | At most 8 rates, the most frequent, are used for the suggestion |
| The Japanese text was read as a list of three modes | It names three examples and allows any method |

Refusing files with many rates was considered for the fifth point. It was rejected, because the rules can
still be checked for such a file; only the suggestion is expensive.

Ten faults were put into copies of the changed code, one at a time. Nine were noticed at once. A final
total of half pennies that was not rounded down was noticed by the second calculation only, so a line was
added to the test of the half pennies.

### A second review

Each point was reproduced before anything was changed.

| Found | Change |
|---|---|
| WooCommerce 11.4.1 was offered for totals that it cannot print. It taxes the unrounded line but adds up rounded lines: 1.215 and 0.496 at 19% give net 1.72 and tax 0.32, not 0.33 | Its two entries are offered only if every line is a whole number of cents before and after its discount. The step for amounts is now filled in |
| Rounding per unit to three decimals of a pound (17.5.2) was left out, and only this journal said so | Said in the list of rules and in the README |
| 17.5.2 forbids nil, but its example covers only the half penny | Said in the same places. No rule was made up for the penny |
| A closed standard output ended in a traceback, and `--rules` ended with 0 | A plain message and exit code 2, also for a closed standard input |
| tekikaku was missing from the similar projects | Added |
| A reader that leaves early, as in a pipe to `head`, could cause a traceback | Nothing is printed about it, and the exit code is that of the answer. Otherwise it would depend on which program is faster |

A new step for WooCommerce was considered and rejected. With tax in the prices it needs a second one: net
and tax are taken from the unrounded line and rounded apart, so 1.215 with 19% inside is charged as 1.21,
where every rule here charges 1.22. For whole cents nothing is lost: net and tax then always add up to the
line. A short calculation written from the WooCommerce source (`woocommerce_totals` in `tests/oracle.py`)
prints 400 random invoices, and the name must appear exactly for those with whole lines.

The first example lost the name WooCommerce, because one of its discounted lines is 4.675.

### A third review

A separate review of the finished version. Its own calculation, in integers, agreed with all 216 rules on
4,000 random invoices. The suggestions, the example and the output errors below were reproduced. The other
two points were read in the code, not run.

| Found | Change |
|---|---|
| The suggested invoice was chosen by net, tax and total, even if the invoices print only one of them. With only the total and tax in the prices, all six promised results had the total 12.84, and the same invoice was suggested again for ever | Only the printed figures count. If no invoice separates the rules by them, the report names the missing figures |
| "One known rule fits" sounded certain. The four invoices of the first example are also what `woocommerce_totals` prints, which is not one of the 216 rules. A fifth, 1 x 1.01 less 15% at 25% tax, gives 0.86, 0.21 and 1.07, and then no listed rule fits | The report, the JSON and the README say that one of the listed rules fits, that others can too, and to check more invoices |
| An output that cannot be written ended in a traceback and exit code 120. `--help` into a pipe that closes early printed a message and ended with 120 too | One line and exit code 2 for the first, silence and 0 for the second |
| Two choices were only in the code: tax per unit starts from the unrounded amount, and the sum of the amounts is rounded in the mode for amounts | Said in the list of rules |
| Limits on size are checked after the file is read | Said in the README. A limit in bytes was not added: it could refuse a valid file |

If some invoices print more figures than others, the figures common to all come first. Taking every figure
that any invoice prints would bring the endless loop back for a file that starts with one complete invoice
and goes on with totals only. The other figures are used when the common ones are not enough.

The full suite after these changes, one run for each version on the same busy machine:

```text
Python 3.10: 306 passed in 990.44s (0:16:30)
Python 3.12: 306 passed in 613.77s (0:10:13)
Python 3.14: 306 passed in 129.67s (0:02:09)
```

The first run on 3.10 took 388.55s and the first on 3.12 153.33s. Both had 2 failures out of 306: the test
for pairs was given two printed figures and expected three. The test was corrected, not the program.

## 7. What is not proven

- Both calculations were written by the same author from the same notes.
- No invoice from a real installation of any named product was used. The link between a product and a rule
  rests on its documentation or source code.
- For ties between two half pennies, and for the final total after 17.5.2, the notice gives no rule of its
  own. The list has all three "nearest" modes and rounds the total down, as 17.5 allows.
- WooCommerce was read and calculated by hand, not run. Coupons, fees, shipping and several taxes on one
  line were not covered.
- Odoo's rounding was read in the source for one tax per line and one currency.
- Nobody outside the project has used the tool yet.
