import logging
from datetime import datetime

from aiogram import Router, F, types
from aiogram.filters import CommandStart, Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.utils.keyboard import InlineKeyboardBuilder

from database.db import add_reminder, get_user_reminders, delete_reminder

reminders_router = Router()

# Часовий пояс для відображення — Київ (UTC+3 влітку / UTC+2 взимку)
# APScheduler сам враховує timezone="Europe/Kyiv", тут просто для відображення
DATE_FORMAT = "%Y-%m-%d %H:%M"
DATE_FORMAT_DISPLAY = "%d.%m.%Y %H:%M"


class ReminderForm(StatesGroup):
    waiting_for_text = State()
    waiting_for_time = State()


# --- /start ---

@reminders_router.message(CommandStart())
async def cmd_start(message: types.Message):
    await message.answer(
        text="👋 <b>Привіт!</b> Я бот-нагадувальник.\n\n"
             "Додай завдання з часом — і я нагадаю тобі в потрібний момент.\n\n"
             "<b>Команди:</b>\n"
             "➕ /add — додати нове нагадування\n"
             "📋 /list — переглянути активні нагадування\n"
             "❓ /help — довідка",
        parse_mode="HTML"
    )


# --- /help ---

@reminders_router.message(Command("help"))
async def cmd_help(message: types.Message):
    await message.answer(
        text="<b>Як користуватись ботом:</b>\n\n"
             "1. Введи /add\n"
             "2. Напиши текст нагадування (наприклад: «Зателефонувати клієнту»)\n"
             "3. Вкажи дату і час у форматі: <code>ДД.ММ.РРРР ГГ:ХХ</code>\n"
             "   Наприклад: <code>25.12.2025 09:00</code>\n\n"
             "О вказаний час я надішлю тобі повідомлення з нагадуванням.\n\n"
             "📋 /list — переглянути і видалити активні нагадування",
        parse_mode="HTML"
    )


# --- /add — покрокове додавання нагадування через FSM ---

@reminders_router.message(Command("add"))
async def cmd_add(message: types.Message, state: FSMContext):
    await state.set_state(ReminderForm.waiting_for_text)
    await message.answer(
        text="➕ <b>Нове нагадування</b>\n\n"
             "<b>Крок 1/2.</b> Напиши текст нагадування:",
        parse_mode="HTML"
    )


@reminders_router.message(ReminderForm.waiting_for_text)
async def process_reminder_text(message: types.Message, state: FSMContext):
    await state.update_data(text=message.text)
    await state.set_state(ReminderForm.waiting_for_time)
    await message.answer(
        text="<b>Крок 2/2.</b> Вкажи дату та час нагадування у форматі:\n"
             "<code>ДД.ММ.РРРР ГГ:ХХ</code>\n\n"
             "Наприклад: <code>25.12.2025 09:00</code>",
        parse_mode="HTML"
    )


@reminders_router.message(ReminderForm.waiting_for_time)
async def process_reminder_time(message: types.Message, state: FSMContext):
    raw_time = message.text.strip()

    # Парсимо введений час і перевіряємо коректність формату
    try:
        remind_dt = datetime.strptime(raw_time, DATE_FORMAT_DISPLAY)
    except ValueError:
        await message.answer(
            text="❌ Невірний формат дати. Спробуй ще раз у форматі:\n"
                 "<code>ДД.ММ.РРРР ГГ:ХХ</code>\n"
                 "Наприклад: <code>25.12.2025 09:00</code>",
            parse_mode="HTML"
        )
        return

    # Перевіряємо, що час у майбутньому
    if remind_dt <= datetime.now():
        await message.answer(
            text="❌ Вказаний час вже минув. Введи дату і час у майбутньому:",
            parse_mode="HTML"
        )
        return

    data = await state.get_data()
    text = data.get('text')

    # Зберігаємо в БД у форматі ISO для зручного порівняння в планувальнику
    remind_at_iso = remind_dt.strftime(DATE_FORMAT)
    reminder_id = add_reminder(
        telegram_id=message.from_user.id,
        text=text,
        remind_at=remind_at_iso
    )

    await state.clear()

    await message.answer(
        text=f"✅ <b>Нагадування збережено!</b>\n\n"
             f"📝 <b>Текст:</b> {text}\n"
             f"🕐 <b>Час:</b> {remind_dt.strftime(DATE_FORMAT_DISPLAY)}\n\n"
             f"Я нагадаю тобі в потрібний момент.",
        parse_mode="HTML"
    )


# --- /list — перелік активних нагадувань з кнопками видалення ---

@reminders_router.message(Command("list"))
async def cmd_list(message: types.Message):
    reminders = get_user_reminders(message.from_user.id)

    if not reminders:
        await message.answer(
            text="📋 У тебе немає активних нагадувань.\n\n"
                 "Додай нове за допомогою /add",
            parse_mode="HTML"
        )
        return

    builder = InlineKeyboardBuilder()
    lines = []

    for r in reminders:
        # Конвертуємо ISO-формат назад для відображення
        dt = datetime.strptime(r['remind_at'], DATE_FORMAT)
        lines.append(
            f"<b>#{r['id']}</b> — {dt.strftime(DATE_FORMAT_DISPLAY)}\n"
            f"📝 {r['text']}"
        )
        builder.button(
            text=f"🗑 Видалити #{r['id']}",
            callback_data=f"delete:{r['id']}"
        )

    builder.adjust(1)

    await message.answer(
        text="📋 <b>Активні нагадування:</b>\n\n" + "\n\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )


# --- Видалення нагадування через інлайн-кнопку ---

@reminders_router.callback_query(F.data.startswith("delete:"))
async def process_delete(callback: types.CallbackQuery):
    await callback.answer()

    reminder_id = int(callback.data.split(":")[1])
    deleted = delete_reminder(reminder_id, callback.from_user.id)

    if deleted:
        await callback.message.answer(
            text=f"✅ Нагадування <b>#{reminder_id}</b> видалено.",
            parse_mode="HTML"
        )
    else:
        await callback.message.answer(
            text=f"⚠️ Нагадування <b>#{reminder_id}</b> не знайдено або вже надіслано.",
            parse_mode="HTML"
        )

    # Оновлюємо список після видалення
    reminders = get_user_reminders(callback.from_user.id)
    if not reminders:
        await callback.message.edit_text(
            text="📋 Активних нагадувань більше немає.\n\nДодай нове за допомогою /add",
            parse_mode="HTML"
        )
        return

    builder = InlineKeyboardBuilder()
    lines = []
    for r in reminders:
        dt = datetime.strptime(r['remind_at'], DATE_FORMAT)
        lines.append(
            f"<b>#{r['id']}</b> — {dt.strftime(DATE_FORMAT_DISPLAY)}\n"
            f"📝 {r['text']}"
        )
        builder.button(
            text=f"🗑 Видалити #{r['id']}",
            callback_data=f"delete:{r['id']}"
        )

    builder.adjust(1)

    await callback.message.edit_text(
        text="📋 <b>Активні нагадування:</b>\n\n" + "\n\n".join(lines),
        reply_markup=builder.as_markup(),
        parse_mode="HTML"
    )
