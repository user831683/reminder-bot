import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DB_PATH = os.getenv("DB_PATH", "database/reminder_bot.db")

if not BOT_TOKEN:
    raise ValueError(
        "BOT_TOKEN не знайдено! Створіть файл .env і додайте: BOT_TOKEN=ваш_токен"
    )
