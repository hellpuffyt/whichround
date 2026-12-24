"""Reads invoices from JSON without ever creating a binary float."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

NUMBER = re.compile(r"[0-9]{1,12}(\.[0-9]{1,8})?")
FIGURES = ("net", "tax", "total")
MAX_INVOICES = 1000
MAX_LINES = 1000
MAX_ALL_LINES = 20000


class InputError(ValueError):
    """The input cannot be used. The message says where and why."""


@dataclass(frozen=True, order=True)
class Line:
    quantity: Fraction
    unit_price: Fraction
    discount_percent: Fraction
    discount: Fraction
    tax_rate: Fraction


@dataclass(frozen=True)
class Invoice:
    lines: tuple[Line, ...]
    prices_include_tax: bool
    decimals: int


@dataclass(frozen=True)
class Printed:
    """Printed totals in minor units. None means that the invoice does not show the figure."""

    net: int | None = None
    tax: int | None = None
    total: int | None = None

    def matches(self, totals: tuple[int, int, int]) -> bool:
        return all(p is None or p == t for p, t in zip((self.net, self.tax, self.total), totals, strict=True))

    def figures(self) -> set[str]:
        return {name for name in FIGURES if getattr(self, name) is not None}


@dataclass(frozen=True)
class Observation:
    id: str
    invoice: Invoice
    printed: Printed


def _fail_constant(name: str) -> None:
    raise InputError(f"{name} is not a number that an invoice can contain")


def _unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InputError("an object contains the same key twice")
    return result


def _object(value: Any, where: str, required: set[str], optional: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InputError(f"{where}: expected an object")
    if missing := required - value.keys():
        raise InputError(f"{where}: missing {', '.join(sorted(missing))}")
    if unknown := value.keys() - required - optional:
        raise InputError(f"{where}: unknown key {', '.join(sorted(unknown))}")
    return value


def _number(value: Any, where: str) -> Fraction:
    if not isinstance(value, str) or not NUMBER.fullmatch(value):
        raise InputError(
            f"{where}: expected a plain number such as 12.50 that is not negative, "
            "with at most 12 digits before and 8 after the point"
        )
    return Fraction(value)


def _list(value: Any, where: str, limit: int) -> list[Any]:
    if not isinstance(value, list) or not 1 <= len(value) <= limit:
        raise InputError(f"{where}: expected a list with 1 to {limit} entries")
    return value


def _line(value: Any, where: str) -> Line:
    data = _object(value, where, {"quantity", "unit_price", "tax_rate"}, {"discount_percent", "discount"})
    numbers = {key: _number(item, f"{where}.{key}") for key, item in data.items()}
    line = Line(
        numbers["quantity"],
        numbers["unit_price"],
        numbers.get("discount_percent", Fraction(0)),
        numbers.get("discount", Fraction(0)),
        numbers["tax_rate"],
    )
    if line.quantity == 0:
        raise InputError(f"{where}.quantity: must be above zero")
    if line.discount_percent > 100 or line.tax_rate > 100:
        raise InputError(f"{where}: a percentage is above 100")
    if line.quantity * line.unit_price * (100 - line.discount_percent) / 100 < line.discount:
        raise InputError(f"{where}: the discount is larger than the line")
    return line


def _printed(value: Any, where: str, decimals: int) -> Printed:
    data = _object(value, where, set(), set(FIGURES))
    if not data:
        raise InputError(f"{where}: give at least one of net, tax, total")
    minor = {}
    for key, item in data.items():
        amount = _number(item, f"{where}.{key}") * 10**decimals
        if amount.denominator != 1:
            raise InputError(f"{where}.{key}: has more than {decimals} decimals (see currency_decimals)")
        minor[key] = amount.numerator
    return Printed(**minor)


def parse(text: str) -> list[Observation]:
    try:
        # Every number stays the text that was written, so no digit is lost.
        data = json.loads(
            text,
            parse_float=str,
            parse_int=str,
            parse_constant=_fail_constant,
            object_pairs_hook=_unique_keys,
        )
    except (json.JSONDecodeError, RecursionError) as error:
        raise InputError(f"not valid JSON: {error}") from error
    data = _object(data, "input", {"invoices"}, {"currency_decimals"})
    decimals = data.get("currency_decimals", "2")
    if decimals not in ("0", "1", "2", "3", "4"):
        raise InputError("currency_decimals: expected 0 to 4")
    decimals = int(decimals)
    observations = []
    for number, value in enumerate(_list(data["invoices"], "invoices", MAX_INVOICES), 1):
        where = f"invoice {number}"
        item = _object(value, where, {"lines", "printed", "prices_include_tax"}, {"id"})
        name = item.get("id", str(number))
        if not isinstance(name, str) or not name.isprintable() or not 1 <= len(name) <= 100:
            raise InputError(f"{where}.id: expected 1 to 100 printable characters")
        if not isinstance(item["prices_include_tax"], bool):
            raise InputError(f"{where}.prices_include_tax: expected true or false")
        lines = _list(item["lines"], f"{where}.lines", MAX_LINES)
        parsed = tuple(_line(line, f"{where}.lines[{index}]") for index, line in enumerate(lines))
        invoice = Invoice(parsed, item["prices_include_tax"], decimals)
        observations.append(
            Observation(name, invoice, _printed(item["printed"], f"{where}.printed", decimals))
        )
    if sum(len(o.invoice.lines) for o in observations) > MAX_ALL_LINES:
        raise InputError(f"more than {MAX_ALL_LINES} lines in all")
    if len({o.id for o in observations}) != len(observations):
        raise InputError("two invoices have the same id")
    return sorted(observations, key=lambda o: o.id)
