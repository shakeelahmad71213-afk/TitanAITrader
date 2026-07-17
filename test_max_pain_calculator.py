from __future__ import annotations

from datetime import date
from decimal import Decimal

from titan_ai_trader.domain.entities.option_chain_snapshot import OptionChainSnapshot
from titan_ai_trader.domain.entities.option_contract import OptionContract
from titan_ai_trader.domain.enums.option_type import OptionType
from titan_ai_trader.domain.services.max_pain_calculator import MaxPainCalculator
from titan_ai_trader.domain.value_objects.money import Money

EXPIRY = date(2026, 7, 30)


def _contract(strike: str, option_type: OptionType, oi: int) -> OptionContract:
    return OptionContract(
        strike_price=Decimal(strike),
        option_type=option_type,
        expiry_date=EXPIRY,
        open_interest=oi,
        change_in_open_interest=0,
        volume=0,
        implied_volatility=None,
        last_price=Money.of("1"),
    )


def test_max_pain_picks_lowest_total_writer_loss_strike():
    # Heavy OI concentrated at 24500 on both sides -> writers lose least
    # if the underlying settles at 24500.
    snapshot = OptionChainSnapshot(
        symbol="NIFTY",
        expiry_date=EXPIRY,
        underlying_value=Money.of("24450"),
        contracts=(
            _contract("24000", OptionType.CE, 500),
            _contract("24000", OptionType.PE, 200),
            _contract("24500", OptionType.CE, 5000),
            _contract("24500", OptionType.PE, 5000),
            _contract("25000", OptionType.CE, 300),
            _contract("25000", OptionType.PE, 600),
        ),
    )
    result = MaxPainCalculator.calculate(snapshot)
    assert result.max_pain_strike == Decimal("24500")
    assert set(result.pain_by_strike.keys()) == {
        Decimal("24000"),
        Decimal("24500"),
        Decimal("25000"),
    }
    # The reported minimum must actually be the smallest value in the curve.
    assert result.pain_by_strike[result.max_pain_strike] == min(result.pain_by_strike.values())


def test_max_pain_single_strike_is_trivially_the_answer():
    snapshot = OptionChainSnapshot(
        symbol="NIFTY",
        expiry_date=EXPIRY,
        underlying_value=Money.of("24500"),
        contracts=(_contract("24500", OptionType.CE, 100), _contract("24500", OptionType.PE, 100)),
    )
    result = MaxPainCalculator.calculate(snapshot)
    assert result.max_pain_strike == Decimal("24500")
    assert result.pain_by_strike[Decimal("24500")] == Decimal("0")
