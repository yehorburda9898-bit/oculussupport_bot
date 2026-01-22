import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

# --- НАСТРОЙКИ ---
TOKEN = "8349207904:AAH2FRjtWA0v52oz4iaphu7YH_z1G42FNoA"
GROUP_ID = -1001234567890  # СЮДА ВПИШИ ID ВАШЕЙ ГРУППЫ (со знаком минус)
ADMIN_IDS = [123456789]    # ВПИШИ СВОЙ ID И ID ДРУГИХ АДМИНОВ ЧЕРЕЗ ЗАПЯТУЮ

bot = Bot(token=TOKEN)
dp = Dispatcher()

# --- РАБОТА С БАЗОЙ ДАННЫХ ---
def init_db():
    conn = sqlite3.connect("users.db")
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()

def add_user(user_id):
    conn = sqlite3.connect("users.db")
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def get_all_users():
    conn = sqlite3.connect("users.db")
    cur = conn.cursor()
    cur.execute("SELECT user_id FROM users")
    users = [row[0] for row in cur.fetchall()]
    conn.close()
    return users

# --- СОСТОЯНИЯ ---
class Application(StatesGroup):
    role = State()
    nickname = State()
    age = State()
    link = State()

class Broadcast(StatesGroup):
    text = State()

# --- КЛАВИАТУРЫ ---
def main_menu():
    kb = [
        [InlineKeyboardButton(text="💎 Стать Модером", callback_data="apply_Модератор")],
        [InlineKeyboardButton(text="🎬 Стать YT / TT", callback_data="apply_Медиа")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# --- КОМАНДЫ ---
@dp.message(Command("start"))
async def start(message: types.Message):
    add_user(message.from_user.id) # Сохраняем челика в базу для рассылки
    await message.answer(
        f"👋 Привет, {message.from_user.first_name}!\nЭто бот заявок сервера **Oculus**. Выбери роль:",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )

# --- ОБРАБОТКА ЗАЯВОК ---
@dp.callback_query(F.data.startswith("apply_"))
async def start_app(callback: types.CallbackQuery, state: FSMContext):
    role = callback.data.split("_")[1]
    await state.update_data(role=role)
    await callback.message.answer(f"Ты выбрал роль: {role}\n\nНапиши свой игровой ник:")
    await state.set_state(Application.nickname)

@dp.message(Application.nickname)
async def process_nick(message: types.Message, state: FSMContext):
    await state.update_data(nickname=message.text)
    await message.answer("Сколько тебе лет?")
    await state.set_state(Application.age)

@dp.message(Application.age)
async def process_age(message: types.Message, state: FSMContext):
    await state.update_data(age=message.text)
    await message.answer("Скинь ссылку на свой канал или соцсеть:")
    await state.set_state(Application.link)

@dp.message(Application.link)
async def finish_app(message: types.Message, state: FSMContext):
    data = await state.get_data()
    user_tag = f"@{message.from_user.username}" if message.from_user.username else "Нет тега"

    # Текст для админов в группу
    report = (
        f"📩 **НОВАЯ ЗАЯВКА**\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 **Игрок:** {user_tag}\n"
        f"🆔 **ID:** `{message.from_user.id}`\n"
        f"🔹 **Роль:** {data['role']}\n"
        f"🔹 **Ник:** {data['nickname']}\n"
        f"🔹 **Возраст:** {data['age']}\n"
        f"🔗 **Ссылка:** {message.text}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Принять", callback_data=f"accept_{message.from_user.id}"),
         InlineKeyboardButton(text="❌ Отказать", callback_data=f"decline_{message.from_user.id}")]
    ])

    await bot.send_message(GROUP_ID, report, reply_markup=kb, parse_mode="Markdown")
    await message.answer("✅ Заявка отправлена! Жди ответа от администрации.")
    await state.clear()

# --- КНОПКИ ПРИНЯТЬ/ОТКАЗАТЬ ---
@dp.callback_query(F.data.startswith(("accept_", "decline_")))
async def decision(callback: types.CallbackQuery):
    action, user_id = callback.data.split("_")

    if action == "accept":
        try:
            await bot.send_message(user_id, "✨ **Поздравляем!** Твоя заявка одобрена. Напиши администратору в ЛС.")
            await callback.message.edit_text(callback.message.text + "\n\n🟢 **СТАТУС: ПРИНЯТ**")
        except:
            await callback.answer("Не удалось отправить сообщение (бот заблокирован?)")
    else:
        try:
            await bot.send_message(user_id, "❌ К сожалению, твоя заявка отклонена.")
            await callback.message.edit_text(callback.message.text + "\n\n🔴 **СТАТУС: ОТКЛОНЕН**")
        except:
            await callback.answer("Не удалось отправить сообщение.")

# --- РАССЫЛКА (ОБЪЯВЛЕНИЯ) ---
@dp.message(Command("broadcast"))
async def start_broadcast(message: types.Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return
    await message.answer("📢 Напиши текст объявления, который увидят ВСЕ пользователи бота:")
    await state.set_state(Broadcast.text)

@dp.message(Broadcast.text)
async def send_broadcast(message: types.Message, state: FSMContext):
    users = get_all_users()
    count = 0
    for user_id in users:
        try:
            await bot.send_message(user_id, f"📢 **ОБЪЯВЛЕНИЕ**\n\n{message.text}", parse_mode="Markdown")
            count += 1
            await asyncio.sleep(0.05) # Защита от спам-фильтра телеграма
        except:
            pass
    await message.answer(f"✅ Рассылка завершена! Получили человек: {count}")
    await state.clear()

async def main():
    init_db()
    print("Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())