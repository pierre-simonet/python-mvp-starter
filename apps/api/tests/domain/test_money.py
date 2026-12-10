import pytest

from api.domain.shared.money import (
    MAX_AMOUNT_MINOR,
    MIN_AMOUNT_MINOR,
    Currency,
    CurrencyMismatch,
    InvalidAmount,
    InvalidCurrency,
    InvalidRatio,
    Money,
    Ratio,
    add_money,
    money,
    multiply_money,
    negate_money,
    sum_money,
    to_currency,
)
from api.domain.shared.result import Err, Ok

EUR = Currency("EUR")


def eur(amount_minor: int) -> Money:
    return Money(amount_minor=amount_minor, currency=EUR)


class TestMoney:
    def test_creates_an_integer_amount_in_an_iso_currency(self) -> None:
        assert money(1250, "EUR") == Ok(eur(1250))

    @pytest.mark.parametrize("amount_minor", [MAX_AMOUNT_MINOR + 1, MIN_AMOUNT_MINOR - 1, True])
    def test_rejects_an_amount_a_bigint_column_cannot_hold(self, amount_minor: int) -> None:
        assert money(amount_minor, "EUR") == Err(InvalidAmount(amount_minor=amount_minor))

    def test_accepts_the_bounds_of_a_bigint(self) -> None:
        assert isinstance(money(MAX_AMOUNT_MINOR, "EUR"), Ok)
        assert isinstance(money(MIN_AMOUNT_MINOR, "EUR"), Ok)

    @pytest.mark.parametrize("currency", ["eur", "EURO", "", "EU1"])
    def test_rejects_a_malformed_currency(self, currency: str) -> None:
        assert money(100, currency) == Err(InvalidCurrency(currency=currency))
        assert to_currency(currency) == Err(InvalidCurrency(currency=currency))


class TestAddMoney:
    def test_adds_two_amounts_in_the_same_currency(self) -> None:
        assert add_money(eur(1000), eur(-250)) == Ok(eur(750))

    def test_rejects_two_different_currencies(self) -> None:
        usd = Money(amount_minor=100, currency=Currency("USD"))

        assert add_money(eur(100), usd) == Err(CurrencyMismatch(left=EUR, right=Currency("USD")))


def test_negate_flips_the_sign_without_changing_the_currency() -> None:
    assert negate_money(eur(300)) == eur(-300)


class TestMultiplyMoney:
    @pytest.mark.parametrize(
        ("amount", "numerator", "denominator", "expected"),
        [
            (101, 1, 2, 51),
            (100, 1, 3, 33),
            (100, 2, 3, 67),
            (1999, 20, 100, 400),
            (250, 0, 1, 0),
            (5, 1, 2, 3),  # 2.5: round() would give 2 (half to even)
        ],
    )
    def test_multiplies_and_rounds_half_up(
        self, amount: int, numerator: int, denominator: int, expected: int
    ) -> None:
        result = multiply_money(eur(amount), Ratio(numerator=numerator, denominator=denominator))

        assert result == Ok(eur(expected))

    def test_rounds_a_negative_half_away_from_zero(self) -> None:
        assert multiply_money(eur(-101), Ratio(numerator=1, denominator=2)) == Ok(eur(-51))

    def test_stays_exact_beyond_the_float_range(self) -> None:
        # 3002399751580331 * 3 = 2^53 + 1: a float rounds it to 2^53, then halves it to ...496.
        result = multiply_money(eur(3_002_399_751_580_331), Ratio(numerator=3, denominator=2))

        assert result == Ok(eur(4_503_599_627_370_497))

    @pytest.mark.parametrize(("numerator", "denominator"), [(1, 0), (1, -2)])
    def test_rejects_a_ratio_without_a_positive_denominator(
        self, numerator: int, denominator: int
    ) -> None:
        result = multiply_money(eur(100), Ratio(numerator=numerator, denominator=denominator))

        assert result == Err(InvalidRatio(numerator=numerator, denominator=denominator))

    def test_rejects_a_result_a_bigint_column_cannot_hold(self) -> None:
        result = multiply_money(eur(MAX_AMOUNT_MINOR), Ratio(numerator=2, denominator=1))

        assert isinstance(result, Err)
        assert isinstance(result.error, InvalidAmount)


class TestSumMoney:
    def test_is_zero_for_no_amounts(self) -> None:
        assert sum_money((), EUR) == Ok(eur(0))

    def test_adds_all_the_amounts(self) -> None:
        assert sum_money((eur(100), eur(200), eur(-50)), EUR) == Ok(eur(250))

    def test_stops_at_the_first_different_currency(self) -> None:
        gbp = Money(amount_minor=100, currency=Currency("GBP"))

        result = sum_money((eur(100), gbp, eur(100)), EUR)

        assert result == Err(CurrencyMismatch(left=EUR, right=Currency("GBP")))
