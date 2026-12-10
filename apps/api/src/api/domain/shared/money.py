"""Money value object: an integer amount in minor units (cents) and an ISO 4217 currency.

Never a float for money. In the database: `bigint` (amount) + `char(3)` (currency) columns.
"""

import re
from dataclasses import dataclass
from typing import Final, NewType

from api.domain.shared.result import Err, Ok, Result

Currency = NewType("Currency", str)

# The range of a PostgreSQL bigint: an amount outside it could never be stored.
MIN_AMOUNT_MINOR: Final = -(2**63)
MAX_AMOUNT_MINOR: Final = 2**63 - 1

_CURRENCY_PATTERN: Final = re.compile(r"[A-Z]{3}")


@dataclass(frozen=True, slots=True, kw_only=True)
class Money:
    amount_minor: int
    """Amount in minor units (cents for EUR), possibly negative."""
    currency: Currency


@dataclass(frozen=True, slots=True, kw_only=True)
class Ratio:
    """A factor as two integers (VAT 20% = 20/100, a third = 1/3): no float ever touches money."""

    numerator: int
    denominator: int


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidAmount:
    amount_minor: int


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidCurrency:
    currency: str


@dataclass(frozen=True, slots=True, kw_only=True)
class CurrencyMismatch:
    left: Currency
    right: Currency


@dataclass(frozen=True, slots=True, kw_only=True)
class InvalidRatio:
    numerator: int
    denominator: int


type MoneyError = InvalidAmount | InvalidCurrency | CurrencyMismatch | InvalidRatio


def to_currency(raw: str) -> Result[Currency, MoneyError]:
    if _CURRENCY_PATTERN.fullmatch(raw) is None:
        return Err(InvalidCurrency(currency=raw))
    return Ok(Currency(raw))


def money(amount_minor: int, currency: str) -> Result[Money, MoneyError]:
    # bool is an int in Python: True is not an amount.
    if isinstance(amount_minor, bool) or not MIN_AMOUNT_MINOR <= amount_minor <= MAX_AMOUNT_MINOR:
        return Err(InvalidAmount(amount_minor=amount_minor))
    match to_currency(currency):
        case Ok(value=parsed):
            return Ok(Money(amount_minor=amount_minor, currency=parsed))
        case Err() as failure:
            return failure


def add_money(left: Money, right: Money) -> Result[Money, MoneyError]:
    if left.currency != right.currency:
        return Err(CurrencyMismatch(left=left.currency, right=right.currency))
    return money(left.amount_minor + right.amount_minor, left.currency)


def negate_money(value: Money) -> Money:
    return Money(amount_minor=-value.amount_minor, currency=value.currency)


def multiply_money(value: Money, ratio: Ratio) -> Result[Money, MoneyError]:
    """`value * numerator / denominator`, rounded half away from zero to the minor unit.

    0.5 → 1 and -0.5 → -1. Python's `round()` rounds half to even (banker's rounding): never use
    it for money. Integer arithmetic only, so the result is exact at any size.
    """
    if ratio.denominator <= 0:
        return Err(InvalidRatio(numerator=ratio.numerator, denominator=ratio.denominator))
    product = value.amount_minor * ratio.numerator
    rounded = (abs(product) * 2 + ratio.denominator) // (2 * ratio.denominator)
    return money(-rounded if product < 0 else rounded, value.currency)


def sum_money(values: tuple[Money, ...], currency: Currency) -> Result[Money, MoneyError]:
    """Sum of the amounts in `currency`; an empty tuple is zero. Stops at the first mismatch."""
    total = Money(amount_minor=0, currency=currency)
    for value in values:
        match add_money(total, value):
            case Ok(value=added):
                total = added
            case Err() as failure:
                return failure
    return Ok(total)
