from aiogram import Router, F
from aiogram.types import Message
from src.database.database import db
from src.keyboards.keyboards import get_main_keyboard
from src.utils.formatters import format_amount

router = Router()


@router.message(F.text == "📊 Баланс")
async def show_balance(message: Message):
    balance_data = await db.get_balance_detailed(message.from_user.id)

    # Build the message
    lines = ["📊 <b>Ваш баланс</b>\n"]

    # Basic balance
    lines.append(
        f"💰 <b>Основной баланс:</b> {format_amount(balance_data['basic_balance'])}"
    )
    lines.append(f"   Доходы: {format_amount(balance_data['total_income'])}")
    lines.append(f"   Расходы: {format_amount(balance_data['total_expense'])}")
    lines.append("")

    # Debts section
    if balance_data["owe_me_count"] > 0 or balance_data["i_owe_count"] > 0:
        lines.append("📋 <b>Долги:</b>")

        if balance_data["owe_me_count"] > 0:
            lines.append(
                f"   📥 Мне должны: +{format_amount(balance_data['owe_me_total'])} ({balance_data['owe_me_count']} активных)"
            )

        if balance_data["i_owe_count"] > 0:
            lines.append(
                f"   📤 Я должен: -{format_amount(balance_data['i_owe_total'])} ({balance_data['i_owe_count']} активных)"
            )

        lines.append("")

        # Real balance
        lines.append(
            f"💎 <b>Реальный баланс:</b> {format_amount(balance_data['real_balance'])}"
        )
        lines.append('   (основной + долги "мне должны" - долги "я должен")')
    else:
        lines.append("📋 <b>Долги:</b> Нет активных долгов")

    await message.answer("\n".join(lines), reply_markup=get_main_keyboard())
