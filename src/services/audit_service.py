import json
import aiosqlite
from datetime import datetime
from src.config import settings


class AuditService:
    def __init__(self):
        self.db_path = settings.database_path

    async def log_action(
        self,
        user_id: int,
        record_type: str,
        record_id: int,
        action: str,
        old_data: dict = None,
        new_data: dict = None,
    ):
        """Log an action to audit_log."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                """
                INSERT INTO audit_log (user_id, record_type, record_id, action, old_data, new_data, can_undo)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    user_id,
                    record_type,
                    record_id,
                    action,
                    json.dumps(old_data) if old_data else None,
                    json.dumps(new_data) if new_data else None,
                ),
            )
            await db.commit()

    async def get_audit_history(self, user_id: int, limit: int = 20):
        """Get audit history for a user."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """
                SELECT id, record_type, record_id, action, old_data, new_data, created_at
                FROM audit_log
                WHERE user_id = ?
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (user_id, limit),
            ) as cursor:
                rows = await cursor.fetchall()
                result = []
                for row in rows:
                    result.append(
                        {
                            "id": row[0],
                            "record_type": row[1],
                            "record_id": row[2],
                            "action": row[3],
                            "old_data": json.loads(row[4]) if row[4] else None,
                            "new_data": json.loads(row[5]) if row[5] else None,
                            "created_at": row[6],
                        }
                    )
                return result

    async def get_last_undoable_action(self, user_id: int):
        """Get the last action that can be undone."""
        async with aiosqlite.connect(self.db_path) as db:
            async with db.execute(
                """
                SELECT id, record_type, record_id, action, old_data, new_data, created_at
                FROM audit_log
                WHERE user_id = ? AND can_undo = 1
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (user_id,),
            ) as cursor:
                row = await cursor.fetchone()
                if not row:
                    return None
                return {
                    "id": row[0],
                    "record_type": row[1],
                    "record_id": row[2],
                    "action": row[3],
                    "old_data": json.loads(row[4]) if row[4] else None,
                    "new_data": json.loads(row[5]) if row[5] else None,
                    "created_at": row[6],
                }

    async def mark_as_undone(self, audit_id: int):
        """Mark an audit log entry as undone (can_undo = 0)."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE audit_log SET can_undo = 0 WHERE id = ?", (audit_id,)
            )
            await db.commit()

    async def undo_last_action(self, user_id: int, db_instance):
        """Undo the last action for a user."""
        last_action = await self.get_last_undoable_action(user_id)
        if not last_action:
            return False, "Нет действий для отмены"

        action = last_action["action"]
        record_type = last_action["record_type"]
        record_id = last_action["record_id"]
        old_data = last_action["old_data"]

        try:
            if action == "create":
                # Undo create = soft delete
                await db_instance.soft_delete_record(record_type, record_id, user_id)
                message = "Создание отменено (запись удалена)"

            elif action == "update":
                # Undo update = restore old values
                if record_type == "incomes":
                    await db_instance.update_income(
                        user_id,
                        record_id,
                        amount=old_data.get("amount"),
                        description=old_data.get("description"),
                    )
                elif record_type == "expenses":
                    await db_instance.update_expense(
                        user_id,
                        record_id,
                        amount=old_data.get("amount"),
                        reason=old_data.get("reason"),
                    )
                elif record_type == "debts":
                    await db_instance.update_debt(
                        user_id,
                        record_id,
                        amount=old_data.get("amount"),
                        person_name=old_data.get("person_name"),
                        description=old_data.get("description"),
                    )
                message = "Изменение отменено (восстановлены старые значения)"

            elif action == "delete":
                # Undo delete = restore record
                await db_instance.restore_record(record_type, record_id, user_id)
                message = "Удаление отменено (запись восстановлена)"

            else:
                return False, "Неизвестный тип действия"

            # Mark as undone
            await self.mark_as_undone(last_action["id"])
            return True, message

        except Exception as e:
            return False, f"Ошибка при отмене: {str(e)}"


audit_service = AuditService()
