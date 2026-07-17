"""Application settings.

Deliberately dependency-free (plain dataclass) for Phase 1 so the
persistence layer has no third-party requirements beyond the standard
library. Values are read from environment variables with safe defaults,
mirroring what a pydantic-settings class would do, without requiring it
to be installed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from titan_ai_trader.shared.constants import TRADING_MODE, TradingMode


@dataclass(frozen=True, slots=True)
class Settings:
    trading_mode: TradingMode = TRADING_MODE
    database_path: Path = Path(
        os.environ.get("TITAN_DB_PATH", "titan_paper_trading.db")
    )
    default_starting_cash: str = os.environ.get("TITAN_STARTING_CASH", "100000")

    # Market data layer (Phase 2)
    market_data_http_timeout_seconds: float = float(
        os.environ.get("TITAN_MARKET_DATA_TIMEOUT", "10.0")
    )
    market_data_max_retry_attempts: int = int(
        os.environ.get("TITAN_MARKET_DATA_MAX_RETRIES", "3")
    )

    def __post_init__(self) -> None:
        if self.trading_mode != "PAPER":
            # Guard rail: Phase 1 supports paper trading only. This branch
            # should be unreachable given TRADING_MODE is a Literal["PAPER"],
            # but it is kept as an explicit fail-safe.
            raise RuntimeError(
                "Only PAPER trading mode is supported in this build. "
                "No live broker adapter is implemented."
            )


def get_settings() -> Settings:
    return Settings()
