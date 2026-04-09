import pytest
import pytest_asyncio
import asyncio
import os
from src.database.database import Database


@pytest_asyncio.fixture
async def db():
    """Create a test database instance."""
    test_db = Database()
    test_db.db_path = "./data/test_cash_bot.db"
    await test_db.initialize()
    yield test_db
    # Cleanup
    if os.path.exists(test_db.db_path):
        os.remove(test_db.db_path)


@pytest.mark.asyncio
async def test_add_income(db):
    await db.add_income(user_id=12345, amount=1000.0, description="Test income")
    incomes = await db.get_incomes(user_id=12345)
    assert len(incomes) == 1
    assert incomes[0][1] == 1000.0


@pytest.mark.asyncio
async def test_add_expense(db):
    await db.add_expense(user_id=12345, amount=500.0, reason="Test expense")
    expenses = await db.get_expenses(user_id=12345)
    assert len(expenses) == 1
    assert expenses[0][1] == 500.0


@pytest.mark.asyncio
async def test_add_debt(db):
    await db.add_debt(user_id=12345, person_name="John", amount=200.0, description="Test debt")
    debts = await db.get_debts(user_id=12345)
    assert len(debts) == 1
    assert debts[0][1] == "John"
    assert debts[0][2] == 200.0


@pytest.mark.asyncio
async def test_balance_calculation(db):
    await db.add_income(user_id=12345, amount=1000.0)
    await db.add_expense(user_id=12345, amount=300.0, reason="Test")
    balance = await db.get_balance(user_id=12345)
    assert balance == 700.0


@pytest.mark.asyncio
async def test_mark_debt_returned(db):
    await db.add_debt(user_id=12345, person_name="John", amount=200.0)
    debts = await db.get_debts(user_id=12345)
    debt_id = debts[0][0]

    await db.mark_debt_returned(debt_id, user_id=12345)

    active_debts = await db.get_debts(user_id=12345, only_active=True)
    all_debts = await db.get_debts(user_id=12345, only_active=False)

    assert len(active_debts) == 0
    assert len(all_debts) == 1
    assert all_debts[0][4] == 1  # is_returned = 1
