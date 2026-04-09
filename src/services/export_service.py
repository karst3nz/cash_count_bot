import os
import shutil
from datetime import datetime
from pathlib import Path
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from src.config import settings


class ExportService:
    def __init__(self):
        self.db_path = settings.database_path
        self.export_dir = Path("./exports")
        self.export_dir.mkdir(exist_ok=True)

    async def export_to_excel(
        self, user_id: int, incomes: list, expenses: list, debts: list
    ) -> str:
        """Export data to Excel file with multiple sheets."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"export_{user_id}_{timestamp}.xlsx"
        filepath = self.export_dir / filename

        # Create Excel writer
        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            # Summary sheet
            summary_data = {
                "Показатель": [
                    "Всего доходов",
                    "Всего расходов",
                    "Баланс",
                    "Количество доходов",
                    "Количество расходов",
                    "Количество долгов",
                ],
                "Значение": [
                    sum(inc[1] for inc in incomes) if incomes else 0,
                    sum(exp[1] for exp in expenses) if expenses else 0,
                    (sum(inc[1] for inc in incomes) if incomes else 0)
                    - (sum(exp[1] for exp in expenses) if expenses else 0),
                    len(incomes),
                    len(expenses),
                    len(debts),
                ],
            }
            df_summary = pd.DataFrame(summary_data)
            df_summary.to_excel(writer, sheet_name="Сводка", index=False)

            # Incomes sheet
            if incomes:
                incomes_data = {
                    "ID": [inc[0] for inc in incomes],
                    "Сумма": [inc[1] for inc in incomes],
                    "Описание": [inc[2] or "Нет" for inc in incomes],
                    "Дата": [inc[3][:10] for inc in incomes],
                }
                df_incomes = pd.DataFrame(incomes_data)
                df_incomes.to_excel(writer, sheet_name="Доходы", index=False)

            # Expenses sheet
            if expenses:
                expenses_data = {
                    "ID": [exp[0] for exp in expenses],
                    "Сумма": [exp[1] for exp in expenses],
                    "Причина": [exp[2] for exp in expenses],
                    "Дата": [exp[3][:10] for exp in expenses],
                }
                df_expenses = pd.DataFrame(expenses_data)
                df_expenses.to_excel(writer, sheet_name="Расходы", index=False)

            # Debts sheet
            if debts:
                debts_data = {
                    "ID": [debt[0] for debt in debts],
                    "Имя": [debt[1] for debt in debts],
                    "Сумма": [debt[2] for debt in debts],
                    "Описание": [debt[3] or "Нет" for debt in debts],
                    "Возвращён": ["Да" if debt[4] else "Нет" for debt in debts],
                    "Тип": [
                        "Мне должны" if debt[5] == "owe_me" else "Я должен"
                        for debt in debts
                    ],
                    "Дата": [debt[6][:10] for debt in debts],
                }
                df_debts = pd.DataFrame(debts_data)
                df_debts.to_excel(writer, sheet_name="Долги", index=False)

        return str(filepath)

    async def export_to_pdf(
        self,
        user_id: int,
        incomes: list,
        expenses: list,
        debts: list,
        start_date: str = None,
        end_date: str = None,
    ) -> str:
        """Export data to PDF report."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"report_{user_id}_{timestamp}.pdf"
        filepath = self.export_dir / filename

        # Create PDF
        doc = SimpleDocTemplate(str(filepath), pagesize=A4)
        story = []
        styles = getSampleStyleSheet()

        # Title
        title_style = ParagraphStyle(
            "CustomTitle",
            parent=styles["Heading1"],
            fontSize=24,
            textColor=colors.HexColor("#2C3E50"),
            spaceAfter=30,
            alignment=1,  # Center
        )

        period_text = ""
        if start_date and end_date:
            period_text = f"<br/>Период: {start_date} - {end_date}"

        title = Paragraph(f"ФИНАНСОВЫЙ ОТЧЕТ{period_text}", title_style)
        story.append(title)
        story.append(Spacer(1, 0.5 * cm))

        # Summary section
        total_income = sum(inc[1] for inc in incomes) if incomes else 0
        total_expense = sum(exp[1] for exp in expenses) if expenses else 0
        balance = total_income - total_expense

        summary_data = [
            ["Показатель", "Значение"],
            ["Доходы:", f"{total_income:,.2f}₽"],
            ["Расходы:", f"{total_expense:,.2f}₽"],
            ["Баланс:", f"{balance:,.2f}₽"],
        ]

        summary_table = Table(summary_data, colWidths=[8 * cm, 8 * cm])
        summary_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#3498DB")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, 0), 14),
                    ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.beige),
                    ("GRID", (0, 0), (-1, -1), 1, colors.black),
                    ("FONTSIZE", (0, 1), (-1, -1), 12),
                ]
            )
        )

        story.append(Paragraph("СВОДКА", styles["Heading2"]))
        story.append(Spacer(1, 0.3 * cm))
        story.append(summary_table)
        story.append(Spacer(1, 1 * cm))

        # Incomes section
        if incomes:
            story.append(Paragraph(f"ДОХОДЫ (топ-10)", styles["Heading2"]))
            story.append(Spacer(1, 0.3 * cm))

            income_data = [["Сумма", "Описание", "Дата"]]
            for inc in incomes[:10]:
                income_data.append([f"{inc[1]:,.2f}₽", inc[2] or "Нет", inc[3][:10]])

            income_table = Table(income_data, colWidths=[4 * cm, 8 * cm, 4 * cm])
            income_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2ECC71")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 12),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightgreen),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ("FONTSIZE", (0, 1), (-1, -1), 10),
                    ]
                )
            )

            story.append(income_table)
            story.append(Spacer(1, 1 * cm))

        # Expenses section
        if expenses:
            story.append(Paragraph(f"РАСХОДЫ (топ-10)", styles["Heading2"]))
            story.append(Spacer(1, 0.3 * cm))

            expense_data = [["Сумма", "Причина", "Дата"]]
            for exp in expenses[:10]:
                expense_data.append([f"{exp[1]:,.2f}₽", exp[2], exp[3][:10]])

            expense_table = Table(expense_data, colWidths=[4 * cm, 8 * cm, 4 * cm])
            expense_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E74C3C")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("FONTSIZE", (0, 0), (-1, 0), 12),
                        ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                        ("BACKGROUND", (0, 1), (-1, -1), colors.lightcoral),
                        ("GRID", (0, 0), (-1, -1), 1, colors.black),
                        ("FONTSIZE", (0, 1), (-1, -1), 10),
                    ]
                )
            )

            story.append(expense_table)
            story.append(Spacer(1, 1 * cm))

        # Debts section
        if debts:
            active_debts = [d for d in debts if not d[4]]
            if active_debts:
                story.append(Paragraph("АКТИВНЫЕ ДОЛГИ", styles["Heading2"]))
                story.append(Spacer(1, 0.3 * cm))

                debt_data = [["Имя", "Сумма", "Тип"]]
                for debt in active_debts[:10]:
                    debt_type = "Мне должны" if debt[5] == "owe_me" else "Я должен"
                    debt_data.append([debt[1], f"{debt[2]:,.2f}₽", debt_type])

                debt_table = Table(debt_data, colWidths=[6 * cm, 5 * cm, 5 * cm])
                debt_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#9B59B6")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
                            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                            ("FONTSIZE", (0, 0), (-1, 0), 12),
                            ("BOTTOMPADDING", (0, 0), (-1, 0), 12),
                            ("BACKGROUND", (0, 1), (-1, -1), colors.lavender),
                            ("GRID", (0, 0), (-1, -1), 1, colors.black),
                            ("FONTSIZE", (0, 1), (-1, -1), 10),
                        ]
                    )
                )

                story.append(debt_table)

        # Build PDF
        doc.build(story)
        return str(filepath)

    async def create_backup(self) -> str:
        """Create a backup of the database."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"backup_{timestamp}.db"
        filepath = self.export_dir / filename

        # Copy database file
        shutil.copy2(self.db_path, filepath)

        return str(filepath)


export_service = ExportService()
