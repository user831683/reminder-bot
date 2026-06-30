import logging
from datetime import datetime
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from database.db import get_pending_reminders, mark_sent

scheduler = AsyncIOScheduler(timezone="Europe/Kyiv")


async def check_and_send_reminders(bot):
    """
    Головна функція планувальника — запускається кожну хвилину.
    Перевіряє всі незадіслані нагадування і надсилає ті, час яких настав.
    """
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    pending = get_pending_reminders()

    for reminder in pending:
        # Порівнюємо час нагадування з поточним (точність до хвилини)
        if reminder['remind_at'] <= now:
            try:
                await bot.send_message(
                    chat_id=reminder['telegram_id'],
                    text=f"🔔 <b>Нагадування!</b>\n\n{reminder['text']}",
                    parse_mode="HTML"
                )
                mark_sent(reminder['id'])
                logging.info(f"Надіслано нагадування #{reminder['id']} користувачу {reminder['telegram_id']}")
            except Exception as e:
                logging.warning(f"Не вдалося надіслати нагадування #{reminder['id']}: {e}")


def start_scheduler(bot):
    """Запускає планувальник і реєструє задачу перевірки кожну хвилину."""
    scheduler.add_job(
        check_and_send_reminders,
        trigger='interval',
        minutes=1,
        args=[bot],
        id='check_reminders',
        replace_existing=True
    )
    scheduler.start()
    logging.info("Планувальник нагадувань запущено.")
