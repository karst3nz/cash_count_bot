from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from src.database.database import db
from src.keyboards.keyboards import get_main_keyboard, get_debt_keyboard, get_cancel_keyboard, get_debt_selection_keyboard
from src.utils.formatters import format_amount

router = Router()


class DebtState(StatesGroup):
    waiting_for_person = State()
    waiting_for_amount = State()
    waiting_for_description = State()


DEBT_TYPE_LABELS = {
    "owe_me": "мне должны",
    "i_owe": "я должен",
}

DEBT_TYPE_EMOJI = {
    "owe_me": "📥",
    "i_owe": "📤",
}


@router.message(F.text == "📋 Долги")
async def start_debts(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "📋 <b>Управление долгами</b>\n\n"
        "Выберите действие:",
        reply_markup=get_debt_keyboard()
    )


@router.callback_query(F.data.startswith("debt_add_"))
async def add_debt_start(callback: CallbackQuery, state: FSMContext):
    debt_type = callback.data.split("_", 2)[2]  # "owe_me" or "i_owe"
    await callback.answer()
    await state.update_data(debt_type=debt_type)

    label = DEBT_TYPE_LABELS.get(debt_type, "долг")
    emoji = DEBT_TYPE_EMOJI.get(debt_type, "📋")

    if debt_type == "owe_me":
        prompt = "Введите имя должника (кто вам должен):"
    else:
        prompt = "Введите имя кредитора (кому должны вы):"

    await callback.message.answer(
        f"{emoji} <b>Новый долг</b> — <b>{label}</b>\n\n"
        f"{prompt}",
        reply_markup=get_cancel_keyboard()
    )
    await state.set_state(DebtState.waiting_for_person)


@router.message(DebtState.waiting_for_person)
async def process_debt_person(message: Message, state: FSMContext):
    await state.update_data(person_name=message.text)
    await message.answer("Введите сумму долга:")
    await state.set_state(DebtState.waiting_for_amount)


@router.message(DebtState.waiting_for_amount)
async def process_debt_amount(message: Message, state: FSMContext):
    try:
        amount = float(message.text.replace(",", "."))
        if amount <= 0:
            await message.answer("Сумма должна быть положительной. Попробуйте ещё раз:")
            return

        await state.update_data(amount=amount)
        await message.answer("Описание долга (необязательно, /skip чтобы пропустить):")
        await state.set_state(DebtState.waiting_for_description)
    except ValueError:
        await message.answer("Некорректная сумма. Введите число:")


@router.message(DebtState.waiting_for_description)
async def process_debt_description(message: Message, state: FSMContext):
    data = await state.get_data()
    person_name = data["person_name"]
    amount = data["amount"]
    debt_type = data.get("debt_type", "owe_me")
    description = message.text if message.text != "/skip" else None

    is_updated, is_returned, final_amount, _, debt_id = await db.add_debt(
        message.from_user.id, person_name, amount, description, debt_type, negative=False
    )

    label = DEBT_TYPE_LABELS.get(debt_type, "долг")
    emoji = DEBT_TYPE_EMOJI.get(debt_type, "📋")

    if await db.get_debt_type(debt_id) == "owe_me":
        emoji = "📥"
        label = "Мне должен"
    else:
        emoji = "📤"
        label = "Я должен"

    if is_returned:
        title = "✅ <b>Долг возвращен!</b>"
        amount_line = f"<b>💵 Общая сумма</b>: {format_amount(final_amount)}"      
    elif is_updated:
        title = "✅ <b>Долг обновлён!</b>"
        amount_line = f"<b>💵 Общая сумма</b>: {format_amount(final_amount)}"
    else:
        title = "✅ <b>Долг добавлен!</b>"
        amount_line = f"<b>💵 Сумма</b>: {format_amount(final_amount)}"

    await message.answer(
        f"{title}\n\n"
        f"{emoji} <b>{label}:</b> {person_name}\n"
        f"{amount_line}\n"
        f"📝 <b>Описание:</b> {description if description is not None else 'Без описания'}",
        reply_markup=get_main_keyboard()
    )
    await state.clear()


@router.callback_query(F.data == "debt_return")
async def show_debts_for_return(callback: CallbackQuery, state: FSMContext):
    await callback.answer()

    owe_me = await db.get_debts(callback.from_user.id, only_active=True, debt_type="owe_me")
    i_owe = await db.get_debts(callback.from_user.id, only_active=True, debt_type="i_owe")

    if not owe_me and not i_owe:
        await callback.message.answer("✅ У вас нет активных долгов!")
        return

    all_active = owe_me + i_owe
    keyboard = get_debt_selection_keyboard(all_active)

    parts = []
    if owe_me:
        parts.append(f"📥 Мне должны: {len(owe_me)}")
    if i_owe:
        parts.append(f"📤 Я должен: {len(i_owe)}")

    await callback.message.answer(
        "📋 <b>Активные долги</b>\n\n" + "\n".join(parts) + "\n\n"
        "Выберите долг для отметки возвращённым:",
        reply_markup=keyboard
    )


@router.callback_query(F.data.startswith("debt_mark_"))
async def mark_debt_returned(callback: CallbackQuery):
    debt_id = int(callback.data.split("_")[-1])
    await db.mark_debt_returned(debt_id, callback.from_user.id)
    await callback.answer("✅ Долг отмечен как возвращённый!")

    debts = await db.get_debts(callback.from_user.id, only_active=True)
    if debts:
        keyboard = get_debt_selection_keyboard(debts)
        await callback.message.answer(
            "Выберите следующий долг или вернитесь в главное меню:",
            reply_markup=keyboard
        )
    else:
        await callback.message.answer(
            "✅ Все долги возвращены!",
            reply_markup=get_main_keyboard()
        )


@router.callback_query(F.data == "debt_all")
async def show_all_debts(callback: CallbackQuery):
    await callback.answer()

    aggregated = await db.get_debts_aggregated(callback.from_user.id, only_active=False)

    if not aggregated:
        await callback.message.answer("📋 Список долгов пуст")
        return

    lines = ["📋 <b>Все долги:</b>\n"]
    active_total = 0
    returned_total = 0

    for person_name, net_amount, debts in aggregated:
        # Проверяем, есть ли хоть один активный долг
        has_active = any(not d[4] for d in debts)  # d[4] = is_returned
        if not has_active:
            continue

        if net_amount > 0:
            emoji = "📥"
            label = "мне должен"
            active_total += net_amount
        elif net_amount < 0:
            emoji = "📤"
            label = "я должен"
            active_total += abs(net_amount)
        else:
            emoji = "✅"
            label = "рассчитались"

        lines.append(f"{emoji} <b>{person_name}</b> — {format_amount(abs(net_amount))} ({label})")
        # Показываем составляющие
        for debt_id, pname, amount, desc, is_ret, dtype, created in debts:
            status = "✅" if is_ret else "❌"
            type_label = "+" if dtype == "owe_me" else "-"
            lines.append(f"  {status} {type_label}{format_amount(amount)}")
            if desc:
                lines.append(f"    {desc}")
        lines.append("")

    if active_total > 0:
        lines.append(f"  <b>Итого активных:</b> {format_amount(active_total)}")
    if returned_total > 0:
        lines.append(f"  <b>Итого возвращённых:</b> {format_amount(returned_total)}")

    await callback.message.answer("\n".join(lines), reply_markup=get_main_keyboard())
