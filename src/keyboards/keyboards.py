from aiogram.types import (
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    ReplyKeyboardMarkup,
    KeyboardButton,
)
from src.utils.formatters import format_amount


def get_main_keyboard() -> ReplyKeyboardMarkup:
    """Main menu keyboard."""
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="💰 Доход"), KeyboardButton(text="💸 Расход")],
            [KeyboardButton(text="📋 Долги"), KeyboardButton(text="📊 Баланс")],
            [
                KeyboardButton(text="📝 История доходов"),
                KeyboardButton(text="📝 История расходов"),
            ],
            [KeyboardButton(text="✏️ Редактировать"), KeyboardButton(text="🗑️ Удалить")],
            [
                KeyboardButton(text="📜 История изменений"),
                KeyboardButton(text="↩️ Отменить"),
            ],
            #[KeyboardButton(text="📤 Экспорт")],
        ],
        resize_keyboard=True,
    )
    return keyboard


def get_amount_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for amount input hint."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Введите сумму числом", callback_data="hint_amount"
                )
            ]
        ]
    )
    return keyboard


def get_debt_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for debt actions."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📥 Мне должны", callback_data="debt_add_owe_me"
                )
            ],
            [InlineKeyboardButton(text="📤 Я должен", callback_data="debt_add_i_owe")],
            [
                InlineKeyboardButton(
                    text="✅ Отметить возвращённым", callback_data="debt_return"
                )
            ],
            [InlineKeyboardButton(text="👀 Все долги", callback_data="debt_all")],
        ]
    )
    return keyboard


def get_debt_selection_keyboard(debts: list) -> InlineKeyboardMarkup:
    """Keyboard for selecting a debt to mark as returned."""
    buttons = []
    for debt_id, person_name, amount, *_ in debts:
        text = f"{person_name} — {format_amount(amount)}"
        buttons.append(
            [InlineKeyboardButton(text=text, callback_data=f"debt_mark_{debt_id}")]
        )

    if not buttons:
        buttons.append(
            [InlineKeyboardButton(text="Нет активных долгов", callback_data="no_debts")]
        )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_cancel_keyboard() -> InlineKeyboardMarkup:
    """Keyboard with cancel button."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")]
        ]
    )
    return keyboard


def get_record_type_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for selecting record type (income/expense/debt)."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="💰 Доход", callback_data="type_incomes")],
            [InlineKeyboardButton(text="💸 Расход", callback_data="type_expenses")],
            [InlineKeyboardButton(text="📋 Долг", callback_data="type_debts")],
        ]
    )
    return keyboard


def get_record_selection_keyboard(
    records: list, record_type: str
) -> InlineKeyboardMarkup:
    """Keyboard for selecting a specific record to edit/delete."""
    buttons = []
    for record in records[:10]:  # Limit to 10 records
        if record_type == "incomes":
            record_id, amount, description, created_at = record
            text = f"{format_amount(amount)} - {description or 'Без описания'} ({created_at[:10]})"
        elif record_type == "expenses":
            record_id, amount, reason, created_at = record
            text = f"{format_amount(amount)} - {reason} ({created_at[:10]})"
        elif record_type == "debts":
            (
                record_id,
                person_name,
                amount,
                description,
                is_returned,
                debt_type,
                created_at,
            ) = record
            text = f"{person_name} - {format_amount(amount)} ({created_at[:10]})"
        else:
            continue

        buttons.append(
            [InlineKeyboardButton(text=text, callback_data=f"select_{record_id}")]
        )

    if not buttons:
        buttons.append(
            [InlineKeyboardButton(text="Нет записей", callback_data="no_records")]
        )

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_edit_field_keyboard(record_type: str) -> InlineKeyboardMarkup:
    """Keyboard for selecting which field to edit."""
    if record_type == "incomes":
        buttons = [
            [InlineKeyboardButton(text="💰 Сумма", callback_data="edit_amount")],
            [
                InlineKeyboardButton(
                    text="📝 Описание", callback_data="edit_description"
                )
            ],
            [InlineKeyboardButton(text="✏️ Всё", callback_data="edit_all")],
        ]
    elif record_type == "expenses":
        buttons = [
            [InlineKeyboardButton(text="💸 Сумма", callback_data="edit_amount")],
            [InlineKeyboardButton(text="📝 Причина", callback_data="edit_reason")],
            [InlineKeyboardButton(text="✏️ Всё", callback_data="edit_all")],
        ]
    elif record_type == "debts":
        buttons = [
            [InlineKeyboardButton(text="💰 Сумма", callback_data="edit_amount")],
            [InlineKeyboardButton(text="👤 Имя", callback_data="edit_person")],
            [
                InlineKeyboardButton(
                    text="📝 Описание", callback_data="edit_description"
                )
            ],
            [InlineKeyboardButton(text="✏️ Всё", callback_data="edit_all")],
        ]
    else:
        buttons = []

    return InlineKeyboardMarkup(inline_keyboard=buttons)


def get_confirm_keyboard() -> InlineKeyboardMarkup:
    """Keyboard for confirmation."""
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да", callback_data="confirm_yes")],
            [InlineKeyboardButton(text="❌ Нет", callback_data="confirm_no")],
        ]
    )
    return keyboard
