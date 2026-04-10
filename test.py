from src.database.database import Database
import asyncio
import os

DB_PATH = "data/test_debts.db"


async def setup():
    """Создание чистой БД перед тестами."""
    os.makedirs("data", exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    db = Database()
    db.db_path = DB_PATH
    await db.initialize()
    return db


def fmt_result(is_updated: bool, is_returned: bool, amount: float, name: str, debt_id: int) -> str:
    if is_returned:
        status = "return"
    elif is_updated:
        status = "update"
    else:
        status = "add"
    return f"status={status}, amount={amount}, name={name}, id={debt_id}"


async def test_1_add_new_debt_owe_me(db: Database):
    """1. Добавление нового долга (мне должны)."""
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Алиса", amount=1000, description="За обед", debt_type="owe_me"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=add, amount=1000, name=Алиса, id=1", f"FAIL: {result}"
    print("✅ test_1: Новый долг owe_me — PASS")


async def test_2_add_new_debt_i_owe(db: Database):
    """2. Добавление нового долга (я должен)."""
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Боб", amount=500, description="За такси", debt_type="i_owe"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=add, amount=500, name=Боб, id=2", f"FAIL: {result}"
    print("✅ test_2: Новый долг i_owe — PASS")


async def test_3_update_same_type_increases(db: Database):
    """3. Обновление долга того же типа — сумма увеличивается (был баг)."""
    # existing: Алиса owe_me=1000, добавляем owe_me=300 → 1300
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Алиса", amount=300, description="За кофе", debt_type="owe_me"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=update, amount=1300.0, name=Алиса, id=1", f"FAIL: {result}"
    print("✅ test_3: Обновление долга того же типа +300 → 1300 — PASS")


async def test_4_add_negative_inline_same_type(db: Database):
    """4. Inline: добавил долг того же типа с negative=True — сумма должна вырасти.
    БЫЛО (баг): 50 + (-50) = 0 → возврат.
    СТАЛО: 50 + 50 = 100.
    """
    # Создаём долг i_owe=50
    await db.add_debt(user_id=1, person_name="тест", amount=50, debt_type="i_owe")
    # Inline: negative=True, debt_type=i_owe, amount=50 → должен стать 100
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="тест", amount=50, description="без описания",
        debt_type="i_owe", negative=True
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=update, amount=100.0, name=тест, id=3", f"FAIL: {result}"
    assert is_returned is False, f"FAIL: не должен быть возвращён"
    print("✅ test_4: Inline negative + тот же тип → 100 (не возврат!) — PASS")


async def test_5_return_debt_opposite_type_zero(db: Database):
    """5. Гашение долга через противоположный тип: owe_me=400 + owe_me=-400 → возврат."""
    # Добавим долг owe_me=400
    await db.add_debt(user_id=1, person_name="Чарли", amount=400, debt_type="owe_me")
    # Гашение: передаём i_owe=400 → разные типы → вычитание
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Чарли", amount=400, description="Вернул", debt_type="i_owe"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    # 400 (owe_me) + (-400) (i_owe) = 0 → возврат
    assert result == "status=return, amount=0.0, name=Чарли, id=4", f"FAIL: {result}"
    assert is_returned is True
    print("✅ test_5: Гашение долга через противоположный тип → возврат — PASS")


async def test_6_switch_type_cross_zero(db: Database):
    """6. Переход через ноль: owe_me=100 + i_owe=200 → switch к i_owe=100."""
    await db.add_debt(user_id=1, person_name="Дейв", amount=100, debt_type="owe_me")
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Дейв", amount=200, debt_type="i_owe"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=update, amount=100.0, name=Дейв, id=5", f"FAIL: {result}"
    debts = await db.get_debts(user_id=1, only_active=True)
    dave = next((d for d in debts if d[1] == "Дейв"), None)
    assert dave[5] == "i_owe", f"FAIL: тип должен быть i_owe, а не {dave[5]}"
    assert dave[2] == 100.0
    print("✅ test_6: Переход через ноль → смена типа, сумма=100 — PASS")


async def test_7_switch_type_back_via_cross_zero(db: Database):
    """7. Обратная смена типа: i_owe=300 + owe_me=500 → owe_me=200."""
    await db.add_debt(user_id=1, person_name="Ева", amount=300, debt_type="i_owe")
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Ева", amount=500, debt_type="owe_me"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=update, amount=200.0, name=Ева, id=6", f"FAIL: {result}"
    debts = await db.get_debts(user_id=1, only_active=True)
    eva = next((d for d in debts if d[1] == "Ева"), None)
    assert eva[5] == "owe_me", f"FAIL: тип должен быть owe_me, а не {eva[5]}"
    assert eva[2] == 200.0
    print("✅ test_7: Смена i_owe→owe_me через ноль, сумма=200 — PASS")


async def test_8_negative_amount_no_existing(db: Database):
    """8. Отрицательный amount без существующего долга → abs()."""
    is_updated, is_returned, amount, name, debt_id = await db.add_debt(
        user_id=1, person_name="Фрэнк", amount=-600, debt_type="owe_me"
    )
    result = fmt_result(is_updated, is_returned, amount, name, debt_id)
    assert result == "status=add, amount=600, name=Фрэнк, id=7", f"FAIL: {result}"
    print("✅ test_8: Отрицательный amount без долга → abs() — PASS")


async def test_9_switch_debt_type_direct(db: Database):
    """9. Прямой вызов switch_deb_type."""
    _, _, _, _, debt_id = await db.add_debt(user_id=1, person_name="Грейс", amount=200, debt_type="owe_me")
    dtype = await db.get_debt_type(debt_id)
    assert dtype == "owe_me"

    await db.switch_deb_type(debt_id)

    dtype_after = await db.get_debt_type(debt_id)
    assert dtype_after == "i_owe"
    print("✅ test_9: switch_deb_type напрямую — PASS")


async def test_10_merge_descriptions(db: Database):
    """10. При обновлении долга описания объединяются."""
    _, _, _, _, debt_id = await db.add_debt(user_id=1, person_name="Генри", amount=100, description="Первое", debt_type="owe_me")
    is_updated, _, _, _, _ = await db.add_debt(
        user_id=1, person_name="Генри", amount=50, description="Второе", debt_type="owe_me"
    )
    assert is_updated is True
    debts = await db.get_debts(user_id=1, only_active=True)
    henry = next((d for d in debts if d[1] == "Генри"), None)
    assert "Первое" in henry[3] and "Второе" in henry[3], f"FAIL: desc={henry[3]}"
    print("✅ test_10: Объединение описаний — PASS")


async def test_11_get_debt_type(db: Database):
    """11. get_debt_type возвращает корректный тип."""
    debts = await db.get_debts(user_id=1, only_active=True)
    test_debt_id = debts[0][0]
    debt_type = await db.get_debt_type(test_debt_id)
    assert debt_type is not None
    print(f"✅ test_11: get_debt_type({test_debt_id}) = '{debt_type}' — PASS")


async def main():
    db = await setup()

    await test_1_add_new_debt_owe_me(db)
    await test_2_add_new_debt_i_owe(db)
    await test_3_update_same_type_increases(db)
    await test_4_add_negative_inline_same_type(db)
    await test_5_return_debt_opposite_type_zero(db)
    await test_6_switch_type_cross_zero(db)
    await test_7_switch_type_back_via_cross_zero(db)
    await test_8_negative_amount_no_existing(db)
    await test_9_switch_debt_type_direct(db)
    await test_10_merge_descriptions(db)
    await test_11_get_debt_type(db)

    print("\n🎉 Все 11 тестов прошли!")


asyncio.run(main())
