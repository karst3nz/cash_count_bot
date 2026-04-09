from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from src.database.database import db
from src.keyboards.keyboards import get_main_keyboard, get_cancel_keyboard
from src.utils.formatters import format_amount, format_history_entries

router = Router()


class ExpenseState(StatesGroup):
    waiting_for_amount = State()
    waiting_for_reason = State()


@router.message(F.text == "💸 Расход")
async def start_expense(message: Message, state: FSMContext):
    await message.answer(
        "💸 <b>Новый расход</b>\n\n"
        "Введите сумму расхода:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(ExpenseState.waiting_for_amount)


@router.message(ExpenseState.waiting_for_amount)
async def process_expense_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        if amount <= 0:
            await message.answer("Сумма должна быть положительной. Попробуйте ещё раз:")
            return
        
        await state.update_data(amount=amount)
        await message.answer(
            "📝 Причина расхода (обязательно):"
        )
        await state.set_state(ExpenseState.waiting_for_reason)
    except ValueError:
        await message.answer("Некорректная сумма. Введите число:")


@router.message(ExpenseState.waiting_for_reason)
async def process_expense_reason(message: Message, state: FSMContext):
    if message.text.startswith("/"):
        await message.answer("Причина расхода не может быть командой. Введите текст:")
        return
    
    data = await state.get_data()
    amount = data["amount"]
    reason = message.text
    
    await db.add_expense(message.from_user.id, amount, reason)

    await message.answer(
        f"✅ <b>Расход добавлен!</b>\n\n"
        f"Сумма: {format_amount(amount)}\n"
        f"Причина: {reason}",
        reply_markup=get_main_keyboard()
    )
    await state.clear()


@router.message(F.text == "📝 История расходов")
async def show_expenses(message: Message):
    expenses = await db.get_expenses(message.from_user.id)

    text = format_history_entries(expenses, "История расходов:", "💸")
    if text is None:
        await message.answer("📝 История расходов пуста")
    else:
        await message.answer(text, reply_markup=get_main_keyboard())
