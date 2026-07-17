from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from titan_ai_trader.domain.entities.option_chain_snapshot import OptionChainSnapshot
from titan_ai_trader.domain.entities.option_contract import OptionContract
from titan_ai_trader.domain.enums.option_type import OptionType
from titan_ai_trader.domain.exceptions.market_data_exceptions import (
    MarketDataValidationError,
)
from titan_ai_trader.domain.services.oi_change_analyzer import OiChangeAnalyzer
from titan_ai_trader.domain.value_objects.money import Money

EXPIRY = date(2026, 7, 30)
OTHER_EXPIRY = date(2026, 8, 27)


def _contract(
    strike: str, option_type: OptionType, oi: int, change: int, expiry: date = EXPIRY
) -> OptionContract:
    return OptionContract(
        strike_price=Decimal(strike),
        option_type=option_type,
        expiry_date=expiry,
        open_interest=oi,
        change_in_open_interest=change,
        volume=0,
        implied_volatility=None,
        last_price=Money.of("1"),
    )


def _snapshot(contracts, expiry: date = EXPIRY) -> OptionChainSnapshot:
    return OptionChainSnapshot(
        symbol="NIFTY", expiry_date=expiry, underlying_value=Money.of("24500"), contracts=contracts
    )


def test_summarize_aggregates_exchange_reported_change():
    snapshot = _snapshot(
        (
            _contract("24000", OptionType.CE, 1000, 50),
            _contract("24000", OptionType.PE, 1500, -20),
            _contract("24500", OptionType.CE, 2000, 100),
            _contract("24500", OptionType.PE, 1200, 30),
        )
    )
    summary = OiChangeAnalyzer.summarize(snapshot)
    assert summary.total_call_oi_change == 150
    assert summary.total_put_oi_change == 10
    assert summary.net_oi_change == 140
    assert len(summary.by_strike) == 2

    top_calls = summary.top_call_writing_strikes(limit=1)
    assert top_calls[0].strike_price == Decimal("24500")


def test_compare_snapshots_computes_delta_between_two_reads():
    previous = _snapshot(
        (
            _contract("24000", OptionType.CE, 1000, 0),
            _contract("24000", OptionType.PE, 800, 0),
        )
    )
    current = _snapshot(
        (
            _contract("24000", OptionType.CE, 1300, 0),
            _contract("24000", OptionType.PE, 750, 0),
        )
    )
    summary = OiChangeAnalyzer.compare_snapshots(previous, current)
    assert summary.total_call_oi_change == 300
    assert summary.total_put_oi_change == -50


def test_compare_snapshots_rejects_mismatched_expiry():
    previous = _snapshot((_contract("24000", OptionType.CE, 1000, 0),), expiry=EXPIRY)
    current = _snapshot((_contract("24000", OptionType.CE, 1200, 0, expiry=OTHER_EXPIRY),), expiry=OTHER_EXPIRY)
    with pytest.raises(MarketDataValidationError):
        OiChangeAnalyzer.compare_snapshots(previous, current)
