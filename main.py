import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from src.config import settings
from src.database.database import db
from src.handlers.common import router as common_router
from src.handlers.income import router as income_router
from src.handlers.expense import router as expense_router
from src.handlers.debt import router as debt_router
from src.handlers.balance import router as balance_router
from src.handlers.edit import router as edit_router
from src.handlers.delete import router as delete_router
from src.handlers.export import router as export_router
from src.handlers.inline import router as inline_router
from src.log import create_logger
from src.middlewares.logging import LoggingMiddleware

logger = create_logger(
    "cash_count_bot", level=getattr(logging, settings.log_level.upper(), logging.INFO)
)


async def main():
    # Initialize database
    await db.initialize()
    logger.info("Database initialized")

    # Initialize bot and dispatcher
    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()

    # Register middlewares
    dp.message.middleware(LoggingMiddleware())

    # Register routers
    dp.include_router(inline_router)  # Inline router первым для приоритета
    dp.include_router(common_router)
    dp.include_router(income_router)
    dp.include_router(expense_router)
    dp.include_router(debt_router)
    dp.include_router(balance_router)
    dp.include_router(edit_router)
    dp.include_router(delete_router)
    dp.include_router(export_router)

    logger.info("Bot started!")

    # Start polling
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
