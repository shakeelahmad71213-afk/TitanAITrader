from __future__ import annotations

from datetime import date
from decimal import Decimal

from titan_ai_trader.domain.entities.option_chain_snapshot import OptionChainSnapshot
from titan_ai_trader.domain.entities.option_contract import OptionContract
from titan_ai_trader.domain.enums.option_type import OptionType
from titan_ai_trader.domain.services.pcr_calculator import PcrCalculator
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


def test_pcr_basic_ratio():
    snapshot = OptionChainSnapshot(
        symbol="NIFTY",
        expiry_date=EXPIRY,
        underlying_value=Money.of("24500"),
        contracts=(
            _contract("24000", OptionType.CE, 1000),
            _contract("24000", OptionType.PE, 1500),
            _contract("24500", OptionType.CE, 2000),
            _contract("24500", OptionType.PE, 1000),
        ),
    )
    pcr = PcrCalculator.calculate(snapshot)
    assert pcr.total_call_open_interest == 3000
    assert pcr.total_put_open_interest == 2500
    assert pcr.ratio == Decimal("0.8333")


def test_pcr_zero_call_oi_does_not_divide_by_zero():
    snapshot = OptionChainSnapshot(
        symbol="NIFTY",
        expiry_date=EXPIRY,
        underlying_value=Money.of("24500"),
        contracts=(_contract("24000", OptionType.PE, 500),),
    )
    pcr = PcrCalculator.calculate(snapshot)
    assert pcr.total_call_open_interest == 0
    assert pcr.ratio == Decimal("0")
