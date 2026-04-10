import re
import json
from aiogram import Router, F
from aiogram.types import (
    InlineQuery,
    InlineQueryResultArticle,
    InputTextMessageContent,
    CallbackQuery,
)
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from src.database.database import db
from src.utils.formatters import format_amount

router = Router()

# Паттерны для распознавания команд
PATTERN_ADD_OWE_ME = r"^\+(\d+(?:[.,]\d+)?)\s+(.+?)(?:\s+(.+))?$"
PATTERN_ADD_I_OWE = r"^-(\d+(?:[.,]\d+)?)\s+(.+?)(?:\s+(.+))?$"
PATTERN_VIEW_DEBTS = r"^долг[иа]?$"
PATTERN_MARK_RETURNED = r"^вернул\s+(.+)$"

DEBT_TYPE_LABELS = {
    "owe_me": "мне должен",
    "i_owe": "я должен",
}

DEBT_TYPE_EMOJI = {
    "owe_me": "📥",
    "i_owe": "📤",
}


def parse_amount(amount_str: str) -> float:
    """Парсинг суммы с поддержкой запятой и точки."""
    return float(amount_str.replace(",", "."))


@router.inline_query()
async def handle_inline_query(inline_query: InlineQuery):
    """Обработчик всех inline запросов."""
    query = inline_query.query.strip()
    user_id = inline_query.from_user.id
    results = []

    # Пустой запрос - показываем подсказки
    if not query:
        results = [
            InlineQueryResultArticle(
                id="help_1",
                title="💡 Добавить долг: мне должны",
                description="Формат: +100 Иван за обед",
                input_message_content=InputTextMessageContent(
                    message_text="💡 Используйте формат:\n\n"
                    "📥 <b>+100 Иван за обед</b> — добавить долг (мне должны)\n"
                    "📤 <b>-50 Петр за такси</b> — добавить долг (я должен)\n"
                    "📋 <b>долги</b> — показать все активные долги\n"
                    "✅ <b>вернул Иван</b> — отметить долг возвращенным"
                ),
            ),
            InlineQueryResultArticle(
                id="help_2",
                title="💡 Добавить долг: я должен",
                description="Формат: -50 Петр за такси",
                input_message_content=InputTextMessageContent(
                    message_text="💡 Используйте формат:\n\n"
                    "📥 <b>+100 Иван за обед</b> — добавить долг (мне должны)\n"
                    "📤 <b>-50 Петр за такси</b> — добавить долг (я должен)\n"
                    "📋 <b>долги</b> — показать все активные долги\n"
                    "✅ <b>вернул Иван</b> — отметить долг возвращенным"
                ),
            ),
            InlineQueryResultArticle(
                id="help_3",
                title="💡 Показать все долги",
                description="Команда: долги",
                input_message_content=InputTextMessageContent(
                    message_text="💡 Используйте формат:\n\n"
                    "📥 <b>+100 Иван за обед</b> — добавить долг (мне должны)\n"
                    "📤 <b>-50 Петр за такси</b> — добавить долг (я должен)\n"
                    "📋 <b>долги</b> — показать все активные долги\n"
                    "✅ <b>вернул Иван</b> — отметить долг возвращенным"
                ),
            ),
        ]
    # Добавление долга: мне должны (+)
    elif match := re.match(PATTERN_ADD_OWE_ME, query, re.IGNORECASE):
        amount_str, person_name, description = match.groups()
        try:
            amount = parse_amount(amount_str)
            description = description if description else "без описания"

            # Сохраняем данные временно
            temp_data = json.dumps({
                "a": amount,
                "p": person_name,
                "d": description,
                "n": False, # число положительное
                "t": "owe_me"
            })
            temp_id = await db.save_inline_temp_data(user_id, temp_data)

            # Создаем клавиатуру с кнопкой подтверждения
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="✅ Подтвердить добавление",
                            callback_data=f"iadd_{temp_id}",
                        )
                    ]
                ]
            )

            results = [
                InlineQueryResultArticle(
                    id=f"add_owe_me_{user_id}_{amount}",
                    title=f"📥 Добавить: {person_name} должен вам {format_amount(amount)}",
                    description=f"Описание: {description}",
                    input_message_content=InputTextMessageContent(
                        message_text=f"❓ <b>Добавить/Обновить долг?</b>\n\n"
                        f"📥 <b>Мне должен:</b> {person_name}\n"
                        f"💰 <b>Сумма:</b> {format_amount(amount)}\n"
                        f"📝 <b>Описание:</b> {description}\n\n"
                        f"Нажмите кнопку ниже для подтверждения."
                    ),
                    reply_markup=keyboard
                )
            ]
        except ValueError:
            results = [
                InlineQueryResultArticle(
                    id="error_amount",
                    title="❌ Ошибка: некорректная сумма",
                    description="Используйте формат: +100 Иван за обед",
                    input_message_content=InputTextMessageContent(
                        message_text="❌ Некорректная сумма. Используйте формат:\n\n"
                        "<b>+100 Иван за обед</b>"
                    ),
                )
            ]

    # Добавление долга: я должен (-)
    elif match := re.match(PATTERN_ADD_I_OWE, query, re.IGNORECASE):
        amount_str, person_name, description = match.groups()
        try:
            amount = parse_amount(amount_str)
            description = description if description else "без описания"

            # Сохраняем данные временно
            temp_data = json.dumps({
                "a": amount,
                "p": person_name,
                "d": description,
                "n": True, # число отрицательное
                "t": "i_owe"
            })
            temp_id = await db.save_inline_temp_data(user_id, temp_data)

            # Создаем клавиатуру с кнопкой подтверждения
            keyboard = InlineKeyboardMarkup(
                inline_keyboard=[
                    [
                        InlineKeyboardButton(
                            text="✅ Подтвердить добавление",
                            callback_data=f"iadd_{temp_id}",
                        )
                    ]
                ]
            )

            results = [
                InlineQueryResultArticle(
                    id=f"add_i_owe_{user_id}_{amount}",
                    title=f"📤 Добавить: вы должны {person_name} {format_amount(amount)}",
                    description=f"Описание: {description}",
                    input_message_content=InputTextMessageContent(
                        message_text=f"❓ <b>Добавить/Обновить долг?</b>\n\n"
                        f"📤 <b>Я должен:</b> {person_name}\n"
                        f"💰 <b>Сумма:</b> {format_amount(amount)}\n"
                        f"📝 <b>Описание:</b> {description}\n\n"
                        f"Нажмите кнопку ниже для подтверждения."
                    ),
                    reply_markup=keyboard
                )
            ]
        except ValueError:
            results = [
                InlineQueryResultArticle(
                    id="error_amount",
                    title="❌ Ошибка: некорректная сумма",
                    description="Используйте формат: -50 Петр за такси",
                    input_message_content=InputTextMessageContent(
                        message_text="❌ Некорректная сумма. Используйте формат:\n\n"
                        "<b>-50 Петр за такси</b>"
                    ),
                )
            ]

    # Просмотр всех долгов
    elif re.match(PATTERN_VIEW_DEBTS, query, re.IGNORECASE):
        aggregated = await db.get_debts_aggregated(user_id, only_active=True)
        # Фильтруем только тех, у кого есть активные долги
        active_aggregated = []
        for person_name, net_amount, debts in aggregated:
            has_active = any(not d[4] for d in debts)
            if has_active:
                active_aggregated.append((person_name, net_amount, debts))

        if not active_aggregated:
            results = [
                InlineQueryResultArticle(
                    id="no_debts",
                    title="✅ У вас нет активных долгов",
                    description="Все долги возвращены или не добавлены",
                    input_message_content=InputTextMessageContent(
                        message_text="✅ <b>У вас нет активных долгов!</b>\n\n"
                        "Все долги возвращены или вы ещё не добавили ни одного долга."
                    ),
                )
            ]
        else:
            # Формируем сообщение с агрегированными долгами
            lines = ["📋 <b>Активные долги:</b>\n"]
            total_active = 0
            total_count = 0

            for person_name, net_amount, debts in active_aggregated:
                if net_amount > 0:
                    emoji = "📥"
                    label = "мне должен"
                    total_active += net_amount
                elif net_amount < 0:
                    emoji = "📤"
                    label = "я должен"
                    total_active += abs(net_amount)
                else:
                    emoji = "✅"
                    label = "рассчитались"

                lines.append(f"{emoji} <b>{person_name}</b> — {format_amount(abs(net_amount))} ({label})")
                total_count += 1

            lines.append(f"\n<b>Итого:</b> {format_amount(total_active)}")

            message_text = "\n".join(lines)

            results = [
                InlineQueryResultArticle(
                    id=f"view_debts_{user_id}",
                    title=f"📋 Активные долги ({total_count} чел.)",
                    description=f"Итого: {format_amount(total_active)}",
                    input_message_content=InputTextMessageContent(
                        message_text=message_text
                    ),
                )
            ]

    # Отметить долг возвращенным
    elif match := re.match(PATTERN_MARK_RETURNED, query, re.IGNORECASE):
        person_name = match.group(1).strip()

        # Ищем все активные долги с этим именем
        all_debts = await db.get_debts(user_id, only_active=True)
        matching_debts = [
            debt
            for debt in all_debts
            if person_name.lower() in debt[1].lower()  # debt[1] = person_name
        ]

        if not matching_debts:
            results = [
                InlineQueryResultArticle(
                    id="no_matching_debts",
                    title=f"❌ Долги с именем '{person_name}' не найдены",
                    description="Проверьте правильность имени",
                    input_message_content=InputTextMessageContent(
                        message_text=f"❌ <b>Долги не найдены</b>\n\n"
                        f"Не найдено активных долгов с именем '<b>{person_name}</b>'.\n"
                        f"Проверьте правильность имени или используйте команду <b>долги</b> для просмотра всех долгов."
                    ),
                )
            ]
        else:
            # Показываем все найденные долги с кнопками для возврата
            for debt in matching_debts:
                (
                    debt_id,
                    person,
                    amount,
                    description,
                    is_returned,
                    debt_type,
                    created_at,
                ) = debt
                emoji = DEBT_TYPE_EMOJI.get(debt_type, "📋")
                label = DEBT_TYPE_LABELS.get(debt_type, "долг")

                keyboard = InlineKeyboardMarkup(
                    inline_keyboard=[
                        [
                            InlineKeyboardButton(
                                text="✅ Подтвердить возврат",
                                callback_data=f"inline_return_{debt_id}",
                            )
                        ]
                    ]
                )

                results.append(
                    InlineQueryResultArticle(
                        id=f"return_{debt_id}",
                        title=f"{emoji} Отметить возвращенным: {person} — {format_amount(amount)}",
                        description=f"{label} | {description or 'без описания'}",
                        input_message_content=InputTextMessageContent(
                            message_text=f"❓ <b>Отметить долг возвращенным?</b>\n\n"
                            f"{emoji} <b>{label.capitalize()}:</b> {person}\n"
                            f"💰 <b>Сумма:</b> {format_amount(amount)}\n"
                            f"📝 <b>Описание:</b> {description or 'без описания'}\n\n"
                            f"Нажмите кнопку ниже для подтверждения."
                        ),
                        reply_markup=keyboard,
                    )
                )

    # Неизвестная команда
    else:
        results = [
            InlineQueryResultArticle(
                id="unknown_command",
                title="❓ Неизвестная команда",
                description="Нажмите для просмотра доступных команд",
                input_message_content=InputTextMessageContent(
                    message_text="💡 <b>Доступные команды:</b>\n\n"
                    "📥 <b>+100 Иван за обед</b> — добавить долг (мне должны)\n"
                    "📤 <b>-50 Петр за такси</b> — добавить долг (я должен)\n"
                    "📋 <b>долги</b> — показать все активные долги\n"
                    "✅ <b>вернул Иван</b> — отметить долг возвращенным"
                ),
            )
        ]

    await inline_query.answer(results, cache_time=1)


@router.callback_query(F.data.startswith("iadd_"))
async def handle_inline_add_debt(callback: CallbackQuery):
    """Обработчик добавления долга из inline режима."""
    user_id = callback.from_user.id

    print(f"DEBUG: Получен callback: {callback.data}")

    # Извлекаем ID временных данных из callback_data
    # Формат: iadd_{temp_id}
    temp_id_str = callback.data.replace("iadd_", "")

    try:
        temp_id = int(temp_id_str)
    except ValueError:
        print(f"DEBUG: Некорректный ID: {temp_id_str}")
        await callback.answer("❌ Ошибка данных", show_alert=True)
        return

    print(f"DEBUG: ID временных данных: {temp_id}")

    # Получаем данные из БД
    temp_data_str = await db.get_inline_temp_data(temp_id, user_id)

    if not temp_data_str:
        print(f"DEBUG: Данные не найдены для ID {temp_id}")
        await callback.answer("❌ Данные устарели, попробуйте снова", show_alert=True)
        return

    print(f"DEBUG: Получены данные: {temp_data_str}")

    # Декодируем JSON
    try:
        data = json.loads(temp_data_str)
    except json.JSONDecodeError as e:
        print(f"DEBUG: Ошибка декодирования JSON: {e}")
        await callback.answer("❌ Ошибка декодирования данных", show_alert=True)
        return

    print(f"DEBUG: Декодированные данные: {data}")

    try:
        amount = data["a"]
        person_name = data["p"]
        description = data["d"]
        debt_type = data["t"]
        negative = data["n"]

        # Добавляем долг в БД (или обновляем существующий)
        # negative передаём отдельно — add_debt сам решит как применить
        desc_to_save = None if description == "без описания" else description
        is_updated, is_returned, final_amount, _, debt_id = await db.add_debt(
            user_id, person_name, amount, desc_to_save, debt_type, negative
        )

        # Удаляем временные данные
        await db.delete_inline_temp_data(temp_id, user_id)
        # Определяем эмодзи и текст
        if await db.get_debt_type(debt_id) == "owe_me":
            emoji = "📥"
            label = "Мне должен"
        else:
            emoji = "📤"
            label = "Я должен"

        if is_returned is True:
            title = "✅ <b>Долг возвращен!</b>"
            amount_line = f"💵 <b>Общая сумма</b>: {format_amount(final_amount)}"      
            answer = "✅ Долг возвращен!"
        elif is_updated is True:
            title = "✅ <b>Долг обновлён!</b>"
            amount_line = f"💵 <b>Общая сумма</b>: {format_amount(final_amount)}"
            answer = "✅ Долг обновлён!"
        else:
            title = "✅ <b>Долг добавлен!</b>"
            amount_line = f"💵 <b>Сумма</b>: {format_amount(final_amount)}"
            answer = "✅ Долг добавлен!"

        # Обновляем сообщение (для inline используется inline_message_id)
        if callback.inline_message_id:
            await callback.bot.edit_message_text(
                inline_message_id=callback.inline_message_id,
                text=f"{title}\n\n"
                f"{emoji} <b>{label}:</b> {person_name}\n"
                f"{amount_line}\n"
                f"📝 <b>Описание:</b> {description}",
                reply_markup=None,
            )
        else:
            # Обычное сообщение
            await callback.message.edit_text(
                f"{title}\n\n"
                f"{emoji} <b>{label}:</b> {person_name}\n"
                f"{amount_line}\n"
                f"📝 <b>Описание:</b> {description}",
                reply_markup=None,
            )

        await callback.answer(answer)
    except Exception as e:
        await callback.answer(f"❌ Ошибка: {str(e)}", show_alert=True)


@router.callback_query(F.data.startswith("inline_return_"))
async def handle_inline_return_debt(callback: CallbackQuery):
    """Обработчик подтверждения возврата долга из inline режима."""
    debt_id = int(callback.data.split("_")[-1])
    user_id = callback.from_user.id

    # Получаем информацию о долге перед возвратом
    debt = await db.get_record_by_id("debts", debt_id, user_id)

    if not debt:
        await callback.answer("❌ Долг не найден или уже возвращен", show_alert=True)
        return

    # Отмечаем долг возвращенным
    await db.mark_debt_returned(debt_id, user_id)

    (
        debt_id_val,
        person_name,
        amount,
        description,
        is_returned,
        debt_type,
        created_at,
    ) = debt
    emoji = DEBT_TYPE_EMOJI.get(debt_type, "📋")

    # Обновляем сообщение (для inline используется inline_message_id)
    if callback.inline_message_id:
        # Inline сообщение - используем bot.edit_message_text
        await callback.bot.edit_message_text(
            inline_message_id=callback.inline_message_id,
            text=f"✅ <b>Долг отмечен возвращенным!</b>\n\n"
            f"{emoji} <b>Человек:</b> {person_name}\n"
            f"💰 <b>Сумма:</b> {format_amount(amount)}\n"
            f"📝 <b>Описание:</b> {description or 'без описания'}",
            reply_markup=None,
        )
    else:
        # Обычное сообщение
        await callback.message.edit_text(
            f"✅ <b>Долг отмечен возвращенным!</b>\n\n"
            f"{emoji} <b>Человек:</b> {person_name}\n"
            f"💰 <b>Сумма:</b> {format_amount(amount)}\n"
            f"📝 <b>Описание:</b> {description or 'без описания'}",
            reply_markup=None,
        )

    await callback.answer("✅ Долг возвращен!")
