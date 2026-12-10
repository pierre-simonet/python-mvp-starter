import pytest

from api.domain.shared.money import Currency, Money
from api.infrastructure.db.columns import money_or_null


def test_reads_a_money_pair() -> None:
    assert money_or_null(123_456, "EUR") == Money(amount_minor=123_456, currency=Currency("EUR"))


def test_is_none_when_both_columns_are_null() -> None:
    assert money_or_null(None, None) is None


@pytest.mark.parametrize(
    ("amount_minor", "currency"), [(None, "EUR"), (100, None), (100, "euro"), (2**63, "EUR")]
)
def test_raises_on_a_pair_the_database_should_never_hold(
    amount_minor: int | None, currency: str | None
) -> None:
    with pytest.raises(ValueError, match="money columns"):
        money_or_null(amount_minor, currency)
