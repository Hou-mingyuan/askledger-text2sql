"""Shared contract for the synthetic AskLedger snapshot."""

import os
from datetime import date
from pathlib import Path

AS_OF = date(2026, 12, 28)
TABLES = ("suppliers", "purchase_orders", "invoices", "payments", "inventory")


def database_path() -> Path:
    configured = os.environ.get("DATABASE_PATH")
    return Path(configured) if configured else Path(__file__).with_name("askledger.db")
