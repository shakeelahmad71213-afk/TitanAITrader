"""Validation tests for the market data domain entities."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from titan_ai_trader.domain.entities.fii_dii_activity import FiiDiiActivity
from titan_ai_trader.domain.entities.india_vix import IndiaVix
from titan_ai_trader.domain.entities.market_quote import MarketQuote
from titan_ai_trader.domain.entities.option_chain_snapshot import OptionChainSnapshot
from titan_ai_trader.domain.entities.option_contract import OptionContract
from titan_ai_trader.domain.enums.option_type import OptionType
from titan_ai_trader.domain.exceptions.market_data_exceptions import (
    MarketDataValidationError,
)
from titan_ai_trader.domain.value_objects.money import Money

EXPIRY = date(2026, 7, 30)


def _contract(strike: str, option_type: OptionType, oi: int = 1000) -> OptionContract:
    return OptionContract(
        strike_price=Decimal(strike),
        option_type=option_type,
        expiry_date=EXPIRY,
        open_interest=oi,
        change_in_open_interest=50,
        volume=200,
        implied_volatility=Decimal("15.5"),
        last_price=Money.of("10.00"),
    )


class TestMarketQuote:
    def test_valid_quote_constructs(self):
        quote = MarketQuote(
            symbol="RELIANCE",
            last_price=Money.of("2500.00"),
            change=Decimal("10.00"),
            change_percent=Decimal("0.4"),
        )
        assert quote.symbol == "RELIANCE"

    def test_zero_price_rejected(self):
        with pytest.raises(MarketDataValidationError):
            MarketQuote(
                symbol="RELIANCE",
                last_price=Money.of("0"),
                change=Decimal("0"),
                change_percent=Decimal("0"),
            )

    def test_negative_volume_rejected(self):
        with pytest.raises(MarketDataValidationError):
            MarketQuote(
                symbol="RELIANCE",
                last_price=Money.of("2500.00"),
                change=Decimal("0"),
                change_percent=Decimal("0"),
                volume=-5,
            )

    def test_empty_symbol_rejected(self):
        with pytest.raises(MarketDataValidationError):
            MarketQuote(
                symbol="",
                last_price=Money.of("100"),
                change=Decimal("0"),
                change_percent=Decimal("0"),
            )


class TestIndiaVix:
    def test_valid_vix_constructs(self):
        vix = IndiaVix(value=Decimal("14.2"), change=Decimal("0.3"), change_percent=Decimal("2.1"))
        assert not vix.is_elevated

    def test_elevated_flag(self):
        vix = IndiaVix(value=Decimal("25.0"), change=Decimal("1.0"), change_percent=Decimal("4.0"))
        assert vix.is_elevated

    def test_implausible_value_rejected(self):
        with pytest.raises(MarketDataValidationError):
            IndiaVix(value=Decimal("500"), change=Decimal("0"), change_percent=Decimal("0"))

    def test_zero_value_rejected(self):
        with pytest.raises(MarketDataValidationError):
            IndiaVix(value=Decimal("0"), change=Decimal("0"), change_percent=Decimal("0"))


class TestFiiDiiActivity:
    def test_net_values_are_derived(self):
        activity = FiiDiiActivity(
            activity_date=date(2026, 7, 10),
            fii_buy_value=Money.of("5000"),
            fii_sell_value=Money.of("3000"),
            dii_buy_value=Money.of("2000"),
            dii_sell_value=Money.of("2500"),
        )
        assert activity.fii_net_value == Money.of("2000")
        assert activity.dii_net_value == Money.of("-500")
        assert activity.is_fii_net_buyer
        assert not activity.is_dii_net_buyer

    def test_negative_buy_value_rejected(self):
        with pytest.raises(MarketDataValidationError):
            FiiDiiActivity(
                activity_date=date(2026, 7, 10),
                fii_buy_value=Money.of("-1"),
                fii_sell_value=Money.of("3000"),
                dii_buy_value=Money.of("2000"),
                dii_sell_value=Money.of("2500"),
            )


class TestOptionContract:
    def test_valid_contract_constructs(self):
        contract = _contract("25000", OptionType.CE)
        assert contract.strike_price == Decimal("25000")

    def test_negative_open_interest_rejected(self):
        with pytest.raises(MarketDataValidationError):
            OptionContract(
                strike_price=Decimal("25000"),
                option_type=OptionType.CE,
                expiry_date=EXPIRY,
                open_interest=-1,
                change_in_open_interest=0,
                volume=0,
                implied_volatility=None,
                last_price=Money.of("1"),
            )

    def test_zero_strike_rejected(self):
        with pytest.raises(MarketDataValidationError):
            OptionContract(
                strike_price=Decimal("0"),
                option_type=OptionType.CE,
                expiry_date=EXPIRY,
                open_interest=1,
                change_in_open_interest=0,
                volume=0,
                implied_volatility=None,
                last_price=Money.of("1"),
            )


class TestOptionChainSnapshot:
    def test_valid_snapshot_constructs(self):
        snapshot = OptionChainSnapshot(
            symbol="NIFTY",
            expiry_date=EXPIRY,
            underlying_value=Money.of("24500"),
            contracts=(_contract("24500", OptionType.CE), _contract("24500", OptionType.PE)),
        )
        assert len(snapshot.calls) == 1
        assert len(snapshot.puts) == 1

    def test_empty_contracts_rejected(self):
        with pytest.raises(MarketDataValidationError):
            OptionChainSnapshot(
                symbol="NIFTY",
                expiry_date=EXPIRY,
                underlying_value=Money.of("24500"),
                contracts=(),
            )

    def test_mismatched_expiry_rejected(self):
        bad_contract = _contract("24500", OptionType.CE)
        object.__setattr__(bad_contract, "expiry_date", date(2026, 8, 27))
        with pytest.raises(MarketDataValidationError):
            OptionChainSnapshot(
                symbol="NIFTY",
                expiry_date=EXPIRY,
                underlying_value=Money.of("24500"),
                contracts=(bad_contract,),
            )
