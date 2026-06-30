import sqlite3
import os
from config import DB_PATH


def init_db():
    """Створює таблицю нагадувань якщо її ще немає."""
    os.makedirs(os.path.dirname(DB_PATH) if os.path.dirname(DB_PATH) else ".", exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER NOT NULL,
            text TEXT NOT NULL,
            remind_at TEXT NOT NULL,       -- зберігаємо як ISO-рядок: "2025-12-31 18:00"
            is_sent INTEGER DEFAULT 0      -- 0 = очікує, 1 = надіслано
        )
    ''')

    conn.commit()
    conn.close()


def add_reminder(telegram_id: int, text: str, remind_at: str) -> int:
    """Додає нагадування. Повертає ID нового запису."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO reminders (telegram_id, text, remind_at) VALUES (?, ?, ?)',
        (telegram_id, text, remind_at)
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def get_pending_reminders():
    """Повертає всі нагадування, які ще не надіслані."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM reminders WHERE is_sent = 0 ORDER BY remind_at')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_user_reminders(telegram_id: int):
    """Повертає активні нагадування конкретного користувача."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute(
        'SELECT * FROM reminders WHERE telegram_id = ? AND is_sent = 0 ORDER BY remind_at',
        (telegram_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def mark_sent(reminder_id: int):
    """Позначає нагадування як надіслане."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('UPDATE reminders SET is_sent = 1 WHERE id = ?', (reminder_id,))
    conn.commit()
    conn.close()


def delete_reminder(reminder_id: int, telegram_id: int) -> bool:
    """
    Видаляє нагадування. Перевіряє, що нагадування належить саме цьому
    користувачу — щоб ніхто не міг видалити чужі нагадування.
    Повертає True, якщо видалення відбулось.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        'DELETE FROM reminders WHERE id = ? AND telegram_id = ? AND is_sent = 0',
        (reminder_id, telegram_id)
    )
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted
