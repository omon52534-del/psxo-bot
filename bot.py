import asyncio
import random
import sqlite3
import os
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "9200160630:AAGUT1v9TTKM5d9naIC861MdZ8WInB2ecy0"
bot = Bot(token=TOKEN)
dp = Dispatcher()

# ================= БАЗА ДАННЫХ =================
DB_PATH = "ntd2.db"

def db_init():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH) # Сбрасываем базу для теста, потом уберем
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, gold INTEGER DEFAULT 1000, gems INTEGER DEFAULT 50, gingerbreads INTEGER DEFAULT 300)")
    cur.execute("CREATE TABLE IF NOT EXISTS inventory (user_id INTEGER, unit_name TEXT, enchant TEXT DEFAULT 'Нет', is_shiny INTEGER DEFAULT 0, PRIMARY KEY(user_id, unit_name))")
    cur.execute("CREATE TABLE IF NOT EXISTS team (user_id INTEGER, unit_name TEXT, PRIMARY KEY(user_id, unit_name))")
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT gold, gems, gingerbreads FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None:
        cur.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        gold, gems, gingerbreads = 1000, 50, 300
    else:
        gold, gems, gingerbreads = row
    conn.close()
    return {"gold": gold, "gems": gems, "gingerbreads": gingerbreads}

def add_currency(user_id, column, amount):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(f"UPDATE users SET {column} = {column} + ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()

def spend_currency(user_id, column, amount):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(f"SELECT {column} FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None or row[0] < amount:
        conn.close()
        return False
    cur.execute(f"UPDATE users SET {column} = {column} - ? WHERE user_id = ?", (amount, user_id))
    conn.commit()
    conn.close()
    return True

def get_inventory(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT unit_name, enchant, is_shiny FROM inventory WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

def add_unit(user_id, unit_name):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO inventory (user_id, unit_name) VALUES (?, ?)", (user_id, unit_name))
    conn.commit()
    conn.close()

def get_team(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT unit_name FROM team WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return [r[0] for r in rows]

def add_to_team(user_id, unit_name):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO team (user_id, unit_name) VALUES (?, ?)", (user_id, unit_name))
    conn.commit()
    conn.close()

def remove_from_team(user_id, unit_name):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM team WHERE user_id = ? AND unit_name = ?", (user_id, unit_name))
    conn.commit()
    conn.close()

# ================= ЮНИТЫ (ИЗ NTD 2) =================
STANDARD_UNITS = {
    "Slingshotter": ["Common", 10], "Recon": ["Common", 12], "Knight": ["Common", 15],
    "Soldier": ["Rare", 28], "Paintballer": ["Rare", 32], "Market": ["Rare", 35],
    "Shotgunner": ["Epic", 65], "Marksman": ["Epic", 75], "Demoman": ["Epic", 80],
    "Pyromancer": ["Legendary", 160], "Officer": ["Legendary", 175], "Musician": ["Legendary", 185],
    "Railgunner": ["Mythical", 420], "Minigunner": ["Mythical", 450], "Catalyst": ["Mythical", 480],
    "Vortex": ["Ultra", 1300], "Deathspeaker": ["Ultra", 1500], "Armageddon": ["Ultra", 1800]
}

EVENT_UNITS = {
    "Gingerbread": ["Rare", 40], "Santa Claus": ["Epic", 95], "ExoSanta": ["Legendary", 220],
    "Elf": ["Mythical", 520], "Frosty": ["Ultra", 2000]
}

ALL_UNITS = {**STANDARD_UNITS, **EVENT_UNITS}

RARITY_WEIGHTS = {
    "Common": 51.49, "Rare": 30.89, "Epic": 15.45,
    "Legendary": 2.06, "Mythical": 0.103, "Ultra": 0.0103
}

ENCHANTS_POOL = [
    ("Sharp I (+10%)", 1.10), ("Sharp II (+20%)", 1.20), ("Sharp III (+35%)", 1.35),
    ("Swift I (+10%)", 1.10), ("Swift II (+20%)", 1.20), ("Swift III (+35%)", 1.35),
    ("Deadly I (+15%)", 1.15), ("Deadly II (+25%)", 1.25), ("Deadly III (+40%)", 1.40),
    ("Sniper I (+20%)", 1.20), ("Sniper II (+35%)", 1.35), ("Sniper III (+50%)", 1.50),
    ("Godly (+150%)", 2.50)
]

# ================= КЛАВИАТУРЫ =================
def main_menu():
    kb = [
        [KeyboardButton(text="🪙 Саммон (250 Gold)"), KeyboardButton(text="🪙 Саммон x10 (2,250 Gold)")],
        [KeyboardButton(text="🎄 Xmas Саммон (150 🍪)"), KeyboardButton(text="⚔️ В катку")],
        [KeyboardButton(text="🎒 Отряд и Юниты"), KeyboardButton(text="✨ Зачарование (25 💎)")],
        [KeyboardButton(text="👤 Профиль")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

# ================= ХЭНДЛЕРЫ =================
@dp.message(Command("start"))
async def start(message: Message):
    get_user(message.from_user.id)
    await message.answer(
        "Добро пожаловать в **Noob Tower Defense 2**!\n"
        "• Крути саммон и выбивай юнитов (шанс **Shiny** — 1%)\n"
        "• Собирай отряд до 5 башен и зачаровывай их за 25 Gems\n"
        "• Проходи волны на сложности Easy, Medium или Hard",
        parse_mode="Markdown", reply_markup=main_menu()
    )

@dp.message(F.text == "👤 Профиль")
async def profile(message: Message):
    uid = message.from_user.id
    u = get_user(uid)
    team = get_team(uid)
    inv = get_inventory(uid)
    
    team_lines = []
    for unit in team:
        team_lines.append(unit)
        
    text = (
        f"📊 **Профиль NTD 2:**\n"
        f"🪙 Gold: {u['gold']} | 💎 Gems: {u['gems']} | 🍪 Пряники: {u['gingerbreads']}\n"
        f"🛡 Отряд ({len(team)}/5): {', '.join(team_lines) if team_lines else 'Пусто'}\n"
        f"🎒 Всего юнитов: {len(inv)}"
    )
    await message.answer(text, parse_mode="Markdown")

def roll_unit(pool):
    rarities = list(RARITY_WEIGHTS.keys())
    weights = list(RARITY_WEIGHTS.values())
    chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]
    
    available = [name for name, data in pool.items() if data[0] == chosen_rarity]
    if not available:
        available = list(pool.keys())
        
    dropped = random.choice(available)
    is_shiny = random.random() < 0.01
    return dropped, chosen_rarity, is_shiny

# --- САММОН ---
@dp.message(F.text == "🪙 Саммон (250 Gold)")
async def summon_one(message: Message):
    uid = message.from_user.id
    if not spend_currency(uid, "gold", 250):
        await message.answer("❌ Нужно 250 Gold! Проходи волны в катке.")
        return

    unit, rarity, is_shiny = roll_unit(STANDARD_UNITS)
    add_unit(uid, unit)
    shiny_tag = "🌟 SHINY " if is_shiny else ""
    await message.answer(f"🎉 Выпал: **{shiny_tag}{unit}** [{rarity}]", parse_mode="Markdown")

@dp.message(F.text == "🪙 Саммон x10 (2,250 Gold)")
async def summon_ten(message: Message):
    uid = message.from_user.id
    if not spend_currency(uid, "gold", 2250):
        await message.answer("❌ Нужно 2,250 Gold!")
        return

    lines = []
    for _ in range(10):
        unit, rarity, is_shiny = roll_unit(STANDARD_UNITS)
        add_unit(uid, unit)
        s_tag = "🌟" if is_shiny else ""
        lines.append(f"• {s_tag}**{unit}** [{rarity}]")
    await message.answer("🎰 **x10 Саммон NTD 2:**\n\n" + "\n".join(lines), parse_mode="Markdown")

# --- ОТРЯД ---
@dp.message(F.text == "🎒 Отряд и Юниты")
async def manage_team(message: Message):
    uid = message.from_user.id
    inv = get_inventory(uid)
    team = get_team(uid)
    
    if not inv:
        await message.answer("❌ У тебя нет юнитов! Сделай Саммон.")
        return

    markup = InlineKeyboardMarkup(inline_keyboard=[])
    for unit_data in inv:
        unit = unit_data[0]
        is_shiny = unit_data[2]
        sel = "✅ " if unit in team else ""
        sh = "🌟" if is_shiny else ""
        rarity = ALL_UNITS[unit][0]
        markup.inline_keyboard.append([InlineKeyboardButton(text=f"{sel}{sh}{unit} [{rarity}]", callback_data=f"team_{unit}")])
        
    await message.answer("Выбери до 5 башен в отряд:", reply_markup=markup)

@dp.callback_query(F.data.startswith("team_"))
async def toggle_team(call: CallbackQuery):
    uid = call.from_user.id
    unit = call.data.replace("team_", "")
    team = get_team(uid)
    
    if unit in team:
        remove_from_team(uid, unit)
        await call.answer(f"❌ {unit} убран из отряда")
    else:
        if len(team) >= 5:
            await call.answer("❌ Максимум 5 башен в отряде!", show_alert=True)
            return
        add_to_team(uid, unit)
        await call.answer(f"✅ {unit} добавлен в отряд")
        
    # Обновляем сообщение
    inv = get_inventory(uid)
    team = get_team(uid)
    markup = InlineKeyboardMarkup(inline_keyboard=[])
    for unit_data in inv:
        u = unit_data[0]
        is_shiny = unit_data[2]
        sel = "✅ " if u in team else ""
        sh = "🌟" if is_shiny else ""
        rarity = ALL_UNITS[u][0]
        markup.inline_keyboard.append([InlineKeyboardButton(text=f"{sel}{sh}{u} [{rarity}]", callback_data=f"team_{u}")])
        
    await call.message.edit_reply_markup(reply_markup=markup)

# --- ЗАГЛУШКИ ---
@dp.message(F.text == "⚔️ В катку")
async def battle_stub(message: Message):
    await message.answer("🚧 Катка (волны) будет добавлена в следующем обновлении!")

async def main():
    db_init()
    print("✅ Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
