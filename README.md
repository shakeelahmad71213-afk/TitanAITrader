# Titan AI Trader — Paper Trading Engine

Clean-architecture algorithmic trading system. **Paper trading only.**
`shared/constants.py` hardcodes `TRADING_MODE = "PAPER"`; no live broker
adapter exists anywhere in this codebase.

## Run the tests
```
pip install -e ".[dev]"
pytest
```

## What's implemented

### Phase 1 — Paper Trading Engine
- Domain entities: Trade, Position, Portfolio, JournalEntry
- SQLite persistence (stdlib `sqlite3`, no ORM dependency) for all four
- Trade supports: entry, stop loss, target 1-3, trailing stop, status, P&L, notes

### Phase 2 — Market Data Engine
- NSE adapters: Spot, Option Chain, India VIX, FII/DII (cash market)
- Domain calculators: PCR, Max Pain, OI Change (pure, framework-free)
- `MarketDataService`: unified facade with caching + automatic retry on
  network failure
- `market_agent.py`: orchestrates live NIFTY & BANKNIFTY analysis
  (spot + option chain + PCR + Max Pain + OI change) and FII/DII data,
  with freshness validation and structured JSON output for `ai_brain.py`
- `fii_dii_agent.py`: cash-market FII/DII + F&O participant OI (CSV
  archive), day-over-day comparison, Long Build-up / Short Build-up /
  Long Unwinding / Short Covering detection, and an institutional
  Bullish/Bearish/Neutral sentiment score — also JSON output for
  `ai_brain.py`
- `news_agent.py`: NewsAPI.org headlines with automatic Google News RSS
  fallback (no API key required for the fallback), economic calendar
  events, RBI/Fed policy-news detection, rule-based Bullish/Bearish/
  Neutral sentiment scoring, HIGH/MEDIUM/LOW impact grading, and a
  unified high-impact alert list — also JSON output for `ai_brain.py`.
  Set `NEWSAPI_KEY` (see `.env.example`) to use NewsAPI as the primary
  source; unset, it uses Google News RSS directly.

### Explicitly not yet implemented
Smart Money Concepts, Supply & Demand zones, Support & Resistance,
candlestick pattern detection, entry/stop-loss/target generation, risk
management, backtesting, `ai_brain.py` itself (the decision engine that
will consume the JSON these agents produce), and any form of live order
execution. These are strategy/execution concerns for later, separately-
approved phases.

## Project layout
```
src/titan_ai_trader/
  domain/            entities, value objects, enums, exceptions, pure calculators
  application/        interfaces (ports), services (MarketDataService, agents)
  infrastructure/      SQLite persistence, NSE adapters, cache, retry, config
tests/
  test_phase1_engine.py         end-to-end Phase 1 lifecycle test
  unit/domain/                  entity validation + calculator tests
  unit/infrastructure/          cache + retry tests
  unit/application/             agent orchestration tests (with fakes)
```
