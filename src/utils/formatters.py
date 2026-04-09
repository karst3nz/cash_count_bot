"""Utility functions for formatting and shared handler logic."""


def format_amount(amount: float) -> str:
    """Format amount with currency symbol and thousand separators."""
    return f"{amount:,.2f} BYN"


def format_history_entries(entries: list, header: str, emoji: str, max_entries: int = 10) -> str | None:
    """Format income/expense history entries into a message.

    Returns formatted text string, or None if entries list is empty.

    Args:
        entries: List of tuples (id, amount, description_or_reason, created_at).
        header: Header text for the message (e.g. "История доходов:").
        emoji: Emoji prefix for each line.
        max_entries: Maximum number of entries to display.

    Returns:
        Formatted message text, or None if no entries.
    """
    if not entries:
        return None

    lines = [f"📝 <b>{header}</b>\n"]
    total = 0.0

    for entry in entries[:max_entries]:
        _, amount, detail, created_at = entry
        lines.append(f"• {format_amount(amount)} - {detail or 'Без описания'} ({created_at[:10]})")
        total += amount

    lines.append(f"\n{emoji} Всего (последние {max_entries}): {format_amount(total)}")
    return "\n".join(lines)
