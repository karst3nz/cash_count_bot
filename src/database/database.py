import aiosqlite
from pathlib import Path
from src.config import settings


class Database:
    def __init__(self):
        self.db_path = settings.database_path

    async def initialize(self):
        """Create tables if they don't exist."""
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript("""
                CREATE TABLE IF NOT EXISTS incomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    amount REAL NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS debts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    person_name TEXT NOT NULL,
                    amount REAL NOT NULL,
                    description TEXT,
                    is_returned BOOLEAN DEFAULT 0,
                    debt_type TEXT DEFAULT 'owe_me',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    record_type TEXT NOT NULL,
                    record_id INTEGER NOT NULL,
                    action TEXT NOT NULL,
                    old_data TEXT,
                    new_data TEXT,
                    can_undo BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE TABLE IF NOT EXISTS inline_temp_data (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    data TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            await db.commit()

        # Migration: add debt_type column if it doesn't exist
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("PRAGMA table_info(debts)")
            columns = [row[1] for row in await cursor.fetchall()]
            if "debt_type" not in columns:
                await db.execute(
                    "ALTER TABLE debts ADD COLUMN debt_type TEXT DEFAULT 'owe_me'"
                )
                await db.commit()

        # Migration: add updated_at and is_deleted columns
        async with aiosqlite.connect(self.db_path) as db:
            # Check and add columns for incomes
            cursor = await db.execute("PRAGMA table_info(incomes)")
            income_columns = [row[1] for row in await cursor.fetchall()]
            if "updated_at" not in income_columns:
                await db.execute("ALTER TABLE incomes ADD COLUMN updated_at TIMESTAMP")
            if "is_deleted" not in income_columns:
                await db.execute(
                    "ALTER TABLE incomes ADD COLUMN is_deleted BOOLEAN DEFAULT 0"
                )

            # Check and add columns for expenses
            cursor = await db.execute("PRAGMA table_info(expenses)")
            expense_columns = [row[1] for row in await cursor.fetchall()]
            if "updated_at" not in expense_columns:
                await db.execute("ALTER TABLE expenses ADD COLUMN updated_at TIMESTAMP")
            if "is_deleted" not in expense_columns:
                await db.execute(
                    "ALTER TABLE expenses ADD COLUMN is_deleted BOOLEAN DEFAULT 0"
                )

            # Check and add columns for debts
            cursor = await db.execute("PRAGMA table_info(debts)")
            debt_columns = [row[1] for row in await cursor.fetchall()]
            if "updated_at" not in debt_columns:
                await db.execute("ALTER TABLE debts ADD COLUMN updated_at TIMESTAMP")
            if "is_deleted" not in debt_columns:
                await db.execute(
                    "ALTER TABLE debts ADD COLUMN is_deleted BOOLEAN DEFAULT 0"
                )

            await db.commit()

        # Migration: fix old debt_type values ('owe' → 'owe_me', 'me' → 'i_owe')
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE debts SET debt_type = 'owe_me' WHERE debt_type = 'owe'"
            )
            await db.execute(
                "UPDATE debts SET debt_type = 'i_owe' WHERE debt_type = 'me'"
            )
            await db.commit()

    async def add_income(self, user_id: int, amount: float, description: str = None):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                (user_id, amount, description),
            )
            await db.commit()

    async def add_expense(self, user_id: int, amount: float, reason: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                (user_id, amount, reason),
            )
            await db.commit()

    async def switch_deb_type(self, debt_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE debts SET debt_type = CASE WHEN debt_type = 'i_owe' THEN 'owe_me' ELSE 'i_owe' END WHERE id = ?",
                (debt_id,),
            )
            await db.commit()

    async def add_debt(
        self,
        user_id: int,
        person_name: str,
        amount: float,
        description: str = None,
        debt_type: str = "owe_me",
        negative: bool = False,
    ) -> tuple[bool, bool, float, str, int]:
        """Добавляет долг или обновляет существующий.

        Args:
            negative: True если пользователь ввёл команду с "-" (inline).
                      При совпадении типов debt_type — сумма увеличивается (не вычитается).

        Returns:
            (is_updated, is_returned, final_amount, person_name, debt_id)
        """
        async with aiosqlite.connect(self.db_path) as db:
            # Ищем активный долг с таким person_name
            cursor = await db.execute(
                "SELECT id, amount, description, debt_type FROM debts "
                "WHERE user_id = ? AND person_name = ? AND is_deleted = 0 AND is_returned = 0",
                (user_id, person_name),
            )
            existing = await cursor.fetchone()

            if existing:
                existing_id, existing_amount, existing_desc, existing_debt_type = existing

                # Определяем знак суммы на основе совпадения типов долга
                # Если типы совпадают — всегда увеличиваем долг (даже при negative=True)
                # Если типы разные — вычитаем (гашение / смена типа)
                if debt_type == existing_debt_type:
                    # Один и тот же тип → сумма всегда увеличивается
                    effective_amount = abs(amount)
                else:
                    # Разные типы → гашение / смена
                    effective_amount = -abs(amount)

                new_amount = existing_amount + effective_amount

                if new_amount > 0:
                    # Долг обновился
                    new_desc = description or existing_desc
                    if existing_desc and description and existing_desc != description:
                        new_desc = f"{existing_desc}; {description}"
                    
                    # Если было гашение (разные типы), записываем возврат
                    # existing owe_me + new i_owe = мне вернули часть = доход
                    # existing i_owe + new owe_me = я отдал часть = расход
                    if debt_type != existing_debt_type:
                        repayment_amount = abs(effective_amount)
                        if existing_debt_type == "owe_me":
                            desc = f"Возврат долга: {person_name}" + (f" ({description})" if description else "")
                            await db.execute(
                                "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                                (user_id, repayment_amount, desc),
                            )
                        else:
                            reason = f"Погашение долга: {person_name}" + (f" ({description})" if description else "")
                            await db.execute(
                                "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                                (user_id, repayment_amount, reason),
                            )
                    
                    await db.execute(
                        "UPDATE debts SET amount = ?, description = ? WHERE id = ?",
                        (new_amount, new_desc, existing_id),
                    )
                    await db.commit()
                    return True, False, new_amount, person_name, existing_id
                elif new_amount < 0:
                    # Тип долга обновился (переход через ноль)
                    new_desc = description or existing_desc
                    if existing_desc and description and existing_desc != description:
                        new_desc = f"{existing_desc}; {description}"
                    
                    # Предыдущий долг полностью погашен — записываем
                    if existing_debt_type == "owe_me":
                        desc = f"Возврат долга: {person_name}" + (f" ({description})" if description else "")
                        await db.execute(
                            "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                            (user_id, existing_amount, desc),
                        )
                    else:
                        reason = f"Погашение долга: {person_name}" + (f" ({description})" if description else "")
                        await db.execute(
                            "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                            (user_id, existing_amount, reason),
                        )
                    
                    # Switch type inline (avoid nested connection lock)
                    await db.execute(
                        "UPDATE debts SET debt_type = CASE WHEN debt_type = 'i_owe' THEN 'owe_me' ELSE 'i_owe' END WHERE id = ?",
                        (existing_id,),
                    )
                    await db.execute(
                        "UPDATE debts SET amount = ?, description = ? WHERE id = ?",
                        (abs(new_amount), new_desc, existing_id),
                    )
                    await db.commit()
                    return True, False, abs(new_amount), person_name, existing_id
                else:
                    # Долг возвращен (полностью через противоположный тип)
                    new_desc = description or existing_desc
                    if existing_desc and description and existing_desc != description:
                        new_desc = f"{existing_desc}; {description}"
                    
                    # Записываем возврат
                    if existing_debt_type == "owe_me":
                        desc = f"Возврат долга: {person_name}" + (f" ({description})" if description else "")
                        await db.execute(
                            "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                            (user_id, existing_amount, desc),
                        )
                    else:
                        reason = f"Погашение долга: {person_name}" + (f" ({description})" if description else "")
                        await db.execute(
                            "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                            (user_id, existing_amount, reason),
                        )
                    
                    await db.execute(
                        "UPDATE debts SET amount = ?, description = ?, is_returned = ? WHERE id = ?",
                        (new_amount, new_desc, True, existing_id),
                    )
                    await db.commit()
                    return False, True, new_amount, person_name, existing_id
            else:
                if amount < 0:
                    amount = -amount
                
                # Записываем как доход/расход при создании нового долга
                # i_owe = я взял в долг = деньги пришли = доход
                # owe_me = я дал в долг = деньги ушли = расход
                if debt_type == "i_owe":
                    desc = f"Взял в долг: {person_name}" + (f" ({description})" if description else "")
                    await db.execute(
                        "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                        (user_id, amount, desc),
                    )
                else:
                    reason = f"Дал в долг: {person_name}" + (f" ({description})" if description else "")
                    await db.execute(
                        "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                        (user_id, amount, reason),
                    )
                
                cursor = await db.execute(
                    "INSERT INTO debts (user_id, person_name, amount, description, debt_type) VALUES (?, ?, ?, ?, ?)",
                    (user_id, person_name, amount, description, debt_type),
                )
                await db.commit()
                return False, False, amount, person_name, cursor.lastrowid

    async def get_incomes(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id, amount, description, created_at FROM incomes WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC",
                (user_id,),
            ) as cursor:
                return await cursor.fetchall()

    async def get_expenses(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT id, amount, reason, created_at FROM expenses WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC",
                (user_id,),
            ) as cursor:
                return await cursor.fetchall()

    async def get_debt_type(self, debt_id: int) -> str | None:
        """Возвращает тип долга по его ID."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "SELECT debt_type FROM debts WHERE id = ?", (debt_id,),
            )
            row = await cursor.fetchone()
            return row[0] if row else None

    async def get_debts(
        self, user_id: int, only_active: bool = True, debt_type: str = None
    ):
        async with aiosqlite.connect(self.db_path) as db:
            query = "SELECT id, person_name, amount, description, is_returned, debt_type, created_at FROM debts WHERE user_id = ? AND is_deleted = 0"
            params: list = [user_id]
            if only_active:
                query += " AND is_returned = 0"
            if debt_type:
                query += f" AND debt_type = ?"
                params.append(debt_type)
            query += " ORDER BY created_at DESC"
            async with db.execute(query, params) as cursor:
                return await cursor.fetchall()

    async def get_debts_aggregated(
        self, user_id: int, only_active: bool = True
    ) -> list[tuple[str, float, list]]:
        """Агрегирует долги по person_name, объединяя owe_me и i_owe.

        Returns:
            [(person_name, net_amount, debts_list), ...]
            net_amount > 0 — мне должны, net_amount < 0 — я должен.
        """
        all_debts = await self.get_debts(user_id, only_active=only_active)
        person_map: dict[str, dict] = {}

        for debt_id, person_name, amount, description, is_returned, debt_type, created_at in all_debts:
            if person_name not in person_map:
                person_map[person_name] = {"net": 0.0, "debts": []}
            if debt_type == "owe_me":
                person_map[person_name]["net"] += amount
            else:
                person_map[person_name]["net"] -= amount
            person_map[person_name]["debts"].append(
                (debt_id, person_name, amount, description, is_returned, debt_type, created_at)
            )

        # Сортируем: сначала с большей суммой (по модулю)
        result = sorted(person_map.items(), key=lambda x: abs(x[1]["net"]), reverse=True)
        return [(name, data["net"], data["debts"]) for name, data in result]

    async def get_balance(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM incomes WHERE user_id = ? AND is_deleted = 0",
                (user_id,),
            ) as cursor:
                total_income = (await cursor.fetchone())[0]

            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = ? AND is_deleted = 0",
                (user_id,),
            ) as cursor:
                total_expense = (await cursor.fetchone())[0]

            return total_income - total_expense

    async def mark_debt_returned(self, debt_id: int, user_id: int):
        """Mark debt as returned and record as income/expense.
        
        - If someone repays me (owe_me): record as income
        - If I repay someone (i_owe): record as expense
        """
        async with aiosqlite.connect(self.db_path) as db:
            # Get debt info before marking as returned
            cursor = await db.execute(
                "SELECT amount, person_name, description, debt_type FROM debts WHERE id = ? AND user_id = ?",
                (debt_id, user_id),
            )
            debt = await cursor.fetchone()
            
            if debt:
                amount, person_name, description, debt_type = debt
                
                # Record as income or expense based on debt type
                if debt_type == "owe_me":
                    # Someone repaid me -> income
                    desc = f"Возврат долга: {person_name}" + (f" ({description})" if description else "")
                    await db.execute(
                        "INSERT INTO incomes (user_id, amount, description) VALUES (?, ?, ?)",
                        (user_id, amount, desc),
                    )
                else:
                    # I repaid someone -> expense
                    reason = f"Погашение долга: {person_name}" + (f" ({description})" if description else "")
                    await db.execute(
                        "INSERT INTO expenses (user_id, amount, reason) VALUES (?, ?, ?)",
                        (user_id, amount, reason),
                    )
            
            # Mark debt as returned
            await db.execute(
                "UPDATE debts SET is_returned = 1 WHERE id = ? AND user_id = ?",
                (debt_id, user_id),
            )
            await db.commit()

    async def delete_record(self, record_type: str, record_id: int, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                f"DELETE FROM {record_type} WHERE id = ? AND user_id = ?",
                (record_id, user_id),
            )
            await db.commit()

    async def get_record_by_id(self, record_type: str, record_id: int, user_id: int):
        """Get a single record by ID and type."""
        async with aiosqlite.connect(self.db_path) as db:
            if record_type == "incomes":
                query = "SELECT id, amount, description, created_at FROM incomes WHERE id = ? AND user_id = ? AND is_deleted = 0"
            elif record_type == "expenses":
                query = "SELECT id, amount, reason, created_at FROM expenses WHERE id = ? AND user_id = ? AND is_deleted = 0"
            elif record_type == "debts":
                query = "SELECT id, person_name, amount, description, is_returned, debt_type, created_at FROM debts WHERE id = ? AND user_id = ? AND is_deleted = 0"
            else:
                return None

            async with db.execute(query, (record_id, user_id)) as cursor:
                return await cursor.fetchone()

    async def update_income(
        self,
        user_id: int,
        income_id: int,
        amount: float = None,
        description: str = None,
    ):
        """Update income record."""
        async with aiosqlite.connect(self.db_path) as db:
            updates = []
            params = []

            if amount is not None:
                updates.append("amount = ?")
                params.append(amount)
            if description is not None:
                updates.append("description = ?")
                params.append(description)

            if not updates:
                return

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.extend([income_id, user_id])

            query = (
                f"UPDATE incomes SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
            )
            await db.execute(query, params)
            await db.commit()

    async def update_expense(
        self, user_id: int, expense_id: int, amount: float = None, reason: str = None
    ):
        """Update expense record."""
        async with aiosqlite.connect(self.db_path) as db:
            updates = []
            params = []

            if amount is not None:
                updates.append("amount = ?")
                params.append(amount)
            if reason is not None:
                updates.append("reason = ?")
                params.append(reason)

            if not updates:
                return

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.extend([expense_id, user_id])

            query = (
                f"UPDATE expenses SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
            )
            await db.execute(query, params)
            await db.commit()

    async def update_debt(
        self,
        user_id: int,
        debt_id: int,
        amount: float = None,
        person_name: str = None,
        description: str = None,
    ):
        """Update debt record."""
        async with aiosqlite.connect(self.db_path) as db:
            updates = []
            params = []

            if amount is not None:
                updates.append("amount = ?")
                params.append(amount)
            if person_name is not None:
                updates.append("person_name = ?")
                params.append(person_name)
            if description is not None:
                updates.append("description = ?")
                params.append(description)

            if not updates:
                return

            updates.append("updated_at = CURRENT_TIMESTAMP")
            params.extend([debt_id, user_id])

            query = (
                f"UPDATE debts SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
            )
            await db.execute(query, params)
            await db.commit()

    async def soft_delete_record(self, record_type: str, record_id: int, user_id: int):
        """Soft delete a record by setting is_deleted = 1."""
        async with aiosqlite.connect(self.db_path) as db:
            query = f"UPDATE {record_type} SET is_deleted = 1, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?"
            await db.execute(query, (record_id, user_id))
            await db.commit()

    async def restore_record(self, record_type: str, record_id: int, user_id: int):
        """Restore a soft-deleted record."""
        async with aiosqlite.connect(self.db_path) as db:
            query = f"UPDATE {record_type} SET is_deleted = 0, updated_at = CURRENT_TIMESTAMP WHERE id = ? AND user_id = ?"
            await db.execute(query, (record_id, user_id))
            await db.commit()

    async def get_active_debts_summary(self, user_id: int):
        """Get summary of active debts by type."""
        async with aiosqlite.connect(self.db_path) as db:
            # Get "owe me" debts
            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM debts WHERE user_id = ? AND is_deleted = 0 AND is_returned = 0 AND debt_type = 'owe_me'",
                (user_id,),
            ) as cursor:
                owe_me_total, owe_me_count = await cursor.fetchone()

            # Get "i owe" debts
            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0), COUNT(*) FROM debts WHERE user_id = ? AND is_deleted = 0 AND is_returned = 0 AND debt_type = 'i_owe'",
                (user_id,),
            ) as cursor:
                i_owe_total, i_owe_count = await cursor.fetchone()

            return {
                "owe_me_total": owe_me_total,
                "owe_me_count": owe_me_count,
                "i_owe_total": i_owe_total,
                "i_owe_count": i_owe_count,
            }

    async def get_balance_detailed(self, user_id: int):
        """Get detailed balance information including debts."""
        async with aiosqlite.connect(self.db_path) as db:
            # Get total income
            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM incomes WHERE user_id = ? AND is_deleted = 0",
                (user_id,),
            ) as cursor:
                total_income = (await cursor.fetchone())[0]

            # Get total expenses
            async with db.execute(
                "SELECT COALESCE(SUM(amount), 0) FROM expenses WHERE user_id = ? AND is_deleted = 0",
                (user_id,),
            ) as cursor:
                total_expense = (await cursor.fetchone())[0]

            # Get debts summary
            debts_summary = await self.get_active_debts_summary(user_id)

            basic_balance = total_income - total_expense
            real_balance = (
                basic_balance
                + debts_summary["owe_me_total"]
                - debts_summary["i_owe_total"]
            )

            return {
                "total_income": total_income,
                "total_expense": total_expense,
                "basic_balance": basic_balance,
                "owe_me_total": debts_summary["owe_me_total"],
                "owe_me_count": debts_summary["owe_me_count"],
                "i_owe_total": debts_summary["i_owe_total"],
                "i_owe_count": debts_summary["i_owe_count"],
                "real_balance": real_balance,
            }

    async def get_all_data_for_export(
        self, user_id: int, start_date: str = None, end_date: str = None
    ):
        """Get all data for export, optionally filtered by date range."""
        async with aiosqlite.connect(self.db_path) as db:
            # Get incomes
            if start_date and end_date:
                query = "SELECT id, amount, description, created_at FROM incomes WHERE user_id = ? AND is_deleted = 0 AND DATE(created_at) BETWEEN ? AND ? ORDER BY created_at DESC"
                params = (user_id, start_date, end_date)
            else:
                query = "SELECT id, amount, description, created_at FROM incomes WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC"
                params = (user_id,)

            async with db.execute(query, params) as cursor:
                incomes = await cursor.fetchall()

            # Get expenses
            if start_date and end_date:
                query = "SELECT id, amount, reason, created_at FROM expenses WHERE user_id = ? AND is_deleted = 0 AND DATE(created_at) BETWEEN ? AND ? ORDER BY created_at DESC"
                params = (user_id, start_date, end_date)
            else:
                query = "SELECT id, amount, reason, created_at FROM expenses WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC"
                params = (user_id,)

            async with db.execute(query, params) as cursor:
                expenses = await cursor.fetchall()

            # Get debts
            if start_date and end_date:
                query = "SELECT id, person_name, amount, description, is_returned, debt_type, created_at FROM debts WHERE user_id = ? AND is_deleted = 0 AND DATE(created_at) BETWEEN ? AND ? ORDER BY created_at DESC"
                params = (user_id, start_date, end_date)
            else:
                query = "SELECT id, person_name, amount, description, is_returned, debt_type, created_at FROM debts WHERE user_id = ? AND is_deleted = 0 ORDER BY created_at DESC"
                params = (user_id,)

            async with db.execute(query, params) as cursor:
                debts = await cursor.fetchall()

            return {"incomes": incomes, "expenses": expenses, "debts": debts}

    async def save_inline_temp_data(self, user_id: int, data: str) -> int:
        """Сохраняет временные данные для inline запроса и возвращает ID."""
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute(
                "INSERT INTO inline_temp_data (user_id, data) VALUES (?, ?)",
                (user_id, data),
            )
            await db.commit()
            return cursor.lastrowid

    async def get_inline_temp_data(self, temp_id: int, user_id: int) -> str:
        """Получает временные данные по ID."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                "SELECT data FROM inline_temp_data WHERE id = ? AND user_id = ?",
                (temp_id, user_id),
            ) as cursor:
                row = await cursor.fetchone()
                return row[0] if row else None

    async def delete_inline_temp_data(self, temp_id: int, user_id: int):
        """Удаляет временные данные после использования."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM inline_temp_data WHERE id = ? AND user_id = ?",
                (temp_id, user_id),
            )
            await db.commit()

    async def cleanup_old_inline_temp_data(self):
        """Удаляет старые временные данные (старше 1 часа)."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "DELETE FROM inline_temp_data WHERE created_at < datetime('now', '-1 hour')"
            )
            await db.commit()


db = Database()
