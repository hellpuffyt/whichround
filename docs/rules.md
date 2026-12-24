# Rules and sources

Written by `whichround --rules`. A test compares this file with the program.

A rule is one choice from each table below: 216 rules in all. Each choice has a source. Not every combination has one, and an answer does not mean that someone documented it.

## Where tax is rounded

| Name | Meaning |
|---|---|
| `unit` | per unit |
| `unit_half` | per unit to half of the smallest coin |
| `line` | per line |
| `line_half` | per line to half of the smallest coin |
| `line_tenth` | per line to a tenth of the smallest coin |
| `rate` | once per tax rate |
| `document` | once per invoice |

The sum is rounded once more at the end, which matters for quantities such as 0.5. `line_tenth` exists only with `down`, and the two `half` steps only with the three modes to the nearest. After these three the sum is rounded down, as UK VAT Notice 700 describes. `unit_half` never rounds the tax of a taxed unit to nil.

Tax per unit starts from the amount of the line after its discount, divided by the quantity. That amount is not rounded first, even if the rule rounds line amounts. Only `unit` in the table for amounts changes it, because it rounds the price itself.

Two gaps in paragraph 17.5.2 of that notice, on VAT per unit:

- It also allows three decimals of a pound: 0.0024 pounds become 0.002. No rule here does that.
- It forbids nil when rounding to the nearest penny, but its only example, 0.0024 to 0.005 pounds, is for the half penny. `unit` has no such floor. If it rounds the tax of a taxed unit to nil, the entry for the nearest penny is not offered.

## How line amounts are rounded

| Name | Meaning |
|---|---|
| `exact` | not rounded before the invoice total |
| `line` | each line is rounded |
| `discount` | the discount is rounded, then each line |
| `unit` | the unit price after a percentage discount is rounded |

`discount` follows the Peppol limit of two decimals for both the allowance and the line; the order of the two roundings is this project's reading. For `unit`, the source rounds the unit price; taking a percentage discount off first is also a reading. The sum is rounded once more at the end, in the mode for amounts, also for `exact`. That mode can differ from the mode for tax. It is one of `half_up`, `half_even`.

## Modes

| Name | Meaning |
|---|---|
| `half_up` | half up |
| `half_even` | half to even |
| `half_down` | half down |
| `down` | down |
| `up` | up |

## Sources

Each page or file was opened and read on 23 December 2026. Products change; check the link. The last four columns show what the text settles.

| Source | What it says | Tax step | Tax mode | Amount step | Amount mode |
|---|---|---|---|---|---|
| [UK VAT Notice 700, 17.5](https://www.gov.uk/guidance/vat-guide-notice-700) | An invoice trader may round the total VAT on an invoice down to a whole penny. | `document` | `down` | not settled | not settled |
| [UK VAT Notice 700, 17.5.1, tenth of a penny](https://www.gov.uk/guidance/vat-guide-notice-700) | VAT per line is rounded down to 0.1 pence; the final total may be rounded down to a penny. | `line_tenth` | `down` | not settled | not settled |
| [UK VAT Notice 700, 17.5.1, nearest penny](https://www.gov.uk/guidance/vat-guide-notice-700) | VAT per line is rounded to the nearest penny. The text does not settle exact halves. | `line` | `half_up`, `half_even`, `half_down` | not settled | not settled |
| [UK VAT Notice 700, 17.5.1, nearest half penny](https://www.gov.uk/guidance/vat-guide-notice-700) | VAT per line is rounded to the nearest 0.5 pence; the final total may be rounded down to a penny. The text does not settle exact halves. | `line_half` | `half_up`, `half_even`, `half_down` | not settled | not settled |
| [UK VAT Notice 700, 17.5.2, nearest penny](https://www.gov.uk/guidance/vat-guide-notice-700) | VAT per unit is rounded to the nearest penny, but never to nil on a taxed unit. The text does not settle exact halves, nor what to charge instead of nil. | `unit` | `half_up`, `half_even`, `half_down` | not settled | not settled |
| [UK VAT Notice 700, 17.5.2, nearest half penny](https://www.gov.uk/guidance/vat-guide-notice-700) | VAT per unit is rounded to the nearest 0.5 pence, but never to nil: 0.24 pence becomes 0.5 pence. The text does not settle exact halves. | `unit_half` | `half_up`, `half_even`, `half_down` | not settled | not settled |
| [Japan National Tax Agency, invoice Q&A 57](https://www.nta.go.jp/taxes/shiraberu/zeimokubetsu/shohi/keigenzeiritsu/pdf/qa/57.pdf) | One rounding per tax rate per invoice. The issuer may choose any method; the text names up, down and half up as examples. Rounding per item is not accepted. | `rate` | `half_up`, `half_even`, `half_down`, `down`, `up` | not settled | not settled |
| [Peppol BIS Billing 3.0](https://docs.peppol.eu/poacc/billing/3.0/bis/) | Line allowance and line net amounts have two decimals; tax per category and rate is rounded to two decimals (BR-CO-17). The text read does not settle exact halves. | `rate` | `half_up`, `half_even`, `half_down` | `line`, `discount` | not settled |
| [Stripe Tax](https://docs.stripe.com/tax/calculating) | Amounts with the same rate are taxed together, then rounded half up. | `rate` | `half_up` | not settled | not settled |
| [Odoo 19, round per tax (default)](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_tax.py) | Unrounded amounts are added up per tax, then rounded once, half up by default. This method, `round_globally`, is the [default setting](https://github.com/odoo/odoo/blob/19.0/addons/account/models/company.py). | `rate` | `half_up` | `exact` | `half_up` |
| [Odoo 19, round per line](https://github.com/odoo/odoo/blob/19.0/addons/account/models/account_tax.py) | The line amount and its tax are each rounded, half up by default. | `line` | `half_up` | `line` | `half_up` |
| [WooCommerce 11.4.1, prices without tax](https://github.com/woocommerce/woocommerce/blob/11.4.1/plugins/woocommerce/includes/class-woocommerce.php) | Tax is rounded [per line](https://github.com/woocommerce/woocommerce/blob/11.4.1/plugins/woocommerce/includes/traits/trait-wc-item-totals.php), unless rounding at subtotal level is switched on. Exact halves go up when prices are entered without tax. The tax comes from [the unrounded line](https://github.com/woocommerce/woocommerce/blob/11.4.1/plugins/woocommerce/includes/class-wc-cart-totals.php), while rounded lines are added up; no rule here combines the two. So this entry is offered only if no line, before or after its discount, has a fraction of the smallest coin. | `line` | `half_up` | `line` | `half_up` |
| [WooCommerce 11.4.1, prices with tax](https://github.com/woocommerce/woocommerce/blob/11.4.1/plugins/woocommerce/includes/class-woocommerce.php) | The same, with the same limit, but exact halves of tax go down when prices are entered with tax. | `line` | `half_down` | `line` | `half_up` |
| [Adobe Commerce, Unit Price](https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/site-store/taxes/taxes) | Tax is rounded for each item and then added. The mode is not stated. | `unit` | not settled | not settled | not settled |
| [Adobe Commerce, Row Total](https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/site-store/taxes/taxes) | Tax is rounded for each line and then added. The mode is not stated. | `line` | not settled | not settled | not settled |
| [Adobe Commerce, Total](https://experienceleague.adobe.com/en/docs/commerce-admin/stores-sales/site-store/taxes/taxes) | Unrounded tax is added up and rounded once for the order. The mode is not stated. | `document` | not settled | not settled | not settled |
| [OroCommerce, Unit Price and Item](https://doc.oroinc.com/user/back-office/system/configuration/commerce/taxation/tax-calculation/) | The unit price is rounded, then the tax of each line. | `line` | `half_up` | `unit` | `half_up` |
| [OroCommerce, Unit Price and Total](https://doc.oroinc.com/user/back-office/system/configuration/commerce/taxation/tax-calculation/) | The unit price is rounded, then the tax once at the end. | `document` | `half_up` | `unit` | `half_up` |
| [OroCommerce, Row Total and Item](https://doc.oroinc.com/user/back-office/system/configuration/commerce/taxation/tax-calculation/) | The line is rounded, then the tax of each line. | `line` | `half_up` | `line` | `half_up` |
| [OroCommerce, Row Total and Total](https://doc.oroinc.com/user/back-office/system/configuration/commerce/taxation/tax-calculation/) | The line is rounded, then the tax once at the end. | `document` | `half_up` | `line` | `half_up` |
| [Dynamics 365 Finance, Line](https://learn.microsoft.com/en-us/dynamics365/finance/localizations/global/tax-calculation-rounding-rules) | Tax is rounded per line. The method is Normal (half up in the example), Downward or Rounding-up. | `line` | `half_up`, `down`, `up` | not settled | not settled |
| [Dynamics 365 Finance, Total](https://learn.microsoft.com/en-us/dynamics365/finance/localizations/global/tax-calculation-rounding-rules) | Tax is calculated across all lines of a document for each tax code, with the same three methods. | `rate` | `half_up`, `down`, `up` | not settled | not settled |
| [GOBL, currency rounding](https://docs.gobl.org/overview/rounding) | Lines are rounded to the currency; tax is calculated on the total per rate. Halves go up. | `rate` | `half_up` | `line`, `discount` | `half_up` |
| [Frappe, Banker's Rounding (legacy), currency with decimals](https://github.com/frappe/frappe/blob/develop/frappe/utils/data.py) | The [default setting](https://github.com/frappe/frappe/blob/develop/frappe/core/doctype/system_settings/system_settings.json). Despite its name, it sends halves up when the result has decimals. | not settled | `half_up` | not settled | `half_up` |
| [Frappe, Banker's Rounding (legacy), currency without decimals](https://github.com/frappe/frappe/blob/develop/frappe/utils/data.py) | The [default setting](https://github.com/frappe/frappe/blob/develop/frappe/core/doctype/system_settings/system_settings.json). It sends halves to even when the result has no decimals. | not settled | `half_even` | not settled | `half_even` |
| [Frappe, Banker's Rounding](https://github.com/frappe/frappe/blob/develop/frappe/utils/data.py) | The rounding method is one setting for the whole system; this one sends halves to even. | not settled | `half_even` | not settled | `half_even` |
| [Frappe, Commercial Rounding](https://github.com/frappe/frappe/blob/develop/frappe/utils/data.py) | The rounding method is one setting for the whole system; this one sends halves away from zero. | not settled | `half_up` | not settled | `half_up` |
