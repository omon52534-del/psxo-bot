import asyncio
import logging
import random
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "9200160630:AAGUT1v9TTKM5d9naIC861MdZ8WInB2ecy0"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "pets.db"

# ================= БАЗА ДАННЫХ =================

def db_init():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            gems INTEGER DEFAULT 500
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS pets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            pet_name TEXT,
            rarity TEXT,
            UNIQUE(user_id, pet_name)
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS deck (
            user_id INTEGER,
            slot INTEGER,
            pet_name TEXT,
            rarity TEXT,
            PRIMARY KEY (user_id, slot)
        )
    """)
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT gems FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None:
        cur.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        gems = 500
    else:
        gems = row[0]
    conn.close()
    return gems

def add_gems(user_id, amount):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET gems = gems + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def spend_gems(user_id, amount):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT gems FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None or row[0] < amount:
        conn.close()
        return False
    cur.execute("UPDATE users SET gems = gems - ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()
    return True

def add_pet(user_id, pet_name, rarity):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO pets (user_id, pet_name, rarity) VALUES (?, ?, ?)",
        (user_id, pet_name, rarity)
    )
    conn.commit()
    conn.close()

def get_pets(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT pet_name, rarity FROM pets WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

# ================= КОЛОДА =================

RARITY_ORDER = ["Secret", "Exclusive", "Mythical", "Legendary", "Epic", "Rare", "Basic"]

def get_deck(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT slot, pet_name, rarity FROM deck WHERE user_id = ? ORDER BY slot", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

def auto_build_deck(user_id, slots=6):
    pets = get_pets(user_id)
    if not pets:
        return []
    pets.sort(key=lambda p: RARITY_ORDER.index(p[1]) if p[1] in RARITY_ORDER else 99)
    top = pets[:slots]
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM deck WHERE user_id = ?", (user_id,))
    for i, (name, rarity) in enumerate(top):
        cur.execute(
            "INSERT INTO deck (user_id, slot, pet_name, rarity) VALUES (?, ?, ?, ?)",
            (user_id, i, name, rarity)
        )
    conn.commit()
    conn.close()
    return top

# ================= СУНДУКИ =================

CHESTS = {
    "cracked": {
        "name": "🥚 Cracked Egg",
        "cost": 0,
        "pets": [
            ("🐱 Cat", "Basic", 40.0),
            ("🐶 Dog", "Basic", 30.0),
            ("🐰 Bunny", "Basic", 20.0),
            ("🦊 Fox", "Rare", 8.0),
            ("🐉 Baby Dragon", "Epic", 1.8),
            ("👑 Golden Cat", "Legendary", 0.2),
        ]
    },
    "geode": {
        "name": "💎 Geode Egg",
        "cost": 200,
        "pets": [
            ("🦇 Basic Bat", "Basic", 50.0),
            ("🦎 Gecko", "Rare", 30.0),
            ("🐢 Turtle", "Epic", 15.0),
            ("🦅 Eagle", "Epic", 4.0),
            ("🌟 Immortuus", "Legendary", 0.9),
            ("🔥 Mythic Dragon", "Mythical", 0.1),
        ]
    },
    "exclusive": {
        "name": "🎁 Exclusive Egg",
        "cost": 800,
        "pets": [
            ("🐾 Exclusive Cat", "Exclusive", 60.0),
            ("🐕 Exclusive Dog", "Exclusive", 25.0),
            ("🦄 Huge Unicorn", "Exclusive", 10.0),
            ("🐲 Huge Dragon", "Exclusive", 4.0),
            ("👑 Titanic Pet", "Exclusive", 0.99),
            ("💀 Secret Reaper", "Secret", 0.01),
        ]
    },
}

RARITY_EMOJI = {
    "Basic": "⚪", "Rare": "🔵", "Epic": "🟣",
    "Legendary": "🟡", "Mythical": "🔴",
    "Exclusive": "🟠", "Secret": "⚫",
}

LOCATIONS = {
    "loc_spawn": "🏠 Spawn",
    "loc_fantasy": "🧚 Fantasy World",
    "loc_tech": "🤖 Tech World",
    "loc_ocean": "🌊 Axolotl Ocean",
    "loc_pixel": "👾 Pixel World",
}

def roll_pet(chest_key):
    pets = CHESTS[chest_key]["pets"]
    total = sum(p[2] for p in pets)
    r = random.uniform(0, total)
    cumulative = 0
    for name, rarity, chance in pets:
        cumulative += chance
        if r <= cumulative:
            return name, rarity
    return pets[-1][0], pets[-1][1]

# ================= КЛАВИАТУРЫ =================

def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="▶️ Играть", callback_data="play")
    kb.button(text="🎁 Сундуки", callback_data="chests")
    kb.button(text="🃏 Авто-колода", callback_data="auto_deck")
    kb.button(text="🎒 Инвентарь", callback_data="inventory")
    kb.button(text="💰 Баланс", callback_data="balance")
    kb.button(text="ℹ️ О боте", callback_data="about")
    kb.adjust(2, 2, 2)
    return kb.as_markup()

def locations_menu():
    kb = InlineKeyboardBuilder()
    for key, name in LOCATIONS.items():
        kb.button(text=name, callback_data=key)
    kb.button(text="⬅️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def start_game_menu(loc_key):
    kb = InlineKeyboardBuilder()
    kb.button(text="🚀 Начать", callback_data=f"start_{loc_key}")
    kb.button(text="⬅️ Назад", callback_data="play")
    kb.adjust(1)
    return kb.as_markup()

def after_game_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="🏠 В меню", callback_data="back_main")
    return kb.as_markup()

def chests_menu():
    kb = InlineKeyboardBuilder()
    for key, chest in CHESTS.items():
        cost = "бесплатно" if chest["cost"] == 0 else f"{chest['cost']} 💎"
        kb.button(text=f"{chest['name']} — {cost}", callback_data=f"open_{key}")
    kb.button(text="⬅️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

# ================= ХЭНДЛЕРЫ =================

@dp.message(Command("start"))
async def cmd_start(message: Message):
    get_user(message.from_user.id)
    await message.answer(
        "👋 Привет! Это бот в стиле <b>Pet Simulator X</b>.\n\n"
        "🎁 Открывай сундуки, собирай петов, копи гемы!",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "back_main")
async def cb_back_main(call: CallbackQuery):
    await call.message.edit_text("🏠 Главное меню:", reply_markup=main_menu())
    await call.answer()

@dp.callback_query(F.data == "play")
async def cb_play(call: CallbackQuery):
    await call.message.edit_text("🗺 <b>Выбери локацию:</b>", reply_markup=locations_menu(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data.in_(LOCATIONS.keys()))
async def cb_choose_location(call: CallbackQuery):
    await call.message.edit_text(
        f"Ты выбрал: <b>{LOCATIONS[call.data]}</b>\n\nГотов?",
        reply_markup=start_game_menu(call.data),
        parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data.startswith("start_"))
async def cb_start_game(call: CallbackQuery):
    loc_key = call.data.replace("start_", "")
    add_gems(call.from_user.id, 50)
    await call.message.edit_text(
        f"🚀 Ты в <b>{LOCATIONS.get(loc_key, '?')}</b>!\n\n💰 +50 гемов за визит!",
        reply_markup=after_game_menu(),
        parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "chests")
async def cb_chests(call: CallbackQuery):
    gems = get_user(call.from_user.id)
    await call.message.edit_text(
        f"🎁 <b>Сундуки</b>\n\n💰 У тебя: <b>{gems}</b> гемов\n\nВыбери сундук:",
        reply_markup=chests_menu(),
        parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data.startswith("open_"))
async def cb_open_chest(call: CallbackQuery):
    chest_key = call.data.replace("open_", "")
    chest = CHESTS.get(chest_key)
    if not chest:
        await call.answer("Неизвестный сундук", show_alert=True)
        return
    uid = call.from_user.id
    cost = chest["cost"]
    if cost > 0 and not spend_gems(uid, cost):
        await call.answer(f"❌ Не хватает гемов! Нужно {cost} 💎", show_alert=True)
        return
    pet_name, rarity = roll_pet(chest_key)
    emoji = RARITY_EMOJI.get(rarity, "❓")
    add_pet(uid, pet_name, rarity)
    gems = get_user(uid)
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Ещё", callback_data=f"open_{chest_key}")
    kb.button(text="⬅️ К сундукам", callback_data="chests")
    kb.adjust(2)
    await call.message.edit_text(
        f"{chest['name']}\n\n🎉 Ты выбил:\n{emoji} <b>{pet_name}</b>\nРедкость: <b>{rarity}</b>\n\n"
        f"💰 Осталось гемов: <b>{gems}</b>",
        reply_markup=kb.as_markup(),
        parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "auto_deck")
async def cb_auto_deck(call: CallbackQuery):
    top = auto_build_deck(call.from_user.id, slots=6)
    if not top:
        await call.answer("❌ У тебя нет петов! Открой сундук.", show_alert=True)
        return
    lines = ["🃏 <b>Авто-колода собрана!</b>\n"]
    for i, (name, rarity) in enumerate(top, 1):
        emoji = RARITY_EMOJI.get(rarity, "❓")
        lines.append(f"{i}. {emoji} {name} — <i>{rarity}</i>")
    lines.append(f"\n📦 Слотов: {len(top)}/6")
    kb = InlineKeyboardBuilder()
    kb.button(text="🔄 Пересобрать", callback_data="auto_deck")
    kb.button(text="⬅️ В меню", callback_data="back_main")
    kb.adjust(2)
    await call.message.edit_text("\n".join(lines), reply_markup=kb.as_markup(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "inventory")
async def cb_inventory(call: CallbackQuery):
    pets = get_pets(call.from_user.id)
    if not pets:
        await call.message.edit_text(
            "🎒 <b>Инвентарь пуст</b>\n\nОткрывай сундуки, чтобы получить петов!",
            reply_markup=main_menu(), parse_mode="HTML"
        )
        await call.answer()
        return
    grouped = {}
    for name, rarity in pets:
        grouped.setdefault(rarity, []).append(name)
    lines = [f"🎒 <b>Инвентарь</b> (всего: {len(pets)})\n"]
    for rarity in RARITY_ORDER:
        if rarity in grouped:
            emoji = RARITY_EMOJI.get(rarity, "❓")
            lines.append(f"\n{emoji} <b>{rarity}</b> ({len(grouped[rarity])}):")
            for name in grouped[rarity][:10]:
                lines.append(f"  • {name}")
            if len(grouped[rarity]) > 10:
                lines.append(f"  <i>... и ещё {len(grouped[rarity]) - 10}</i>")
    await call.message.edit_text("\n".join(lines), reply_markup=main_menu(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "balance")
async def cb_balance(call: CallbackQuery):
    gems = get_user(call.from_user.id)
    pets = get_pets(call.from_user.id)
    await call.message.edit_text(
        f"💰 <b>Твой профиль</b>\n\n💎 Гемы: <b>{gems}</b>\n🐾 Петов: <b>{len(pets)}</b>",
        reply_markup=main_menu(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "about")
async def cb_about(call: CallbackQuery):
    await call.message.edit_text(
        "ℹ️ Бот в стиле <b>Pet Simulator X</b>.\nСундуки, редкости, петы, гемы — всё сохраняется в базе!",
        reply_markup=main_menu(), parse_mode="HTML"
    )
    await call.answer()

# ================= ЗАПУСК =================

async def main():
    db_init()
    print("✅ База данных готова")
    print("🤖 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
