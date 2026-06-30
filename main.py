import asyncio
import logging

from aiogram import Bot, Dispatcher

from config import BOT_TOKEN
from database.db import init_db
from handlers.reminders import reminders_router
from scheduler import start_scheduler

logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

dp.include_router(reminders_router)


async def main():
    init_db()
    print("База даних успішно ініціалізована!")

    # Запускаємо планувальник ДО початку polling
    # передаємо bot, щоб планувальник міг надсилати повідомлення
    start_scheduler(bot)
    print("Планувальник нагадувань запущено.")

    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
