from aiogram import Router, F
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from src.database.database import db
from src.keyboards.keyboards import get_main_keyboard, get_cancel_keyboard
from src.utils.formatters import format_amount, format_history_entries

router = Router()


class IncomeState(StatesGroup):
    waiting_for_amount = State()
    waiting_for_description = State()


@router.message(F.text == "💰 Доход")
async def start_income(message: Message, state: FSMContext):
    await message.answer(
        "💰 <b>Новый доход</b>\n\n"
        "Введите сумму дохода:",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(IncomeState.waiting_for_amount)


@router.message(IncomeState.waiting_for_amount)
async def process_income_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        if amount <= 0:
            await message.answer("Сумма должна быть положительной. Попробуйте ещё раз:")
            return
        
        await state.update_data(amount=amount)
        await message.answer(
            "Описание дохода (необязательно, /skip чтобы пропустить):"
        )
        await state.set_state(IncomeState.waiting_for_description)
    except ValueError:
        await message.answer("Некорректная сумма. Введите число:")


@router.message(IncomeState.waiting_for_description)
async def process_income_description(message: Message, state: FSMContext):
    data = await state.get_data()
    amount = data["amount"]
    description = message.text if message.text != "/skip" else None
    
    await db.add_income(message.from_user.id, amount, description)

    await message.answer(
        f"✅ <b>Доход добавлен!</b>\n\n"
        f"Сумма: {format_amount(amount)}\n"
        f"Описание: {description or 'Нет'}",
        reply_markup=get_main_keyboard()
    )
    await state.clear()


@router.message(F.text == "📝 История доходов")
async def show_incomes(message: Message):
    incomes = await db.get_incomes(message.from_user.id)

    text = format_history_entries(incomes, "История доходов:", "💰")
    if text is None:
        await message.answer("📝 История доходов пуста")
    else:
        await message.answer(text, reply_markup=get_main_keyboard())
