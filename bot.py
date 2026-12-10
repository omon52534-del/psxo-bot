import asyncio
import logging
import random
import sqlite3
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery
from aiogram.utils.keyboard import InlineKeyboardBuilder

BOT_TOKEN = "9200160630:AAGUT1v9TTKM5d9naIC861MdZ8WInB2ecy0"
ADMIN_ID = "8683982026"


logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

DB_PATH = "pets.db"

def db_init():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, gems INTEGER DEFAULT 100, location TEXT DEFAULT 'loc_spawn')")
    cur.execute("CREATE TABLE IF NOT EXISTS pets (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, pet_name TEXT, rarity TEXT, UNIQUE(user_id, pet_name))")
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
        gems, loc = 100, "loc_spawn"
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

def add_pet(user_id, pet_name, rarity):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO pets (user_id, pet_name, rarity) VALUES (?, ?, ?)", (user_id, pet_name, rarity))
    conn.commit()
    conn.close()

def get_pets(user_id):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT pet_name, rarity FROM pets WHERE user_id = ?", (user_id,))
    rows = cur.fetchall()
    conn.close()
    return rows

# ================= РЕДКОСТИ, ЦВЕТА И СТАТЫ =================
RARITY_ORDER = ["Secret", "Huge", "Mythical", "Legendary", "Epic", "Rare", "Common"]

RARITY_BALL = {
    "Common": "🟢", "Rare": "🔵", "Epic": "🟣", "Legendary": "🟡", 
    "Mythical": "🔴", "Huge": "💖", "Secret": "⚫"
}

STATS = {
    "Common": {"hp": 100, "atk": 15}, "Rare": {"hp": 300, "atk": 35},
    "Epic": {"hp": 800, "atk": 80}, "Legendary": {"hp": 2000, "atk": 200},
    "Mythical": {"hp": 5000, "atk": 500}, "Huge": {"hp": 15000, "atk": 1500},
    "Secret": {"hp": 50000, "atk": 5000}
}

EFFECTS = {
    "Common": "Без эффекта", "Rare": "Яд 🧪", "Epic": "Сплэш 💦",
    "Legendary": "Поджог 🔥", "Mythical": "Кровотечение 🩸",
    "Huge": "Оглушение ⚡", "Secret": "Казнь 💀"
}

def get_pet_stats(pet_name, rarity):
    base = STATS.get(rarity, STATS["Common"]).copy()
    if "Zombie" in pet_name or "Cyborg" in pet_name:
        base["hp"] = int(base["hp"] * 1.2)
        base["atk"] = int(base["atk"] * 1.2)
    return base

def get_pet_effect(rarity):
    return EFFECTS.get(rarity, "Без эффекта")

DIFFICULTIES = {
    "easy": {"name": "🟢 Easy", "stat_mult": 0.5, "reward": 20},
    "medium": {"name": "🟡 Medium", "stat_mult": 1.0, "reward": 60},
    "hard": {"name": "🟠 Hard", "stat_mult": 1.8, "reward": 150},
    "insane": {"name": "🔴 Insane", "stat_mult": 3.0, "reward": 350},
    "crazy": {"name": "💀 Crazy", "stat_mult": 5.0, "reward": 800}
}

LOCATIONS = {
    "loc_spawn": {"name": "🏠 Spawn", "zombies": [("🧟 Zombie Cat", "Common"), ("🧟 Zombie Dog", "Common"), ("🧟 Zombie Bunny", "Rare")], "huges": [("💖 Huge Spawn Cat", "Huge")]},
    "loc_fantasy": {"name": "🧚 Fantasy World", "zombies": [("🧟 Zombie Wizard", "Rare"), ("🧟 Zombie Unicorn", "Epic"), ("🧟 Zombie Dragon", "Epic")], "huges": [("💖 Huge Dragon", "Huge"), ("💖 Huge Unicorn", "Huge")]},
    "loc_tech": {"name": "🤖 Tech World", "zombies": [("🤖 Cyborg Dog", "Rare"), ("🤖 Mecha Bat", "Epic"), ("🤖 Cyber Turtle", "Epic"), ("🧟 Zombie Cyborg", "Legendary")], "huges": [("💖 Huge Computer Cat", "Huge"), ("💖 Huge Mecha Dog", "Huge")]},
    "loc_ocean": {"name": "🌊 Axolotl Ocean", "zombies": [("🧟 Zombie Axolotl", "Rare"), ("🧟 Zombie Turtle", "Epic"), ("🧟 Zombie Shark", "Legendary")], "huges": [("💖 Huge Axolotl", "Huge"), ("💖 Huge Shark", "Huge")]},
    "loc_pixel": {"name": "👾 Pixel World", "zombies": [("👾 Zombie Slime", "Epic"), ("👾 Zombie Glitch", "Legendary"), ("👾 Zombie Error", "Mythical")], "huges": [("💖 Huge Pixel Cat", "Huge"), ("💖 Huge Glitch", "Huge")]}
}

CHESTS = {
    "cracked": {"name": "🥚 Cracked Egg", "cost": 50, "pets": [("🐱 Cat", "Common", 1.2), ("🐶 Dog", "Common", 2.5), ("🐰 Bunny", "Common", 5.0), ("🦊 Fox", "Rare", 20.0), ("🐉 Baby Dragon", "Epic", 150.0), ("👑 Golden Cat", "Legendary", 10000.0)]},
    "geode": {"name": "💎 Geode Egg", "cost": 500, "pets": [("🦇 Basic Bat", "Common", 1.5), ("🦎 Gecko", "Rare", 5.0), ("🐢 Turtle", "Rare", 15.0), ("🦅 Eagle", "Epic", 80.0), ("🌟 Immortuus", "Legendary", 5000.0), ("🔥 Mythic Dragon", "Mythical", 100000.0)]},
    "exclusive": {"name": "🎁 Exclusive Egg", "cost": 5000, "pets": [("🐾 Exclusive Cat", "Rare", 2.0), ("🐕 Exclusive Dog", "Epic", 15.0), ("🦄 Huge Unicorn", "Legendary", 200.0), ("🐲 Mythical Dragon", "Mythical", 2500.0), ("👑 Titanic Pet", "Huge", 50000.0), ("💀 Secret Reaper", "Secret", 1000000.0)]}
}

def roll_pet(chest_key):
    pets = CHESTS[chest_key]["pets"]
    weights = [1.0 / p[2] for p in pets]
    total_weight = sum(weights)
    r = random.uniform(0, total_weight)
    cumulative = 0
    for i, (name, rarity, chance) in enumerate(pets):
        cumulative += weights[i]
        if r <= cumulative:
            return name, rarity
    return pets[-1][0], pets[-1][1]

def auto_build_deck(user_id, slots=4):
    pets = get_pets(user_id)
    if not pets: return []
    pets.sort(key=lambda p: RARITY_ORDER.index(p[1]) if p[1] in RARITY_ORDER else 99)
    top = pets[:slots]
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("DELETE FROM deck WHERE user_id = ?", (user_id,))
    for i, (name, rarity) in enumerate(top):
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
def main_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="▶️ Играть", callback_data="play")
    kb.button(text="🥚 Яйца", callback_data="chests")
    kb.button(text="🃏 Авто-колода", callback_data="auto_deck")
    kb.button(text="📖 Индекс", callback_data="index")
    kb.button(text="🎒 Инвентарь", callback_data="inventory")
    kb.button(text="💰 Баланс", callback_data="balance")
    kb.adjust(2, 2, 2)
    return kb.as_markup()

def admin_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="💰 Выдать 10 000 💎", callback_data="admin_gems")
    kb.button(text="💖 Выдать Huge", callback_data="admin_huge")
    kb.button(text="⬅️ В меню", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def chests_menu():
    kb = InlineKeyboardBuilder()
    for key, chest in CHESTS.items():
        kb.button(text=f"{chest['name']} — {chest['cost']} 💎", callback_data=f"view_{key}")
    kb.button(text="⬅️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def chest_options_menu(chest_key):
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Открыть x1", callback_data=f"open_{chest_key}_1")
    kb.button(text="🎁 Открыть x10", callback_data=f"open_{chest_key}_10")
    kb.button(text="🎁 Открыть x20", callback_data=f"open_{chest_key}_20")
    kb.button(text="⬅️ К яйцам", callback_data="chests")
    kb.adjust(1)
    return kb.as_markup()

def locations_menu(current_loc):
    kb = InlineKeyboardBuilder()
    for key, data in LOCATIONS.items():
        prefix = "✅ " if key == current_loc else ""
        kb.button(text=f"{prefix}{data['name']}", callback_data=key)
    kb.button(text="⬅️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def difficulty_menu():
    kb = InlineKeyboardBuilder()
    for key, data in DIFFICULTIES.items():
        kb.button(text=f"{data['name']} (Награда ~{data['reward']}💎)", callback_data=f"diff_{key}")
    kb.button(text="⬅️ Назад", callback_data="play")
    kb.adjust(1)
    return kb.as_markup()

def after_battle_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать ещё", callback_data="hunt_zombie")
    kb.button(text="🏠 В меню", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

# ================= ХЭНДЛЕРЫ =================
@dp.message(Command("start"))
async def cmd_start(message: Message):
    get_user(message.from_user.id)
    await message.answer(
        "👋 Привет! Это RPG-бот в стиле <b>Pet Simulator X</b>.\n\n"
        "Собирай петов, изучай Индекс и ищи Хугов в локациях!",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )

# --- АДМИН ПАНЕЛЬ ---
@dp.message(Command("admin"))
async def cmd_admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        await message.answer("❌ У тебя нет доступа к этой команде.")
        return
    
    await message.answer(
        "👑 <b>Админ-панель</b>\n\nТолько ты видишь это меню.",
        reply_markup=admin_menu(), parse_mode="HTML"
    )

@dp.callback_query(F.data == "admin_gems")
async def cb_admin_gems(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    add_gems(ADMIN_ID, 10000)
    await call.answer("✅ Тебе выдано 10 000 💎!", show_alert=True)

@dp.callback_query(F.data == "admin_huge")
async def cb_admin_huge(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID: return
    add_pet(ADMIN_ID, "💖 Admin Huge", "Huge")
    await call.answer("✅ Тебе выдан Huge пет!", show_alert=True)

# --- ИНДЕКС ---
@dp.callback_query(F.data == "index")
async def cb_index(call: CallbackQuery):
    user_pets = [p[0] for p in get_pets(call.from_user.id)]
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
                    
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ В меню", callback_data="back_main")
    await call.message.edit_text(text, reply_markup=kb.as_markup(), parse_mode="HTML")
    await call.answer()

# --- ЯЙЦА ---
@dp.callback_query(F.data == "chests")
async def cb_chests(call: CallbackQuery):
    gems, _ = get_user(call.from_user.id)
    await call.message.edit_text(
        f"🥚 <b>Яйца</b>\n\n💰 У тебя: <b>{gems}</b> 💎\n\nВыбери яйцо:",
        reply_markup=chests_menu(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data.startswith("view_"))
async def cb_view_chest(call: CallbackQuery):
    chest_key = call.data.replace("view_", "")
    chest = CHESTS[chest_key]
    
    text = f"<b>{chest['name']}</b> (Стоимость: {chest['cost']} 💎)\n\n"
    sorted_pets = sorted(chest["pets"], key=lambda p: RARITY_ORDER.index(p[1]) if p[1] in RARITY_ORDER else 99)
    
    text += "<b>Возможный дроп (по редкости):</b>\n"
    for name, rarity, chance in sorted_pets:
        ball = RARITY_BALL.get(rarity, "❓")
        if chance == 1.0: chance_str = "100%"
        elif chance >= 1000: chance_str = f"1 к {int(chance):,}".replace(",", " ")
        else: chance_str = f"1 к {chance}"
        text += f"{ball} {name} — <i>{rarity}</i> (Шанс: {chance_str})\n"
        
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
        p_name, p_rarity = roll_pet(chest_key)
        add_pet(uid, p_name, p_rarity)
        dropped.append((p_name, p_rarity))
        
    gems, _ = get_user(uid)
    
    # Группируем дроп, чтобы не спамить одинаковыми строками
    res_text = ""
    dropped.sort(key=lambda x: RARITY_ORDER.index(x[1]) if x[1] in RARITY_ORDER else 99)
    for name, rarity in dropped:
        ball = RARITY_BALL.get(rarity, "❓")
        res_text += f"{ball} {name} ({rarity})\n"
        
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Ещё", callback_data=f"view_{chest_key}")
    kb.button(text="⬅️ К яйцам", callback_data="chests")
    kb.adjust(2)
    
    await call.message.edit_text(
        f"Открываем {chest['name']} x{amount}...\n\n"
        f"🎉 <b>Твой дроп:</b>\n{res_text}\n"
        f"💰 Осталось гемов: <b>{gems}</b>",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await call.answer()

# --- ИГРА И БОЙ ---
@dp.callback_query(F.data == "play")
async def cb_play(call: CallbackQuery):
    gems, current_loc = get_user(call.from_user.id)
    loc_name = LOCATIONS[current_loc]["name"]
    
    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать зомби", callback_data="hunt_zombie")
    kb.button(text="🗺 Сменить локацию", callback_data="change_loc")
    kb.button(text="⬅️ В меню", callback_data="back_main")
    kb.adjust(1)
    
    await call.message.edit_text(
        f"📍 Текущая локация: <b>{loc_name}</b>\n\nГотов к бою?",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "change_loc")
async def cb_change_loc(call: CallbackQuery):
    _, current_loc = get_user(call.from_user.id)
    await call.message.edit_text("🗺 <b>Выбери локацию:</b>", reply_markup=locations_menu(current_loc), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data.in_(LOCATIONS.keys()))
async def cb_choose_location(call: CallbackQuery):
    set_location(call.from_user.id, call.data)
    await call.answer(f"Ты переместился в {LOCATIONS[call.data]['name']}!")
    await cb_play(call)

@dp.callback_query(F.data == "hunt_zombie")
async def cb_choose_diff(call: CallbackQuery):
    await call.message.edit_text(
        "⚔️ <b>Выбери сложность боя:</b>\n\nЧем выше сложность, тем сильнее зомби, но и награда больше!",
        reply_markup=difficulty_menu(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data.startswith("diff_"))
async def cb_hunt_zombie(call: CallbackQuery):
    uid = call.from_user.id
    diff_key = call.data.replace("diff_", "")
    diff = DIFFICULTIES[diff_key]
    
    deck = get_deck(uid)
    if not deck:
        await call.answer("❌ Сначала собери колоду!", show_alert=True)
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
        p_team.append({"name": p_name, "rarity": p_rarity, "hp": stats["hp"], "max_hp": stats["hp"], "atk": stats["atk"], "effect": get_pet_effect(p_rarity)})
        
    z_team = []
    for z_name, z_rarity in zombie_team:
        stats = get_pet_stats(z_name, z_rarity)
        stats["hp"] = int(stats["hp"] * diff["stat_mult"])
        stats["atk"] = int(stats["atk"] * diff["stat_mult"])
        z_team.append({"name": z_name, "rarity": z_rarity, "hp": stats["hp"], "max_hp": stats["hp"], "atk": stats["atk"], "effect": get_pet_effect(z_rarity)})

    log = [f"⚔️ <b>Бой ({diff['name']})</b>\n"]
    log.append("🛡 <b>Твой отряд:</b>")
    for i, p in enumerate(p_team, 1):
        log.append(f" {i}. {p['name']} ({p['rarity']}) | ❤️{p['hp']} | ⚔️{p['atk']}")
    
    log.append("\n🧟 <b>Отряд зомби:</b>")
    for i, z in enumerate(z_team, 1):
        log.append(f" {i}. {z['name']} ({z['rarity']}) | ❤️{z['hp']} | ⚔️{z['atk']}")

    log.append("\n🔽 <b>Ход боя:</b>")
    
    round_num = 1
    while any(p["hp"] > 0 for p in p_team) and any(z["hp"] > 0 for z in z_team) and round_num <= 5:
        log.append(f"\n--- <b>Раунд {round_num}</b> ---")
        
        for i in range(4):
            if p_team[i]["hp"] <= 0: continue
            if not any(z["hp"] > 0 for z in z_team): break
            target_z = next((z for z in z_team if z["hp"] > 0), None)
            if not target_z: break
            dmg = p_team[i]["atk"]
            target_z["hp"] -= dmg
            log.append(f"⚔️ {p_team[i]['name']} бьет {target_z['name']} на {dmg} урона.")
            
            if "Яд" in p_team[i]["effect"]:
                poison = int(dmg * 0.3)
                target_z["hp"] -= poison
                log.append(f"  🧪 Яд: -{poison} HP")
            if "Поджог" in p_team[i]["effect"]:
                burn = int(dmg * 0.5)
                target_z["hp"] -= burn
                log.append(f"  🔥 Поджог: -{burn} HP")
            if "Сплэш" in p_team[i]["effect"]:
                splash_dmg = int(dmg * 0.3)
                for z in z_team:
                    if z["hp"] > 0: z["hp"] -= splash_dmg
                log.append(f"  💦 Сплэш: -{splash_dmg} HP всем")

            if target_z["hp"] <= 0: log.append(f"  💀 {target_z['name']} погибает!")

        for j in range(4):
            if z_team[j]["hp"] <= 0: continue
            if not any(p["hp"] > 0 for p in p_team): break
            target_p = next((p for p in p_team if p["hp"] > 0), None)
            if not target_p: break
            dmg = z_team[j]["atk"]
            target_p["hp"] -= dmg
            log.append(f"🧟 {z_team[j]['name']} бьет {target_p['name']} на {dmg} урона.")
            
            if "Яд" in z_team[j]["effect"]:
                poison = int(dmg * 0.3)
                target_p["hp"] -= poison
                log.append(f"  🧪 Яд: -{poison} HP")

            if target_p["hp"] <= 0: log.append(f"  💀 {target_p['name']} погибает!")

        round_num += 1

    p_alive = sum(1 for p in p_team if p["hp"] > 0)
    z_alive = sum(1 for z in z_team if z["hp"] > 0)
    
    log.append(f"\n🏁 <b>Итог:</b> Твои выжившие: {p_alive}/{len(p_team)} | Зомби: {z_alive}/{len(z_team)}")

    if p_alive > 0 and z_alive == 0:
        reward_gems = diff["reward"] + random.randint(0, 20)
        add_gems(uid, reward_gems)
        log.append(f"\n🎉 <b>ПОБЕДА!</b> Ты получаешь {reward_gems} 💎!")
        
        if huge_drop:
            add_pet(uid, huge_drop[0], huge_drop[1])
            log.append(f"\n💖 <b>НЕВЕРОЯТНАЯ УДАЧА!</b> Ты нашел {huge_drop[0]}! Добавлен в инвентарь.")
        else:
            if random.random() < 0.5:
                dropped_z_name, dropped_z_rarity = random.choice(zombie_team)
                add_pet(uid, dropped_z_name, dropped_z_rarity)
                log.append(f"🎁 Трофей: <b>{dropped_z_name}</b> добавлен в инвентарь!")
    else:
        log.append(f"\n💀 <b>ПОРАЖЕНИЕ!</b> Твой отряд разбит.")

    await call.message.edit_text("\n".join(log), reply_markup=after_battle_menu(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "auto_deck")
async def cb_auto_deck(call: CallbackQuery):
    top = auto_build_deck(call.from_user.id, slots=4)
    if not top:
        await call.answer("❌ У тебя нет петов!", show_alert=True)
        return
    lines = ["🃏 <b>Авто-колода (Топ-4):</b>\n"]
    total_hp, total_atk = 0, 0
    for i, (name, rarity) in enumerate(top, 1):
        ball = RARITY_BALL.get(rarity, "❓")
        stats = get_pet_stats(name, rarity)
        effect = get_pet_effect(rarity)
        total_hp += stats["hp"]
        total_atk += stats["atk"]
        lines.append(f"{i}. {ball} {name} — <i>{rarity}</i>\n   ({effect}) | ❤️ {stats['hp']} | ⚔️ {stats['atk']}")
    
    lines.append(f"\n🛡 <b>Общая мощь:</b> {total_hp} HP | {total_atk} ATK")
    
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
        await call.message.edit_text("🎒 <b>Инвентарь пуст</b>", reply_markup=main_menu(), parse_mode="HTML")
        await call.answer()
        return
    grouped = {}
    for name, rarity in pets: grouped.setdefault(rarity, []).append(name)
    lines = [f"🎒 <b>Инвентарь</b> (всего: {len(pets)})\n"]
    for rarity in RARITY_ORDER:
        if rarity in grouped:
            ball = RARITY_BALL.get(rarity, "❓")
            lines.append(f"\n{ball} <b>{rarity}</b> ({len(grouped[rarity])}):")
            for name in grouped[rarity][:10]:
                effect = get_pet_effect(rarity)
                lines.append(f"  • {name} [{effect}]")
            if len(grouped[rarity]) > 10: lines.append(f"  <i>... и ещё {len(grouped[rarity]) - 10}</i>")
    await call.message.edit_text("\n".join(lines), reply_markup=main_menu(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "balance")
async def cb_balance(call: CallbackQuery):
    gems, current_loc = get_user(call.from_user.id)
    pets = get_pets(call.from_user.id)
    loc_name = LOCATIONS.get(current_loc, {"name": "Неизвестно"})["name"]
    await call.message.edit_text(
        f"💰 <b>Твой профиль</b>\n\n💎 Гемы: <b>{gems}</b>\n🐾 Петов: <b>{len(pets)}</b>\n📍 Локация: <b>{loc_name}</b>",
        reply_markup=main_menu(), parse_mode="HTML"
    )
    await call.answer()

async def main():
    db_init()
    print("✅ База данных готова")
    print("🤖 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
