from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from src.database.database import db
from src.keyboards.keyboards import (
    get_main_keyboard,
    get_record_type_keyboard,
    get_record_selection_keyboard,
    get_confirm_keyboard,
)
from src.services.audit_service import audit_service
from src.utils.formatters import format_amount

router = Router()


class DeleteState(StatesGroup):
    waiting_for_record_type = State()
    waiting_for_record_selection = State()
    waiting_for_confirmation = State()


@router.message(F.text == "🗑️ Удалить")
async def start_delete(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🗑️ <b>Удаление записи</b>\n\nВыберите тип записи для удаления:",
        reply_markup=get_record_type_keyboard(),
    )
    await state.set_state(DeleteState.waiting_for_record_type)


@router.callback_query(F.data.startswith("type_"), DeleteState.waiting_for_record_type)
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
        f"📝 <b>Выберите запись для удаления:</b>\n\n"
        f"Показаны последние 10 записей {type_name}:",
        reply_markup=get_record_selection_keyboard(records, record_type),
    )
    await state.set_state(DeleteState.waiting_for_record_selection)


@router.callback_query(
    F.data.startswith("select_"), DeleteState.waiting_for_record_selection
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
        details = (
            f"📋 <b>Долг</b>\n\n"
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
        f"{details}\n\n"
        f"⚠️ <b>Точно удалить эту запись?</b>\n"
        f"Вы сможете восстановить её через ↩️ Отменить",
        reply_markup=get_confirm_keyboard(),
    )
    await state.set_state(DeleteState.waiting_for_confirmation)


@router.callback_query(F.data == "confirm_yes", DeleteState.waiting_for_confirmation)
async def confirm_delete(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    record_type = data["record_type"]
    record_id = data["record_id"]
    record = data["record"]

    # Get old data for audit log
    if record_type == "incomes":
        _, amount, description, _ = record
        old_data = {"amount": amount, "description": description}
    elif record_type == "expenses":
        _, amount, reason, _ = record
        old_data = {"amount": amount, "reason": reason}
    elif record_type == "debts":
        _, person_name, amount, description, is_returned, debt_type, _ = record
        old_data = {
            "amount": amount,
            "person_name": person_name,
            "description": description,
            "is_returned": is_returned,
            "debt_type": debt_type,
        }
    else:
        old_data = {}

    # Soft delete
    await db.soft_delete_record(record_type, record_id, callback.from_user.id)

    # Log to audit
    await audit_service.log_action(
        callback.from_user.id, record_type, record_id, "delete", old_data, None
    )

    await callback.answer()
    await callback.message.answer(
        f"✅ <b>Запись удалена!</b>\n\nНажми ↩️ Отменить для восстановления",
        reply_markup=get_main_keyboard(),
    )
    await state.clear()


@router.callback_query(F.data == "confirm_no", DeleteState.waiting_for_confirmation)
async def cancel_delete(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await callback.message.answer(
        "❌ Удаление отменено", reply_markup=get_main_keyboard()
    )
    await state.clear()


@router.message(F.text == "↩️ Отменить")
async def undo_last_action(message: Message):
    success, msg = await audit_service.undo_last_action(message.from_user.id, db)

    if success:
        await message.answer(
            f"↩️ <b>Действие отменено!</b>\n\n{msg}",
            reply_markup=get_main_keyboard(),
        )
    else:
        await message.answer(
            f"❌ {msg}",
            reply_markup=get_main_keyboard(),
        )


@router.message(F.text == "📜 История изменений")
async def show_audit_history(message: Message):
    history = await audit_service.get_audit_history(message.from_user.id, limit=20)

    if not history:
        await message.answer(
            "📜 История изменений пуста",
            reply_markup=get_main_keyboard(),
        )
        return

    lines = ["📜 <b>История изменений:</b>\n"]

    type_names = {
        "incomes": "Доход",
        "expenses": "Расход",
        "debts": "Долг",
    }

    action_names = {
        "create": "Создан",
        "update": "Изменён",
        "delete": "Удалён",
    }

    for entry in history:
        record_type_name = type_names.get(entry["record_type"], entry["record_type"])
        action_name = action_names.get(entry["action"], entry["action"])
        created_at = entry["created_at"][:16].replace("T", " ")

        lines.append(f"• <b>{created_at}</b>")
        lines.append(f"  {action_name} {record_type_name} #{entry['record_id']}")

        if entry["action"] == "update" and entry["old_data"] and entry["new_data"]:
            old = entry["old_data"]
            new = entry["new_data"]

            if "amount" in old and old["amount"] != new.get("amount"):
                lines.append(
                    f"  Сумма: {format_amount(old['amount'])} → {format_amount(new['amount'])}"
                )

            if entry["record_type"] == "incomes" and "description" in old:
                if old.get("description") != new.get("description"):
                    lines.append(
                        f"  Описание: {old.get('description') or 'Нет'} → {new.get('description') or 'Нет'}"
                    )

            if entry["record_type"] == "expenses" and "reason" in old:
                if old.get("reason") != new.get("reason"):
                    lines.append(
                        f"  Причина: {old.get('reason')} → {new.get('reason')}"
                    )

            if entry["record_type"] == "debts" and "person_name" in old:
                if old.get("person_name") != new.get("person_name"):
                    lines.append(
                        f"  Имя: {old.get('person_name')} → {new.get('person_name')}"
                    )

        elif entry["action"] == "delete" and entry["old_data"]:
            old = entry["old_data"]
            if "amount" in old:
                lines.append(f"  Сумма: {format_amount(old['amount'])}")

        lines.append("")

    text = "\n".join(lines)
    await message.answer(text, reply_markup=get_main_keyboard())
