"""Handler routers for the bot."""

from src.handlers.common import router as common_router
from src.handlers.income import router as income_router
from src.handlers.expense import router as expense_router
from src.handlers.debt import router as debt_router
from src.handlers.balance import router as balance_router

__all__ = [
    "common_router",
    "income_router",
    "expense_router",
    "debt_router",
    "balance_router",
]
