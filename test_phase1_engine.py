"""End-to-end smoke test for Phase 1: Trade, Position, Portfolio, Journal,
and SQLite persistence, all working together with no live broker involved.
"""

from __future__ import annotations

from decimal import Decimal

from titan_ai_trader.domain.entities.journal import JournalEntry
from titan_ai_trader.domain.entities.portfolio import Portfolio
from titan_ai_trader.domain.entities.position import Position
from titan_ai_trader.domain.entities.trade import Trade
from titan_ai_trader.domain.enums.trade_side import TradeSide
from titan_ai_trader.domain.enums.trade_status import TradeStatus
from titan_ai_trader.domain.value_objects.money import Money
from titan_ai_trader.infrastructure.persistence.db.connection import get_engine
from titan_ai_trader.infrastructure.persistence.journal_repository_impl import (
    SQLiteJournalRepository,
)
from titan_ai_trader.infrastructure.persistence.portfolio_repository_impl import (
    SQLitePortfolioRepository,
)
from titan_ai_trader.infrastructure.persistence.position_repository_impl import (
    SQLitePositionRepository,
)
from titan_ai_trader.infrastructure.persistence.trade_repository_impl import (
    SQLiteTradeRepository,
)


def test_full_paper_trade_lifecycle(tmp_path):
    db_path = tmp_path / "titan_test.db"
    conn = get_engine(db_path)

    trade_repo = SQLiteTradeRepository(conn)
    position_repo = SQLitePositionRepository(conn)
    portfolio_repo = SQLitePortfolioRepository(conn)
    journal_repo = SQLiteJournalRepository(conn)

    # 1. Create a portfolio
    portfolio = Portfolio(name="paper-main", starting_cash=Money.of("100000"))
    portfolio_repo.save(portfolio)

    # 2. Create a LONG trade with SL, three targets, and a trailing stop
    trade = Trade(
        symbol="AAPL",
        side=TradeSide.LONG,
        entry_price=Money.of("190.00"),
        quantity=Decimal("10"),
        stop_loss=Money.of("185.00"),
        target_1=Money.of("195.00"),
        target_2=Money.of("200.00"),
        target_3=Money.of("210.00"),
        trailing_stop_distance=Money.of("3.00"),
        notes="Breakout setup off daily support.",
    )
    trade.open()
    portfolio.reserve_cash(trade.entry_price * trade.quantity)
    trade_repo.save(trade)
    portfolio_repo.save(portfolio)

    position = Position(
        symbol="AAPL",
        side=TradeSide.LONG,
        quantity=trade.quantity,
        average_entry_price=trade.entry_price,
    )
    position.trade_ids.append(trade.id)
    position_repo.save(position)

    journal = JournalEntry(
        content="Took AAPL long on breakout, sized normally, respecting SL.",
        trade_id=trade.id,
        tags=["breakout", "AAPL"],
    )
    journal_repo.save(journal)

    # 3. Simulate price advancing, trailing stop should ratchet up
    trade.update_trailing_stop(Money.of("198.00"))
    assert trade.trailing_stop_price == Money.of("195.00")  # 198 - 3

    # 4. Price hits target 1
    outcome = trade.evaluate(Money.of("195.50"))
    assert outcome == TradeStatus.TARGET_HIT
    trade.target_hit = 1
    trade.close(Money.of("195.50"), TradeStatus.TARGET_HIT, reason="Hit T1, took profit.")
    trade_repo.save(trade)

    pnl = trade.realized_pnl
    assert pnl == Money.of("55.00")  # (195.50 - 190.00) * 10

    # 5. Reload from SQLite and verify everything round-trips correctly
    reloaded = trade_repo.get_by_id(trade.id)
    assert reloaded is not None
    assert reloaded.status == TradeStatus.TARGET_HIT
    assert reloaded.realized_pnl == Money.of("55.00")
    assert reloaded.stop_loss == Money.of("185.00")
    assert reloaded.target_1 == Money.of("195.00")
    assert reloaded.target_2 == Money.of("200.00")
    assert reloaded.target_3 == Money.of("210.00")
    assert reloaded.trailing_stop_price == Money.of("195.00")
    assert "Hit T1, took profit." in reloaded.notes
    assert reloaded.quantity == Decimal("10")

    all_trades = trade_repo.list_all()
    assert len(all_trades) == 1

    closed_trades = trade_repo.list_by_status(TradeStatus.TARGET_HIT)
    assert len(closed_trades) == 1

    reloaded_journal_entries = journal_repo.list_by_trade(trade.id)
    assert len(reloaded_journal_entries) == 1
    assert "breakout" in reloaded_journal_entries[0].tags

    reloaded_portfolio = portfolio_repo.get_by_name("paper-main")
    assert reloaded_portfolio is not None
    assert reloaded_portfolio.cash == Money.of("98100.00")  # 100000 - 1900

    reloaded_position = position_repo.get_by_symbol("AAPL")
    assert reloaded_position is not None
    assert reloaded_position.quantity == Decimal("10")

    conn.close()


def test_invalid_stop_loss_rejected():
    import pytest
    from titan_ai_trader.domain.exceptions.domain_exceptions import (
        InvalidTargetLevelsError,
    )

    with pytest.raises(InvalidTargetLevelsError):
        Trade(
            symbol="MSFT",
            side=TradeSide.LONG,
            entry_price=Money.of("400.00"),
            quantity=Decimal("5"),
            stop_loss=Money.of("410.00"),  # invalid: above entry for a LONG
        )


def test_short_trade_stop_out():
    trade = Trade(
        symbol="TSLA",
        side=TradeSide.SHORT,
        entry_price=Money.of("250.00"),
        quantity=Decimal("4"),
        stop_loss=Money.of("260.00"),
        target_1=Money.of("240.00"),
    )
    trade.open()
    outcome = trade.evaluate(Money.of("261.00"))
    assert outcome == TradeStatus.STOPPED_OUT
    trade.close(Money.of("261.00"), TradeStatus.STOPPED_OUT, reason="Stopped out.")
    assert trade.realized_pnl == Money.of("-44.00")  # (250-261)*4
