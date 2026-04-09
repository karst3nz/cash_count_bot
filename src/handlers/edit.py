from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from src.database.database import db
from src.keyboards.keyboards import (
    get_main_keyboard,
    get_record_type_keyboard,
    get_record_selection_keyboard,
    get_edit_field_keyboard,
)
from src.services.audit_service import audit_service
from src.utils.formatters import format_amount

router = Router()


class EditState(StatesGroup):
    waiting_for_record_type = State()
    waiting_for_record_selection = State()
    waiting_for_field_selection = State()
    waiting_for_new_value = State()
    waiting_for_all_step2 = State()  # Второй шаг при edit_all (description для incomes, reason для expenses, person для debts)
    waiting_for_all_step3 = State()  # Третий шаг при edit_all для debts (description)


@router.message(F.text == "✏️ Редактировать")
async def start_edit(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "✏️ <b>Редактирование записи</b>\n\nВыберите тип записи для редактирования:",
        reply_markup=get_record_type_keyboard(),
    )
    await state.set_state(EditState.waiting_for_record_type)


@router.callback_query(F.data.startswith("type_"), EditState.waiting_for_record_type)
async def select_record_type(callback: CallbackQuery, state: FSMContext):
    record_type = callback.data.split("_")[1]  # "incomes", "expenses", "debts"
    await state.update_data(record_type=record_type)

    # Get records
    if record_type == "incomes":
        records = await db.get_incomes(callback.from_user.id)
        type_name = "доходов"
    elif record_type == "expenses":
        records = await db.get_expenses(callback.from_user.id)
        type_name = "расходов"
    elif record_type == "debts":
        records = await db.get_debts(callback.from_user.id, only_active=False)
        type_name = "долгов"
    else:
        await callback.answer("Неизвестный тип записи")
        return

    if not records:
        await callback.message.answer(
            f"📝 У вас нет записей {type_name}", reply_markup=get_main_keyboard()
        )
        await state.clear()
        return

    await callback.answer()
    await callback.message.answer(
        f"📝 <b>Выберите запись для редактирования:</b>\n\n"
        f"Показаны последние 10 записей {type_name}:",
        reply_markup=get_record_selection_keyboard(records, record_type),
    )
    await state.set_state(EditState.waiting_for_record_selection)


@router.callback_query(
    F.data.startswith("select_"), EditState.waiting_for_record_selection
)
async def select_record(callback: CallbackQuery, state: FSMContext):
    record_id = int(callback.data.split("_")[1])
    data = await state.get_data()
    record_type = data["record_type"]

    # Get record details
    record = await db.get_record_by_id(record_type, record_id, callback.from_user.id)
    if not record:
        await callback.answer("Запись не найдена")
        await state.clear()
        return

    await state.update_data(record_id=record_id, record=record)

    # Format record details
    if record_type == "incomes":
        _, amount, description, created_at = record
        details = (
            f"💰 <b>Доход</b>\n\n"
            f"Сумма: {format_amount(amount)}\n"
            f"Описание: {description or 'Нет'}\n"
            f"Дата: {created_at[:10]}"
        )
    elif record_type == "expenses":
        _, amount, reason, created_at = record
        details = (
            f"💸 <b>Расход</b>\n\n"
            f"Сумма: {format_amount(amount)}\n"
            f"Причина: {reason}\n"
            f"Дата: {created_at[:10]}"
        )
    elif record_type == "debts":
        _, person_name, amount, description, is_returned, debt_type, created_at = record
        status = "✅ Возвращён" if is_returned else "❌ Активен"
        type_label = "📥 Мне должны" if debt_type == "owe_me" else "📤 Я должен"
        details = (
            f"📋 <b>Долг</b>\n\n"
            f"Тип: {type_label}\n"
            f"Имя: {person_name}\n"
            f"Сумма: {format_amount(amount)}\n"
            f"Описание: {description or 'Нет'}\n"
            f"Статус: {status}\n"
            f"Дата: {created_at[:10]}"
        )
    else:
        details = "Неизвестный тип записи"

    await callback.answer()
    await callback.message.answer(
        f"{details}\n\n<b>Что хотите изменить?</b>",
        reply_markup=get_edit_field_keyboard(record_type),
    )
    await state.set_state(EditState.waiting_for_field_selection)


@router.callback_query(
    F.data.startswith("edit_"), EditState.waiting_for_field_selection
)
async def select_field(callback: CallbackQuery, state: FSMContext):
    field = callback.data.split("_")[
        1
    ]  # "amount", "description", "reason", "person", "all"
    await state.update_data(field=field)

    data = await state.get_data()
    record_type = data["record_type"]

    if field == "all":
        # Edit all fields
        if record_type == "incomes":
            prompt = "Введите новую сумму:"
        elif record_type == "expenses":
            prompt = "Введите новую сумму:"
        elif record_type == "debts":
            prompt = "Введите новую сумму:"
        else:
            prompt = "Введите новое значение:"
    elif field == "amount":
        prompt = "Введите новую сумму:"
    elif field == "description":
        prompt = "Введите новое описание:"
    elif field == "reason":
        prompt = "Введите новую причину:"
    elif field == "person":
        prompt = "Введите новое имя:"
    else:
        prompt = "Введите новое значение:"

    await callback.answer()
    await callback.message.answer(prompt)
    await state.set_state(EditState.waiting_for_new_value)


@router.message(EditState.waiting_for_new_value)
async def process_new_value(message: Message, state: FSMContext):
    data = await state.get_data()
    record_type = data["record_type"]
    record_id = data["record_id"]
    field = data["field"]
    record = data["record"]

    # Get old data for audit log
    if record_type == "incomes":
        _, old_amount, old_description, _ = record
        old_data = {"amount": old_amount, "description": old_description}
    elif record_type == "expenses":
        _, old_amount, old_reason, _ = record
        old_data = {"amount": old_amount, "reason": old_reason}
    elif record_type == "debts":
        _, old_person, old_amount, old_description, _, _, _ = record
        old_data = {
            "amount": old_amount,
            "person_name": old_person,
            "description": old_description,
        }
    else:
        old_data = {}

    try:
        if field == "amount" or (
            field == "all" and record_type in ["incomes", "expenses", "debts"]
        ):
            # Parse amount
            amount = float(message.text.replace(",", "."))
            if amount <= 0:
                await message.answer(
                    "Сумма должна быть положительной. Попробуйте ещё раз:"
                )
                return

            if field == "all":
                # Store amount and transition to step2
                await state.update_data(new_amount=amount)
                if record_type == "incomes":
                    await message.answer("Введите новое описание (или /skip для пропуска):")
                elif record_type == "expenses":
                    await message.answer("Введите новую причину:")
                elif record_type == "debts":
                    await message.answer("Введите новое имя:")
                await state.set_state(EditState.waiting_for_all_step2)
                return
            else:
                # Update only amount
                if record_type == "incomes":
                    await db.update_income(
                        message.from_user.id, record_id, amount=amount
                    )
                    new_data = {"amount": amount, "description": old_description}
                elif record_type == "expenses":
                    await db.update_expense(
                        message.from_user.id, record_id, amount=amount
                    )
                    new_data = {"amount": amount, "reason": old_reason}
                elif record_type == "debts":
                    await db.update_debt(message.from_user.id, record_id, amount=amount)
                    new_data = {
                        "amount": amount,
                        "person_name": old_person,
                        "description": old_description,
                    }

                # Log to audit
                await audit_service.log_action(
                    message.from_user.id,
                    record_type,
                    record_id,
                    "update",
                    old_data,
                    new_data,
                )

                await message.answer(
                    f"✅ <b>Сумма изменена!</b>\n\n"
                    f"Новая сумма: {format_amount(amount)}\n\n"
                    f"Нажми ↩️ Отменить для отката изменений",
                    reply_markup=get_main_keyboard(),
                )
                await state.clear()

        elif field == "description":
            description = message.text if message.text != "/skip" else None
            if record_type == "incomes":
                await db.update_income(
                    message.from_user.id, record_id, description=description
                )
                new_data = {"amount": old_amount, "description": description}
            elif record_type == "debts":
                await db.update_debt(
                    message.from_user.id, record_id, description=description
                )
                new_data = {
                    "amount": old_amount,
                    "person_name": old_person,
                    "description": description,
                }

            await audit_service.log_action(
                message.from_user.id,
                record_type,
                record_id,
                "update",
                old_data,
                new_data,
            )

            await message.answer(
                f"✅ <b>Описание изменено!</b>\n\n"
                f"Новое описание: {description or 'Нет'}\n\n"
                f"Нажми ↩️ Отменить для отката изменений",
                reply_markup=get_main_keyboard(),
            )
            await state.clear()

        elif field == "reason":
            reason = message.text
            await db.update_expense(message.from_user.id, record_id, reason=reason)
            new_data = {"amount": old_amount, "reason": reason}

            await audit_service.log_action(
                message.from_user.id,
                record_type,
                record_id,
                "update",
                old_data,
                new_data,
            )

            await message.answer(
                f"✅ <b>Причина изменена!</b>\n\n"
                f"Новая причина: {reason}\n\n"
                f"Нажми ↩️ Отменить для отката изменений",
                reply_markup=get_main_keyboard(),
            )
            await state.clear()

        elif field == "person":
            person_name = message.text
            await db.update_debt(
                message.from_user.id, record_id, person_name=person_name
            )
            new_data = {
                "amount": old_amount,
                "person_name": person_name,
                "description": old_description,
            }

            await audit_service.log_action(
                message.from_user.id,
                record_type,
                record_id,
                "update",
                old_data,
                new_data,
            )

            await message.answer(
                f"✅ <b>Имя изменено!</b>\n\n"
                f"Новое имя: {person_name}\n\n"
                f"Нажми ↩️ Отменить для отката изменений",
                reply_markup=get_main_keyboard(),
            )
            await state.clear()

    except ValueError:
        await message.answer("Некорректное значение. Попробуйте ещё раз:")


# ─────────────────────────────────────────────
# Обработчики шагов для edit_all
# ─────────────────────────────────────────────

@router.message(EditState.waiting_for_all_step2)
async def process_all_step2(message: Message, state: FSMContext):
    """Второй шаг edit_all: описание (incomes), причина (expenses), имя (debts)."""
    data = await state.get_data()
    record_type = data["record_type"]
    record_id = data["record_id"]
    record = data["record"]
    new_amount = data.get("new_amount")

    # Old data for audit
    if record_type == "incomes":
        _, old_amount, old_description, _ = record
        old_data = {"amount": old_amount, "description": old_description}
    elif record_type == "expenses":
        _, old_amount, old_reason, _ = record
        old_data = {"amount": old_amount, "reason": old_reason}
    elif record_type == "debts":
        _, old_person, old_amount, old_description, _, _, _ = record
        old_data = {
            "amount": old_amount,
            "person_name": old_person,
            "description": old_description,
        }
    else:
        return

    try:
        if record_type == "incomes":
            # Описание → завершаем
            description = message.text if message.text != "/skip" else None
            await db.update_income(
                message.from_user.id, record_id, amount=new_amount, description=description
            )
            new_data = {"amount": new_amount, "description": description}

            await audit_service.log_action(
                message.from_user.id, record_type, record_id, "update", old_data, new_data
            )

            await message.answer(
                f"✅ <b>Запись изменена!</b>\n\n"
                f"Сумма: {format_amount(new_amount)}\n"
                f"Описание: {description or 'Нет'}\n\n"
                f"Нажми ↩️ Отменить для отката изменений",
                reply_markup=get_main_keyboard(),
            )
            await state.clear()

        elif record_type == "expenses":
            # Причина → завершаем
            reason = message.text
            await db.update_expense(
                message.from_user.id, record_id, amount=new_amount, reason=reason
            )
            new_data = {"amount": new_amount, "reason": reason}

            await audit_service.log_action(
                message.from_user.id, record_type, record_id, "update", old_data, new_data
            )

            await message.answer(
                f"✅ <b>Запись изменена!</b>\n\n"
                f"Сумма: {format_amount(new_amount)}\n"
                f"Причина: {reason}\n\n"
                f"Нажми ↩️ Отменить для отката изменений",
                reply_markup=get_main_keyboard(),
            )
            await state.clear()

        elif record_type == "debts":
            # Имя → сохраняем и переходим к step3 (описание)
            person_name = message.text
            await state.update_data(new_person_name=person_name)
            await message.answer("Введите новое описание (или /skip для пропуска):")
            await state.set_state(EditState.waiting_for_all_step3)

    except ValueError:
        await message.answer("Некорректное значение. Попробуйте ещё раз:")


@router.message(EditState.waiting_for_all_step3)
async def process_all_step3(message: Message, state: FSMContext):
    """Третий шаг edit_all для debts: описание."""
    data = await state.get_data()
    record_id = data["record_id"]
    new_amount = data["new_amount"]
    new_person = data["new_person_name"]

    # Old data for audit
    _, old_person, old_amount, old_description, _, _, _ = data["record"]
    old_data = {
        "amount": old_amount,
        "person_name": old_person,
        "description": old_description,
    }

    description = message.text if message.text != "/skip" else None
    await db.update_debt(
        message.from_user.id, record_id,
        amount=new_amount, person_name=new_person, description=description
    )
    new_data = {
        "amount": new_amount,
        "person_name": new_person,
        "description": description,
    }

    await audit_service.log_action(
        message.from_user.id, "debts", record_id, "update", old_data, new_data
    )

    await message.answer(
        f"✅ <b>Долг изменён!</b>\n\n"
        f"Имя: {new_person}\n"
        f"Сумма: {format_amount(new_amount)}\n"
        f"Описание: {description or 'Нет'}\n\n"
        f"Нажми ↩️ Отменить для отката изменений",
        reply_markup=get_main_keyboard(),
    )
    await state.clear()
