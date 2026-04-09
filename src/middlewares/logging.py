"""Logging middleware — logs unhandled errors from handlers."""

import logging
from aiogram.dispatcher.middlewares.base import BaseMiddleware
from aiogram.types import TelegramObject
from typing import Any, Callable, Dict


class LoggingMiddleware(BaseMiddleware):
    """Logs all unhandled exceptions from handlers."""

    def __init__(self) -> None:
        self.logger = logging.getLogger("cash_count_bot.middleware")

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Any],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        try:
            return await handler(event, data)
        except Exception:
            self.logger.exception("Unhandled exception in handler")
            raise
