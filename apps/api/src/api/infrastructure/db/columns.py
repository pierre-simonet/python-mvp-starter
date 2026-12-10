"""Column conversions shared by every adapter: one module, never a copy per adapter.

A nullable money pair (`<name>_minor bigint` + `<name>_currency char(3)`) is read with
`money_or_null`. Calendar days need no helper: psycopg reads a `date` column as a
`datetime.date` and writes one as is.
"""

from api.domain.shared.money import Money, money
from api.domain.shared.result import Err, Ok


def money_or_null(amount_minor: int | None, currency: str | None) -> Money | None:
    """A nullable money pair: None when both columns are.

    The table's `CHECK ((<name>_minor IS NULL) = (<name>_currency IS NULL))` keeps them together,
    so one null column alone is a bug, not "no amount".
    """
    if amount_minor is None and currency is None:
        return None
    if amount_minor is None or currency is None:
        raise ValueError("Unexpected value in money columns (one of the pair is null).")
    match money(amount_minor, currency):
        case Ok(value=value):
            return value
        case Err(error=error):
            raise ValueError(f"Unexpected value in money columns ({type(error).__name__}).")
