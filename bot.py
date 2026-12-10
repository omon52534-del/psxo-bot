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

def db_init():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, gems INTEGER DEFAULT 500, location TEXT DEFAULT 'loc_spawn')")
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

RARITY_ORDER = ["Secret", "Exclusive", "Mythical", "Legendary", "Epic", "Rare", "Basic"]

# ================= БАЗОВЫЕ СТАТЫ =================
STATS = {
    "Basic": {"hp": 100, "atk": 20},
    "Rare": {"hp": 200, "atk": 40},
    "Epic": {"hp": 350, "atk": 70},
    "Legendary": {"hp": 500, "atk": 100},
    "Mythical": {"hp": 700, "atk": 150},
    "Exclusive": {"hp": 1000, "atk": 200},
    "Secret": {"hp": 1500, "atk": 300}
}

# ================= ЭФФЕКТЫ АТАК =================
EFFECTS = {
    "Basic": "Без эффекта",
    "Rare": "Яд 🧪",               # Наносит урон каждый ход
    "Epic": "Сплэш 💦",            # Урон по всем (упрощено: просто x1.5 к урону)
    "Legendary": "Поджог 🔥",      # Поджигает, наносит сильный урон
    "Mythical": "Кровотечение 🩸", # Урон, который нельзя вылечить
    "Exclusive": "Оглушение ⚡",   # Пропуск хода врага
    "Secret": "Казнь 💀"           # Мгновенное убийство (шанс 5%)
}

def get_pet_stats(pet_name, rarity):
    base = STATS.get(rarity, {"hp": 100, "atk": 20}).copy()
    if "Zombie" in pet_name:
        base["hp"] = int(base["hp"] * 1.5)
        base["atk"] = int(base["atk"] * 1.2)
    return base

def get_pet_effect(rarity):
    return EFFECTS.get(rarity, "Без эффекта")

# ================= ЛОГИКА БОЯ =================
def auto_build_deck(user_id, slots=4):
    pets = get_pets(user_id)
    if not pets:
        return []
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

CHESTS = {
    "cracked": {"name": "🥚 Cracked Egg", "cost": 0, "pets": [("🐱 Cat", "Basic", 40.0), ("🐶 Dog", "Basic", 30.0), ("🐰 Bunny", "Basic", 20.0), ("🦊 Fox", "Rare", 8.0), ("🐉 Baby Dragon", "Epic", 1.8), ("👑 Golden Cat", "Legendary", 0.2)]},
    "geode": {"name": "💎 Geode Egg", "cost": 200, "pets": [("🦇 Basic Bat", "Basic", 50.0), ("🦎 Gecko", "Rare", 30.0), ("🐢 Turtle", "Epic", 15.0), ("🦅 Eagle", "Epic", 4.0), ("🌟 Immortuus", "Legendary", 0.9), ("🔥 Mythic Dragon", "Mythical", 0.1)]},
    "exclusive": {"name": "🎁 Exclusive Egg", "cost": 800, "pets": [("🐾 Exclusive Cat", "Exclusive", 60.0), ("🐕 Exclusive Dog", "Exclusive", 25.0), ("🦄 Huge Unicorn", "Exclusive", 10.0), ("🐲 Huge Dragon", "Exclusive", 4.0), ("👑 Titanic Pet", "Exclusive", 0.99), ("💀 Secret Reaper", "Secret", 0.01)]},
}

RARITY_EMOJI = {"Basic": "⚪", "Rare": "🔵", "Epic": "🟣", "Legendary": "🟡", "Mythical": "🔴", "Exclusive": "🟠", "Secret": "⚫"}

LOCATIONS = {
    "loc_spawn": {"name": "🏠 Spawn", "zombie_chance": 0.3},
    "loc_fantasy": {"name": "🧚 Fantasy World", "zombie_chance": 0.5},
    "loc_tech": {"name": "🤖 Tech World", "zombie_chance": 0.7},
    "loc_ocean": {"name": "🌊 Axolotl Ocean", "zombie_chance": 0.6},
    "loc_pixel": {"name": "👾 Pixel World", "zombie_chance": 0.8}
}

ZOMBIE_POOL = [
    ("🧟 Zombie Cat", "Basic"),
    ("🧟 Zombie Dog", "Basic"),
    ("🧟 Zombie Fox", "Rare"),
    ("🧟 Zombie Turtle", "Rare"),
    ("🧟 Zombie Dragon", "Epic"),
    ("🧟 Zombie Knight", "Legendary"),
    ("🧟 Zombie Titan", "Mythical")
]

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
    kb.button(text="🃏 Авто-колода (4)", callback_data="auto_deck")
    kb.button(text="🎒 Инвентарь", callback_data="inventory")
    kb.button(text="💰 Баланс", callback_data="balance")
    kb.button(text="ℹ️ О боте", callback_data="about")
    kb.adjust(2, 2, 2)
    return kb.as_markup()

def locations_menu(current_loc):
    kb = InlineKeyboardBuilder()
    for key, data in LOCATIONS.items():
        prefix = "✅ " if key == current_loc else ""
        kb.button(text=f"{prefix}{data['name']}", callback_data=key)
    kb.button(text="⬅️ Назад", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def game_menu(current_loc):
    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать зомби-пета", callback_data="hunt_zombie")
    kb.button(text="🗺 Сменить локацию", callback_data="change_loc")
    kb.button(text="⬅️ В меню", callback_data="back_main")
    kb.adjust(1)
    return kb.as_markup()

def after_game_menu():
    kb = InlineKeyboardBuilder()
    kb.button(text="⚔️ Искать ещё", callback_data="hunt_zombie")
    kb.button(text="⬅️ Назад", callback_data="play")
    kb.adjust(1)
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
        "Теперь у петов есть <b>эффекты атак</b> (Яд, Сплэш, Поджог и т.д.)!",
        reply_markup=main_menu(),
        parse_mode="HTML"
    )

@dp.callback_query(F.data == "back_main")
async def cb_back_main(call: CallbackQuery):
    await call.message.edit_text("🏠 Главное меню:", reply_markup=main_menu())
    await call.answer()

@dp.callback_query(F.data == "play")
async def cb_play(call: CallbackQuery):
    gems, current_loc = get_user(call.from_user.id)
    loc_name = LOCATIONS.get(current_loc, {"name": "Неизвестно"})["name"]
    await call.message.edit_text(
        f"📍 Текущая локация: <b>{loc_name}</b>\n\nЧто делаем?",
        reply_markup=game_menu(current_loc), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "change_loc")
async def cb_change_loc(call: CallbackQuery):
    gems, current_loc = get_user(call.from_user.id)
    await call.message.edit_text("🗺 <b>Выбери локацию:</b>", reply_markup=locations_menu(current_loc), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data.in_(LOCATIONS.keys()))
async def cb_choose_location(call: CallbackQuery):
    set_location(call.from_user.id, call.data)
    await call.answer(f"Ты переместился в {LOCATIONS[call.data]['name']}!")
    await cb_play(call)

@dp.callback_query(F.data == "hunt_zombie")
async def cb_hunt_zombie(call: CallbackQuery):
    uid = call.from_user.id
    deck = get_deck(uid)
    
    if not deck:
        await call.answer("❌ Сначала собери колоду (нужен хотя бы 1 пет)!", show_alert=True)
        return
        
    _, current_loc = get_user(uid)
    zombie_chance = LOCATIONS[current_loc]["zombie_chance"]
    
    if random.random() > zombie_chance:
        await call.message.edit_text(
            "🌲 Ты бродил по локации, но <b>зомби не встретились</b>.\nПопробуй еще раз!",
            reply_markup=after_game_menu(), parse_mode="HTML"
        )
        await call.answer()
        return

    # Выбираем зомби
    z_name, z_rarity = random.choice(ZOMBIE_POOL)
    z_stats = get_pet_stats(z_name, z_rarity)
    z_effect = get_pet_effect(z_rarity) # У зомби тоже есть эффект
    
    log = [f"⚔️ <b>Бой начался!</b>\n"]
    log.append(f"🧟 Противник: {z_name} ({z_rarity})\nЭффект: {z_effect}\n❤️ HP: {z_stats['hp']} | ⚔️ ATK: {z_stats['atk']}\n")
    
    # Твоя колода
    p_hp = 0
    p_atk_total = 0
    deck_info = []
    
    for p_name, p_rarity in deck:
        stats = get_pet_stats(p_name, p_rarity)
        p_hp += stats["hp"]
        p_atk_total += stats["atk"]
        effect = get_pet_effect(p_rarity)
        deck_info.append(f"• {p_name} (Эффект: {effect})")
    
    log.append("🛡 <b>Твой отряд:</b>")
    log.extend(deck_info)
    log.append(f"\n<b>Общая атака:</b> {p_atk_total} урона/ход.\n")

    # Симуляция
    z_hp = z_stats["hp"]
    z_atk = z_stats["atk"]
    stun_turns = 0
    burn_turns = 0
    
    round_num = 1
    while p_hp > 0 and z_hp > 0 and round_num <= 5: # Ограничим 5 раундами для читаемости
        log.append(f"--- <b>Раунд {round_num}</b> ---")
        
        # Игрок бьет
        z_hp -= p_atk_total
        log.append(f"💥 Твой отряд наносит {p_atk_total} урона.")
        
        # Эффекты игрока
        for p_name, p_rarity in deck:
            effect = get_pet_effect(p_rarity)
            if "Яд" in effect and z_hp > 0:
                poison_dmg = int(get_pet_stats(p_name, p_rarity)["atk"] * 0.5)
                z_hp -= poison_dmg
                log.append(f"🧪 {p_name} отравляет врага на {poison_dmg} урона.")
            elif "Поджог" in effect and z_hp > 0:
                burn_dmg = int(get_pet_stats(p_name, p_rarity)["atk"] * 0.8)
                z_hp -= burn_dmg
                log.append(f"🔥 {p_name} поджигает врага на {burn_dmg} урона.")
            elif "Оглушение" in effect and z_hp > 0:
                if random.random() < 0.3: # 30% шанс
                    stun_turns = 1
                    log.append(f"⚡ {p_name} оглушает врага! (Пропуск хода)")
            elif "Казнь" in effect and z_hp > 0:
                if random.random() < 0.05: # 5% шанс
                    z_hp = 0
                    log.append(f"💀 {p_name} применяет КАЗНЬ! Мгновенная смерть.")

        if z_hp <= 0: break
        
        # Зомби бьет
        if stun_turns > 0:
            log.append("😵 Зомби оглушен и пропускает ход!")
            stun_turns -= 1
        else:
            # Эффекты зомби (например, если зомби Легендарный - Поджог)
            p_hp -= z_atk
            log.append(f"🧟 Зомби наносит {z_atk} урона. (У тебя {max(0, p_hp)} HP)")
            
            if "Яд" in z_effect:
                poison = int(z_atk * 0.3)
                p_hp -= poison
                log.append(f"🧪 Зомби отравляет тебя на {poison} урона.")
            elif "Поджог" in z_effect:
                burn = int(z_atk * 0.5)
                p_hp -= burn
                log.append(f"🔥 Зомби поджигает тебя на {burn} урона.")

        round_num += 1

    if p_hp > 0 and z_hp <= 0:
        add_pet(uid, z_name, z_rarity)
        reward_gems = z_stats["hp"] // 2
        add_gems(uid, reward_gems)
        log.append(f"\n🎉 <b>Победа!</b> Ты поймал {z_name} и получил {reward_gems} 💎!")
        log.append("<i>(Пет добавлен в инвентарь. Не забудь обновить колоду!)</i>")
    else:
        log.append(f"\n💀 <b>Поражение!</b> Твоя колода не справилась. Попробуй прокачать петов из более дорогих сундуков.")

    await call.message.edit_text("\n".join(log), reply_markup=after_game_menu(), parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "chests")
async def cb_chests(call: CallbackQuery):
    gems, _ = get_user(call.from_user.id)
    await call.message.edit_text(
        f"🎁 <b>Сундуки</b>\n\n💰 У тебя: <b>{gems}</b> гемов\n\nВыбери сундук:",
        reply_markup=chests_menu(), parse_mode="HTML"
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
    
    p_stats = get_pet_stats(pet_name, rarity)
    effect = get_pet_effect(rarity)
    
    gems, _ = get_user(uid)
    kb = InlineKeyboardBuilder()
    kb.button(text="🎁 Ещё", callback_data=f"open_{chest_key}")
    kb.button(text="⬅️ К сундукам", callback_data="chests")
    kb.adjust(2)
    await call.message.edit_text(
        f"{chest['name']}\n\n🎉 Ты выбил:\n{emoji} <b>{pet_name}</b>\nРедкость: <b>{rarity}</b>\nЭффект: <b>{effect}</b>\n"
        f"❤️ HP: {p_stats['hp']} | ⚔️ ATK: {p_stats['atk']}\n\n"
        f"💰 Осталось гемов: <b>{gems}</b>",
        reply_markup=kb.as_markup(), parse_mode="HTML"
    )
    await call.answer()

@dp.callback_query(F.data == "auto_deck")
async def cb_auto_deck(call: CallbackQuery):
    top = auto_build_deck(call.from_user.id, slots=4)
    if not top:
        await call.answer("❌ У тебя нет петов! Открой сундук.", show_alert=True)
        return
    lines = ["🃏 <b>Авто-колода собрана!</b> (Топ-4)\n"]
    total_hp, total_atk = 0, 0
    for i, (name, rarity) in enumerate(top, 1):
        emoji = RARITY_EMOJI.get(rarity, "❓")
        stats = get_pet_stats(name, rarity)
        effect = get_pet_effect(rarity)
        total_hp += stats["hp"]
        total_atk += stats["atk"]
        lines.append(f"{i}. {emoji} {name} — <i>{rarity}</i>\n   ({effect}) | ❤️ {stats['hp']} | ⚔️ {stats['atk']}")
    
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
                effect = get_pet_effect(rarity)
                lines.append(f"  • {name} [{effect}]")
            if len(grouped[rarity]) > 10:
                lines.append(f"  <i>... и ещё {len(grouped[rarity]) - 10}</i>")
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

@dp.callback_query(F.data == "about")
async def cb_about(call: CallbackQuery):
    await call.message.edit_text(
        "ℹ️ Бот в стиле <b>Pet Simulator X</b>.\nПобеждай зомби, используя мощные эффекты атак!",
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
