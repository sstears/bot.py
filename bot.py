import asyncio
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

TOKEN = "8570873007:AAGzRZDfYtOa5kdZXnq6afrebhZvoytRyoY"
ADMIN_ID = 5276069260
CHANNEL = "@websnft"

participants = 53247

bot = Bot(token=TOKEN)
dp = Dispatcher()

# ================== FSM ==================
class CreateCheck(StatesGroup):
    reward_type = State()
    amount = State()
    activations = State()
    photo = State()

# ================== БАЗА ==================
db = sqlite3.connect("checks.db")
sql = db.cursor()

sql.execute("""
CREATE TABLE IF NOT EXISTS checks (
    check_id TEXT PRIMARY KEY,
    reward_type TEXT,
    amount INTEGER,
    total INTEGER,
    used INTEGER DEFAULT 0,
    photo_id TEXT
)
""")

sql.execute("""
CREATE TABLE IF NOT EXISTS activations (
    check_id TEXT,
    user_id INTEGER
)
""")
db.commit()

# ================== START ==================
@dp.message(Command("start"))
async def start(message: types.Message):
    if not message.text:
        return
    args = message.text.split()

    # ---- ЧЕК ----
    if len(args) > 1 and args[1].startswith("check_"):
        check_id = args[1].replace("check_", "")
        await activate_check(message, check_id)
        return

    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="⭐ Звёзды", callback_data="stars")]
    ])
    await message.answer_photo(
        photo=types.FSInputFile("static/images/start.jpg"),
        caption=f"<b>Привет 👋\nЧто хочешь получить?\n\n👥 Участников: {participants}</b>",
        reply_markup=kb,
        parse_mode="HTML"
    )

# ================== ЧЕК ЛОГИКА ==================
async def activate_check(message, check_id):
    user_id = message.from_user.id

    # ---- ПРОВЕРКА ПОДПИСКИ ПЕРЕД АКТИВАЦИЕЙ ----
    try:
        member = await bot.get_chat_member(CHANNEL, user_id)
        if member.status not in ("member", "administrator", "creator"):
            kb = types.InlineKeyboardMarkup(inline_keyboard=[
                [types.InlineKeyboardButton(text="📢 Подписаться", url=f"https://t.me/{CHANNEL.replace('@', '')}")],
                [types.InlineKeyboardButton(text="✅ Проверить", callback_data="check")]
            ])
            await message.answer("<b>❌ Для активации чека необходимо подписаться на наш канал!</b>", reply_markup=kb, parse_mode="HTML")
            return
    except Exception:
        await message.answer("<b>❌ Ошибка проверки подписки. Попробуйте позже.</b>", parse_mode="HTML")
        return

    sql.execute("SELECT total, used, reward_type, amount, photo_id FROM checks WHERE check_id=?", (check_id,))
    row = sql.fetchone()

    if not row:
        await message.answer("❌ Чек не найден")
        return

    total, used, reward_type, amount, photo_id = row
    if used >= total:
        await message.answer("❌ Чек закончился")
        return

    sql.execute(
        "SELECT 1 FROM activations WHERE check_id=? AND user_id=?",
        (check_id, user_id)
    )
    if sql.fetchone():
        await message.answer("❌ Ты уже активировал этот чек")
        return

    sql.execute("INSERT INTO activations VALUES (?, ?)", (check_id, user_id))
    sql.execute("UPDATE checks SET used = used + 1 WHERE check_id=?", (check_id,))
    db.commit()

    await message.answer(f"⏳ Чек на {amount} {reward_type} принят\nОжидайте ваш приз 🎁")

    await bot.send_message(
        ADMIN_ID,
        f"🎟 АКТИВАЦИЯ ЧЕКА\nID: {check_id}\nТип: {reward_type}\nКол-во: {amount}\n👤 {user_id}"
    )

# ================== ТВОЯ ЛОГИКА ==================
@dp.callback_query(lambda c: c.data == "stars")
async def stars(call: types.CallbackQuery):
    await call.answer()
    if call.message and isinstance(call.message, types.Message):
        try:
            await call.message.delete()
        except Exception:
            pass

    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="📢 Подписаться", url="https://t.me/websnft")],
        [types.InlineKeyboardButton(text="✅ Проверить", callback_data="check")]
    ])
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer(
            "<b>📢 Подпишись на канал для продолжения:</b>",
            reply_markup=kb,
            parse_mode="HTML"
        )

@dp.callback_query(lambda c: c.data == "check")
async def check(call: types.CallbackQuery):
    await call.answer()
    try:
        member = await bot.get_chat_member(CHANNEL, call.from_user.id)
        if member.status not in ("member", "administrator", "creator"):
            await call.answer("❌ Ты не подписался", show_alert=True)
            return
    except Exception:
        await call.answer("❌ Ошибка проверки подписки", show_alert=True)
        return

    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="📤 Отправить скриншот", callback_data="screen")]
    ])
    if call.message and isinstance(call.message, types.Message):
        try:
            await call.message.delete()
        except Exception:
            pass
        await call.message.answer_photo(
            photo=types.FSInputFile("static/images/prize.jpg"),
            caption="<b>🎉 ПОЛУЧАЮТ РАНДОМНЫЕ ЛЮДИ — НЕ ВСЕ\n\n"
                    "⭐ Количество: 15\n\n"
                    "1️⃣ Поставить лайк на комментарий из TikTok, от которого вы о нас узнали с юзом @freestarsweb_bot\n\n"
                    "2️⃣ Написать в ответ на него: правда работает\n\n"
                    "Отправьте боту 1 скриншот выполнения\n\n"
                    "После этого вы получите первое задание.</b>",
            reply_markup=kb,
            parse_mode="HTML"
        )

# ================== АДМИН ПАНЕЛЬ ==================
@dp.message(Command("admin"), F.from_user.id == ADMIN_ID)
async def admin_panel(message: types.Message):
    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="🎟 Создать чек", callback_data="admin_create_check")],
        [types.InlineKeyboardButton(text="📊 Статистика", callback_data="admin_stats")]
    ])
    await message.answer("<b>👮 Админ-панель</b>", reply_markup=kb, parse_mode="HTML")

@dp.callback_query(lambda c: c.data == "admin_create_check", F.from_user.id == ADMIN_ID)
async def admin_create_check_start(call: types.CallbackQuery, state: FSMContext):
    await call.message.answer("<b>Введите название приза (например: Алмазы, Мишки, Подписка):</b>", parse_mode="HTML")
    await state.set_state(CreateCheck.reward_type)
    await call.answer()

@dp.message(CreateCheck.reward_type)
async def process_type(message: types.Message, state: FSMContext):
    await state.update_data(reward_type=message.text)
    await message.answer(f"<b>Введите количество {message.text}:</b>", parse_mode="HTML")
    await state.set_state(CreateCheck.amount)

@dp.message(CreateCheck.amount)
async def process_amount(message: types.Message, state: FSMContext):
    if not message.text or not message.text.isdigit():
        await message.answer("Введите число!")
        return
    await state.update_data(amount=int(message.text))
    await message.answer("<b>Введите количество активаций:</b>", parse_mode="HTML")
    await state.set_state(CreateCheck.activations)

@dp.message(CreateCheck.activations)
async def process_activations(message: types.Message, state: FSMContext):
    if not message.text or not message.text.isdigit():
        await message.answer("Введите число!")
        return
    await state.update_data(activations=int(message.text))
    await message.answer("<b>Отправьте фото для чека (или напишите 'пропустить'):</b>", parse_mode="HTML")
    await state.set_state(CreateCheck.photo)

@dp.message(CreateCheck.photo)
@dp.message(F.photo, CreateCheck.photo)
async def process_photo(message: types.Message, state: FSMContext):
    import random
    import string
    
    data = await state.get_data()
    check_id = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
    
    photo_id = "default"
    if message.photo:
        photo_id = message.photo[-1].file_id
    elif message.text and message.text.lower() == "пропустить":
        photo_id = "default"
    else:
        # Если прислали текст, но не "пропустить" - игнорируем или просим фото
        if not message.photo:
            await message.answer("Пожалуйста, отправьте фото или напишите 'пропустить'")
            return
    
    sql.execute(
        "INSERT INTO checks (check_id, reward_type, amount, total, photo_id) VALUES (?, ?, ?, ?, ?)",
        (check_id, data['reward_type'], data['amount'], data['activations'], photo_id)
    )
    db.commit()
    
    bot_info = await bot.get_me()
    check_link = f"https://t.me/{bot_info.username}?start=check_{check_id}"
    
    kb = types.InlineKeyboardMarkup(inline_keyboard=[
        [types.InlineKeyboardButton(text="🎁 Получить чек", url=check_link)]
    ])
    
    caption = (
        f"<b>💎 Чек создан!</b>\n\n"
        f"<b>{data['reward_type']}: {data['amount']}</b>\n"
        f"<b>Активаций: {data['activations']}</b>\n\n"
        f"<b>Нажми кнопку ниже, чтобы\nактивировать чек</b>"
    )
    
    if photo_id != "default":
        await message.answer_photo(photo=photo_id, caption=caption, reply_markup=kb, parse_mode="HTML")
    else:
        try:
            await message.answer_photo(photo=types.FSInputFile("static/images/bears.jpg"), caption=caption, reply_markup=kb, parse_mode="HTML")
        except:
            await message.answer(caption, reply_markup=kb, parse_mode="HTML")
    
    await state.clear()

@dp.callback_query(lambda c: c.data == "admin_stats", F.from_user.id == ADMIN_ID)
async def admin_stats(call: types.CallbackQuery):
    sql.execute("SELECT COUNT(*) FROM checks")
    checks_count = sql.fetchone()[0]
    sql.execute("SELECT COUNT(*) FROM activations")
    acts_count = sql.fetchone()[0]
    
    await call.message.answer(f"<b>📊 Статистика</b>\n\nВсего чеков: {checks_count}\nВсего активаций: {acts_count}", parse_mode="HTML")
    await call.answer()

@dp.callback_query(lambda c: c.data == "screen")
async def screen_btn(call: types.CallbackQuery):
    await call.answer()
    if call.message and isinstance(call.message, types.Message):
        await call.message.answer("📤 Отправь скриншот")

@dp.message(F.photo)
async def photo(message: types.Message):
    global participants
    participants += 1
    await message.forward(ADMIN_ID)
    await message.answer("✅ Скрин принят!\n⏳ Ожидай проверку")

async def main():
    print("BOT STARTED")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
