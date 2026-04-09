from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, FSInputFile
from aiogram.fsm.context import FSMContext
from src.database.database import db
from src.keyboards.keyboards import get_main_keyboard
from src.services.export_service import export_service

router = Router()


@router.message(F.text == "📤 Экспорт")
async def start_export(message: Message):
    await message.answer(
        "📤 <b>Экспорт данных</b>\n\n"
        "Выберите формат экспорта:\n\n"
        "📗 Excel - таблицы с данными (несколько листов)\n"
        "📄 PDF - красивый отчет с таблицами\n"
        "💾 Бэкап - копия базы данных",
        reply_markup=get_export_keyboard(),
    )


@router.callback_query(F.data == "export_excel")
async def export_excel(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer("⏳ Генерирую Excel файл...")

    try:
        # Get all data
        data = await db.get_all_data_for_export(callback.from_user.id)

        # Generate Excel
        filepath = await export_service.export_to_excel(
            callback.from_user.id, data["incomes"], data["expenses"], data["debts"]
        )

        # Send file
        file = FSInputFile(filepath)
        await callback.message.answer_document(
            file,
            caption="✅ <b>Excel файл готов!</b>\n\nВ файле несколько листов:\n- Сводка\n- Доходы\n- Расходы\n- Долги",
        )

        await callback.message.answer(
            "Файл успешно экспортирован!", reply_markup=get_main_keyboard()
        )

    except Exception as e:
        await callback.message.answer(
            f"❌ Ошибка при экспорте: {str(e)}", reply_markup=get_main_keyboard()
        )


@router.callback_query(F.data == "export_pdf")
async def export_pdf(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer("⏳ Генерирую PDF отчет...")

    try:
        # Get all data
        data = await db.get_all_data_for_export(callback.from_user.id)

        # Generate PDF
        filepath = await export_service.export_to_pdf(
            callback.from_user.id, data["incomes"], data["expenses"], data["debts"]
        )

        # Send file
        file = FSInputFile(filepath)
        await callback.message.answer_document(
            file,
            caption="✅ <b>PDF отчет готов!</b>\n\nОтчет содержит:\n- Сводку по финансам\n- Топ-10 доходов\n- Топ-10 расходов\n- Активные долги",
        )

        await callback.message.answer(
            "Отчет успешно создан!", reply_markup=get_main_keyboard()
        )

    except Exception as e:
        await callback.message.answer(
            f"❌ Ошибка при создании отчета: {str(e)}", reply_markup=get_main_keyboard()
        )


@router.callback_query(F.data == "export_backup")
async def export_backup(callback: CallbackQuery):
    await callback.answer()
    await callback.message.answer("⏳ Создаю бэкап базы данных...")

    try:
        # Create backup
        filepath = await export_service.create_backup()

        # Send file
        file = FSInputFile(filepath)
        await callback.message.answer_document(
            file,
            caption="✅ <b>Бэкап создан!</b>\n\nЭто полная копия вашей базы данных.\nСохраните файл в надежном месте.",
        )

        await callback.message.answer(
            "Бэкап успешно создан!", reply_markup=get_main_keyboard()
        )

    except Exception as e:
        await callback.message.answer(
            f"❌ Ошибка при создании бэкапа: {str(e)}", reply_markup=get_main_keyboard()
        )


def get_export_keyboard():
    """Keyboard for export options."""
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📗 Экспорт в Excel", callback_data="export_excel"
                )
            ],
            [InlineKeyboardButton(text="📄 Отчет в PDF", callback_data="export_pdf")],
            [InlineKeyboardButton(text="💾 Бэкап БД", callback_data="export_backup")],
        ]
    )
    return keyboard
