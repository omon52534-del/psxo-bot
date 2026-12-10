import asyncio
import logging
import random
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "9200160630:AAGUT1v9TTKM5d9naIC861MdZ8WInB2ecy0"

# Твой Telegram ID уже вставлен!
ADMIN_ID = 8683982026 

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "pets.db"

def db_init():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, gems INTEGER DEFAULT 500, location TEXT DEFAULT 'loc_spawn')")
    cur.execute("CREATE TABLE IF NOT EXISTS pets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, pet_name TEXT, rarity TEXT, mutation INTEGER DEFAULT 0, UNIQUE(user_id, pet_name))")
    cur.execute("CREATE TABLE IF NOT EXISTS deck (user_id INTEGER, slot INTEGER, pet_name TEXT, rarity TEXT, PRIMARY KEY (user_id, slot))")
    conn.commit()
    conn.close()

def get_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT gems, location FROM users WHERE user_id = ?", (user_id,))
    row = cur.fetchone()
    if row is None:
        cur.execute("INSERT INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        gems, loc = 500, "loc_spawn"
    else:
        gems, loc = row[0], row[1]
    conn.close()
    return gems, loc

def set_location(user_id, location):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("UPDATE users SET location = ? WHERE user_id = ?", (location, user_id))
    conn.commit()
    conn.close()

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

def add_pet(user_id, pet_name, rarity, mutation=0):
    if mutation == 1: pet_name = f"👑 Золотой {pet_name}"
    elif mutation == 2: pet_name = f"🌈 Радужный {pet_name}"
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO pets (user_id, pet_name, rarity, mutation) VALUES (?, ?, ?, ?)", (user_id, pet_name, rarity, mutation))
    conn.commit()
    conn.close()

def get_pets(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT pet_name, rarity, mutation FROM pets WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

def sell_auto(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT pet_name, rarity FROM pets WHERE user_id = ? AND mutation = 0 AND rarity != 'Huge'", (user_id,))
    pets_to_sell = cur.fetchall()
    if not pets_to_sell:
        conn.close()
        return 0
    total_gems = 0
    prices = {"Common": 10, "Rare": 30, "Epic": 100, "Legendary": 300, "Mythical": 1000, "Secret": 5000}
    for name, rarity in pets_to_sell:
        total_gems += prices.get(rarity, 0)
        cur.execute("DELETE FROM pets WHERE user_id = ? AND pet_name = ?", (user_id, name))
    cur.execute("UPDATE users SET gems = gems + ? WHERE user_id = ?", (total_gems, user_id))
    conn.commit()
    conn.close()
    return total_gems

# ================= РЕДКОСТИ И СТАТЫ =================
RARITY_ORDER = ["Secret", "Huge", "Mythical", "Legendary", "Epic", "Rare", "Common"]
RARITY_BALL = {"Common": "🟢", "Rare": "🔵", "Epic": "🟣", "Legendary": "🟡", "Mythical": "🔴", "Huge": "💖", "Secret": "⚫"}

STATS = {
    "Common": {"hp": 100, "atk": 15}, "Rare": {"hp": 300, "atk": 35},
    "Epic": {"hp": 800, "atk": 80}, "Legendary": {"hp": 2000, "atk": 200},
    "Mythical": {"hp": 5000, "atk": 500}, "Huge": {"hp": 15000, "atk": 1500},
    "Secret": {"hp": 50000, "atk": 5000}
}

def get_pet_stats(pet_name, rarity, mutation=0):
    base = STATS.get(rarity, STATS["Common"]).copy()
    if mutation == 1: 
        base["hp"] = int(base["hp"] * 1.5); base["atk"] = int(base["atk"] * 1.5)
    elif mutation == 2: 
        base["hp"] = int(base["hp"] * 2.0); base["atk"] = int(base["atk"] * 2.0)
    return base

# ================= ЛОКАЦИИ =================
LOCATIONS = {
    "loc_spawn": {"name": "🏠 Spawn", "zombies": [("🧟 Zombie Cat", "Common"), ("🧟 Zombie Dog", "Common"), ("🧟 Zombie Bunny", "Rare")], "huges": [("💖 Huge Slime", "Huge")]},
    "loc_fantasy": {"name": "🧚 Fantasy World", "zombies": [("🧟 Zombie Wizard", "Rare"), ("🧟 Zombie Unicorn", "Epic"), ("🧟 Zombie Dragon", "Epic")], "huges": [("💖 Huge Dragon", "Huge")]},
    "loc_tech": {"name": "🤖 Tech World", "zombies": [("🤖 Cyborg Dog", "Rare"), ("🤖 Mecha Bat", "Epic"), ("🧟 Zombie Cyborg", "Legendary")], "huges": [("💖 Huge Computer", "Huge")]}
}

# ================= ЯЙЦА =================
CHESTS = {
    "spawn_egg": {
        "name": "🏠 Spawn Egg", "cost": 100,
        "pets": [("💧 Water Slime", "Common", 45.0), ("🔥 Fire Slime", "Common", 25.0), ("🌿 Nature Slime", "Rare", 15.0), ("🌪 Air Slime", "Rare", 8.0), ("🐍 Baby Hydra", "Epic", 5.0), ("🌋 Lava Hydra", "Legendary", 1.5), ("🗿 Stone Golem", "Legendary", 0.45), ("👑 King Slime", "Mythical", 0.049), ("💖 Huge Slime", "Huge", 0.001)]
    },
    "forest_egg": {
        "name": "🧚 Fantasy Egg", "cost": 500,
        "pets": [("🐿 Squirrel", "Common", 40.0), ("🦌 Deer", "Common", 30.0), ("🍄 Mushroom", "Rare", 15.0), ("🧚 Fairy", "Rare", 8.0), ("🧝 Elf", "Epic", 5.0), ("🌳 Treant", "Legendary", 1.5), ("🦄 Unicorn", "Mythical", 0.49), ("💖 Huge Treant", "Huge", 0.01)]
    },
    "tech_egg": {
        "name": "🤖 Tech Egg", "cost": 1000,
        "pets": [("🤖 Basic Robot", "Common", 35.0), ("🐶 Cyber Dog", "Common", 25.0), ("🐱 Neon Cat", "Rare", 20.0), ("🔋 Battery", "Rare", 10.0), ("🦾 Mech Arms", "Epic", 7.0), ("🐉 Robo-Dragon", "Legendary", 2.5), ("🧠 Super Chip", "Mythical", 0.49), ("💖 Huge Computer Cat", "Huge", 0.01)]
    }
}

def roll_pet(chest_key):
    pets = CHESTS[chest_key]["pets"]
    total_chance = sum(p[2] for p in pets)
    r = random.uniform(0, total_chance)
    cumulative = 0
    for name, rarity, chance in pets:
        cumulative += chance
        if r <= cumulative: return name, rarity
    return pets[-1][0], pets[-1][1]

def auto_build_deck(user_id, slots=4):
    pets = get_pets(user_id)
    if not pets: return []
    pets.sort(key=lambda p: RARITY_ORDER.index(p[1]) if p[1] in RARITY_ORDER else 99)
    top = pets[:slots]
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM deck WHERE user_id = ?", (user_id,))
    for i, (name, rarity, mut) in enumerate(top):
        cur.execute("INSERT INTO deck (user_id, slot, pet_name, rarity) VALUES (?, ?, ?, ?)", (user_id, i, name, rarity))
    conn.commit()
    conn.close()
    return top

def get_deck(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT pet_name, rarity FROM deck WHERE user_id = ? ORDER BY slot", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

# ================= КЛАВИАТУРЫ =================
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🛡 Колода"), KeyboardButton(text="⚔️ Играть"), KeyboardButton(text="🎒 Инвентарь")],
            [KeyboardButton(text="👤 Профиль"), KeyboardButton(text="📦 Яйца"), KeyboardButton(text="📖 Индекс")],
            [KeyboardButton(text="🌳 Дерево"), KeyboardButton(text="🏛 Плаза"), KeyboardButton(text="🧬 Трейты")],
            [KeyboardButton(text="📜 Квесты"), KeyboardButton(text="🏆 Лидерборд"), KeyboardButton(text="🌐 Мультиплеер")],
            [KeyboardButton(text="🐞 Ивент")]
        ], resize_keyboard=True
    )

def chests_menu():
    kb = InlineKeyboardBuilder()
    for key, chest in CHESTS.items():
        kb.button(text=f"{chest['name']} — {chest['cost']} 💎", callback_data=f"view_{key}")
    kb.adjust(1)
    return kb.as_markup()

def chest_options_menu(chest_key):
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 x1", callback_data=f"open_{chest_key}_1")
    kb.button(text="🎁 x5", callback_data=f"open_{chest_key}_5")
    kb.button(text="🎁 x10", callback_data=f"open_{chest_key}_10")
    kb.button(text="💰 Автопродажа (хлам)", callback_data="auto_sell")
    kb.button(text="⬅️ Назад", callback_data="chests")
    kb.adjust(3, 2)
    return kb.as_markup()

def play_menu_kb():
    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать зомби", callback_data="hunt_zombie")
    kb.button(text="🗺 Сменить локацию", callback_data="change_loc")
    kb.adjust(1)
    return kb.as_markup()

# ================= ХЭНДЛЕРЫ =================
@dp.message(Command("start"))
async def cmd_start(message: Message):
    get_user(message.from_user.id)
    await message.answer("👋 Привет! Используй кнопки внизу.", reply_markup=get_main_keyboard())

@dp.message(F.text == "📦 Яйца")
async def text_chests(message: Message):
    gems, _ = get_user(message.from_user.id)
    await message.answer(f"🥚 <b>Яйца</b>\n\n💰 У тебя: <b>{gems}</b> 💎\n\nВыбери яйцо:", reply_markup=chests_menu(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("view_"))
async def cb_view_chest(call: CallbackQuery):
    chest_key = call.data.replace("view_", "")
    chest = CHESTS[chest_key]
    gems, _ = get_user(call.from_user.id)
    
    text = f"📦 <b>{chest['name']}</b>\n\n💰 Цена: <b>{chest['cost']}</b> 💎 | Баланс: <b>{gems}</b> 💎\n"
    text += "🌟 Шанс Золотого: 1% | 🌈 Шанс Радужного: 0.1%\n"
    text += "━━━━━━━━━━━━━━━━━━━━\n<b>Шансы выпадения:</b>\n"
    
    sorted_pets = sorted(chest["pets"], key=lambda p: RARITY_ORDER.index(p[1]) if p[1] in RARITY_ORDER else 99)
    for name, rarity, chance in sorted_pets:
        ball = RARITY_BALL.get(rarity, "❓")
        text += f"{ball} {name} — <b>{chance:.6f}%</b>\n"
        
    await call.message.edit_text(text, reply_markup=chest_options_menu(chest_key), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data.startswith("open_"))
async def cb_open_chest(call: CallbackQuery):
    parts = call.data.split("_")
    chest_key = parts[1]
    amount = int(parts[2])
    chest = CHESTS.get(chest_key)
    uid = call.from_user.id
    total_cost = chest["cost"] * amount
    
    if not spend_gems(uid, total_cost):
        await call.answer(f"❌ Не хватает гемов! Нужно {total_cost} 💎", show_alert=True)
        return
        
    dropped = []
    for _ in range(amount):
        mutation = 0
        m_roll = random.random()
        if m_roll < 0.001: mutation = 2 
        elif m_roll < 0.011: mutation = 1
            
        p_name, p_rarity = roll_pet(chest_key)
        add_pet(uid, p_name, p_rarity, mutation)
        dropped.append((p_name, p_rarity, mutation))
        
    gems, _ = get_user(uid)
    res_text = ""
    dropped.sort(key=lambda x: (x[2], RARITY_ORDER.index(x[1]) if x[1] in RARITY_ORDER else 99), reverse=True)
    
    for name, rarity, mut in dropped:
        ball = RARITY_BALL.get(rarity, "❓")
        if mut == 1: name = f"👑 Золотой {name}"
        elif mut == 2: name = f"🌈 Радужный {name}"
        res_text += f"{ball} {name} ({rarity})\n"
        
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Ещё", callback_data=f"view_{chest_key}")
    kb.button(text="💰 Автопродажа", callback_data="auto_sell")
    kb.button(text="⬅️ Назад", callback_data="chests")
    kb.adjust(2, 1)
    
    await call.message.edit_text(
        f"Открываем {chest['name']} x{amount}...\n\n🎉 <b>Твой дроп:</b>\n{res_text}\n💰 Осталось гемов: <b>{gems}</b>",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "auto_sell")
async def cb_auto_sell(call: CallbackQuery):
    earned = sell_auto(call.from_user.id)
    if earned == 0:
        await call.answer("❌ Тебе нечего продавать (хлама нет)!", show_alert=True)
    else:
        await call.answer(f"✅ Ты продал весь хлам за {earned} 💎!", show_alert=True)
        await call.message.delete()
        await text_chests(call.message)

@dp.callback_query(F.data == "chests")
async def cb_chests(call: CallbackQuery):
    await text_chests(call.message)
    await call.answer()

@dp.message(F.text == "⚔️ Играть")
async def text_play(message: Message):
    gems, current_loc = get_user(message.from_user.id)
    loc_name = LOCATIONS[current_loc]["name"]
    await message.answer(f"📍 Текущая локация: <b>{loc_name}</b>\n\nГотов к бою?", reply_markup=play_menu_kb(), parse_mode="HTML")

@dp.callback_query(F.data == "change_loc")
async def cb_change_loc(call: CallbackQuery):
    _, current_loc = get_user(call.from_user.id)
    kb = InlineKeyboardBuilder()
    for key, data in LOCATIONS.items():
        prefix = "✅ " if key == current_loc else ""
        kb.button(text=f"{prefix}{data['name']}", callback_data=key)
    kb.button(text="⬅️ Назад", callback_data="play_menu")
    kb.adjust(1)
    await call.message.edit_text("🗺 <b>Выбери локацию:</b>", reply_markup=kb.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data.in_(LOCATIONS.keys()))
async def cb_choose_location(call: CallbackQuery):
    set_location(call.from_user.id, call.data)
    await call.answer(f"Ты переместился в {LOCATIONS[call.data]['name']}!")
    await text_play(call.message)

@dp.callback_query(F.data == "play_menu")
async def cb_play_menu(call: CallbackQuery):
    await text_play(call.message)
    await call.answer()

@dp.callback_query(F.data == "hunt_zombie")
async def cb_choose_diff(call: CallbackQuery):
    kb = InlineKeyboardBuilder()
    kb.button(text="🟢 Easy", callback_data="diff_easy")
    kb.button(text="🟡 Medium", callback_data="diff_medium")
    kb.button(text="🟠 Hard", callback_data="diff_hard")
    kb.button(text="⬅️ Назад", callback_data="play_menu")
    kb.adjust(1)
    await call.message.edit_text("⚔️ <b>Выбери сложность:</b>", reply_markup=kb.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data.startswith("diff_"))
async def cb_hunt_zombie(call: CallbackQuery):
    uid = call.from_user.id
    diff_key = call.data.replace("diff_", "")
    diff_stats = {"easy": 0.5, "medium": 1.0, "hard": 1.8}
    reward_base = {"easy": 20, "medium": 60, "hard": 150}
    
    deck = get_deck(uid)
    if not deck:
        await call.answer("❌ Сначала собери колоду (кнопка «Колода»)!", show_alert=True)
        return
        
    _, current_loc = get_user(uid)
    loc_data = LOCATIONS[current_loc]
    
    huge_drop = None
    if random.random() < 0.001: 
        huge_drop = random.choice(loc_data["huges"])
    
    zombie_team = [random.choice(loc_data["zombies"]) for _ in range(4)]
    
    p_team = []
    for p_name, p_rarity in deck:
        stats = get_pet_stats(p_name, p_rarity)
        p_team.append({"name": p_name, "rarity": p_rarity, "hp": stats["hp"], "atk": stats["atk"]})
        
    z_team = []
    for z_name, z_rarity in zombie_team:
        stats = get_pet_stats(z_name, z_rarity)
        stats["hp"] = int(stats["hp"] * diff_stats[diff_key])
        stats["atk"] = int(stats["atk"] * diff_stats[diff_key])
        z_team.append({"name": z_name, "rarity": z_rarity, "hp": stats["hp"], "atk": stats["atk"]})

    log = [f"⚔️ <b>Бой ({diff_key.upper()})</b>\n🛡 <b>Твои петы:</b>"]
    for p in p_team: log.append(f" • {p['name']} (HP: {p['hp']}, ATK: {p['atk']})")
    log.append("\n🧟 <b>Зомби:</b>")
    for z in z_team: log.append(f" • {z['name']} (HP: {z['hp']}, ATK: {z['atk']})")

    log.append("\n🔽 <b>Ход боя:</b>")
    round_num = 1
    while any(p["hp"] > 0 for p in p_team) and any(z["hp"] > 0 for z in z_team) and round_num <= 5:
        log.append(f"\n--- <b>Раунд {round_num}</b> ---")
        # Ход игрока
        for i in range(len(p_team)):
            if p_team[i]["hp"] <= 0: continue
            target_z = next((z for z in z_team if z["hp"] > 0), None)
            if not target_z: break
            dmg = p_team[i]["atk"]
            target_z["hp"] -= dmg
            log.append(f"⚔️ {p_team[i]['name']} бьет {target_z['name']} на {dmg} урона.")
            if target_z["hp"] <= 0: log.append(f"  💀 {target_z['name']} погибает!")
        # Ход зомби
        for j in range(len(z_team)):
            if z_team[j]["hp"] <= 0: continue
            target_p = next((p for p in p_team if p["hp"] > 0), None)
            if not target_p: break
            dmg = z_team[j]["atk"]
            target_p["hp"] -= dmg
            log.append(f"🧟 {z_team[j]['name']} бьет {target_p['name']} на {dmg} урона.")
            if target_p["hp"] <= 0: log.append(f"  💀 {target_p['name']} погибает!")
        round_num += 1

    p_alive = sum(1 for p in p_team if p["hp"] > 0)
    z_alive = sum(1 for z in z_team if z["hp"] > 0)
    log.append(f"\n🏁 <b>Итог:</b> Твои выжившие: {p_alive} | Зомби: {z_alive}")

    if p_alive > 0 and z_alive == 0:
        reward = reward_base[diff_key] + random.randint(0, 20)
        add_gems(uid, reward)
        log.append(f"\n🎉 <b>ПОБЕДА!</b> Ты получаешь {reward} 💎!")
        if huge_drop:
            add_pet(uid, huge_drop[0], huge_drop[1])
            log.append(f"\n💖 <b>НЕВЕРОЯТНАЯ УДАЧА!</b> Ты нашел {huge_drop[0]}!")
        elif random.random() < 0.5:
            dz_name, dz_rarity = random.choice(zombie_team)
            add_pet(uid, dz_name, dz_rarity)
            log.append(f"🎁 Трофей: <b>{dz_name}</b> добавлен в инвентарь!")
    else:
        log.append(f"\n💀 <b>ПОРАЖЕНИЕ!</b> Твой отряд разбит.")

    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать ещё", callback_data="hunt_zombie")
    kb.button(text="⬅️ В меню", callback_data="play_menu")
    kb.adjust(1)
    await call.message.edit_text("\n".join(log), reply_markup=kb.as_markup(), parse_mode="HTML")
    await call.answer()

@dp.message(F.text == "🛡 Колода")
async def text_deck(message: Message):
    top = auto_build_deck(message.from_user.id, slots=4)
    if not top:
        await message.answer("❌ У тебя нет петов! Открой яйца.", parse_mode="HTML")
        return
    lines = ["🃏 <b>Твоя колода (Топ-4):</b>\n"]
    total_hp, total_atk = 0, 0
    for i, (name, rarity, mut) in enumerate(top, 1):
        ball = RARITY_BALL.get(rarity, "❓")
        stats = get_pet_stats(name, rarity, mut)
        total_hp += stats["hp"]; total_atk += stats["atk"]
        lines.append(f"{i}. {ball} {name} — <i>{rarity}</i>\n   ❤️ {stats['hp']} | ⚔️ {stats['atk']}")
    lines.append(f"\n🛡 <b>Общая мощь:</b> {total_hp} HP | {total_atk} ATK")
    await message.answer("\n".join(lines), parse_mode="HTML")

@dp.message(F.text == "👤 Профиль")
async def text_profile(message: Message):
    gems, current_loc = get_user(message.from_user.id)
    pets = get_pets(message.from_user.id)
    loc_name = LOCATIONS.get(current_loc, {"name": "Неизвестно"})["name"]
    await message.answer(f"💰 <b>Твой профиль</b>\n\n💎 Гемы: <b>{gems}</b>\n🐾 Петов: <b>{len(pets)}</b>\n📍 Локация: <b>{loc_name}</b>", parse_mode="HTML")

@dp.message(F.text == "🎒 Инвентарь")
async def text_inventory(message: Message):
    pets = get_pets(message.from_user.id)
    if not pets:
        await message.answer("🎒 <b>Инвентарь пуст</b>", parse_mode="HTML")
        return
    grouped = {}
    for name, rarity, mut in pets: grouped.setdefault(rarity, []).append(name)
    lines = [f"🎒 <b>Инвентарь</b> (всего: {len(pets)})\n"]
    for rarity in RARITY_ORDER:
        if rarity in grouped:
            ball = RARITY_BALL.get(rarity, "❓")
            lines.append(f"\n{ball} <b>{rarity}</b> ({len(grouped[rarity])}):")
            for name in grouped[rarity][:10]: lines.append(f"  • {name}")
            if len(grouped[rarity]) > 10: lines.append(f"  <i>... и ещё {len(grouped[rarity]) - 10}</i>")
    await message.answer("\n".join(lines), parse_mode="HTML")

@dp.message(F.text == "📖 Индекс")
async def text_index(message: Message):
    user_pets = [p[0] for p in get_pets(message.from_user.id)]
    all_pets = {}
    for chest in CHESTS.values():
        for name, rarity, _ in chest["pets"]: all_pets[name] = rarity
    for loc in LOCATIONS.values():
        for name, rarity in loc["zombies"]: all_pets[name] = rarity
        for name, rarity in loc["huges"]: all_pets[name] = rarity
    grouped = {}
    for name, rarity in all_pets.items(): grouped.setdefault(rarity, []).append(name)
        
    text = "📖 <b>Индекс петов</b>\n\n"
    for rarity in RARITY_ORDER:
        if rarity in grouped:
            ball = RARITY_BALL.get(rarity, "❓")
            text += f"\n{ball} <b>{rarity}</b>:\n"
            for name in sorted(grouped[rarity]):
                text += f" {'✅' if name in user_pets else '❌'} {name}\n"
    await message.answer(text, parse_mode="HTML")

@dp.message(F.text.in_(["🌳 Дерево", "🏛 Плаза", "🧬 Трейты", "📜 Квесты", "🏆 Лидерборд", "🌐 Мультиплеер", "🐞 Ивент"]))
async def text_stub(message: Message):
    await message.answer(f"🚧 Раздел <b>{message.text}</b> скоро появится!", parse_mode="HTML")

@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    kb = InlineKeyboardBuilder()
    kb.button(text="💰 Выдать 10 000 💎", callback_data="admin_gems")
    kb.button(text="💖 Выдать Huge", callback_data="admin_huge")
    kb.adjust(1)
    await message.answer("👑 <b>Админ-панель</b> (доступно только тебе)", reply_markup=kb.as_markup(), parse_mode="HTML")

@dp.callback_query(F.data == "admin_gems")
async def cb_admin_gems(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    add_gems(ADMIN_ID, 10000)
    await call.answer("✅ Выдано 10 000 💎!", show_alert=True)

@dp.callback_query(F.data == "admin_huge")
async def cb_admin_huge(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    add_pet(ADMIN_ID, "💖 Admin Huge", "Huge")
    await call.answer("✅ Выдан Huge пет!", show_alert=True)

async def main():
    db_init()
    print("✅ База данных готова")
    print("🤖 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
