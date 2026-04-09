from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from src.keyboards.keyboards import get_main_keyboard

router = Router()


@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        f"👋 <b>Привет, {message.from_user.first_name}!</b>\n\n"
        "Я бот для учёта финансов. Я помогу тебе отслеживать:\n"
        "💰 Доходы\n"
        "💸 Расходы\n"
        "📋 Долги\n\n"
        "Используй кнопки ниже для навигации!",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📖 <b>Помощь</b>\n\n"
        "<b>Основные команды:</b>\n"
        "/start - Начать работу с ботом\n"
        "/help - Показать эту справку\n"
        "/cancel - Отменить текущее действие\n\n"
        "<b>Функции:</b>\n"
        "💰 Доход - Добавить запись о доходе\n"
        "💸 Расход - Добавить запись о расходе\n"
        "📋 Долги - Управление долгами\n"
        "📊 Баланс - Посмотреть текущий баланс\n"
        "📝 История доходов/расходов - Просмотр истории"
    )


@router.message(Command("cancel"))
@router.callback_query(F.data == "cancel")
async def cmd_cancel(message_or_query, state: FSMContext):
    if isinstance(message_or_query, CallbackQuery):
        await message_or_query.answer()
        await message_or_query.message.answer(
            "❌ Действие отменено.",
            reply_markup=get_main_keyboard()
        )
    else:
        await message_or_query.answer(
            "❌ Действие отменено.",
            reply_markup=get_main_keyboard()
        )
    await state.clear()
