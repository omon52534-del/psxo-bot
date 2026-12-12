import random
import telebot
from telebot import types

BOT_TOKEN = "9200160630:AAGUT1v9TTKM5d9naIC861MdZ8WInB2ecy0"

# ==========================================
# ВСЕ ЮНИТЫ ИЗ СТАНДАРТНОГО САММОНА NTD 2
# ==========================================
STANDARD_UNITS = {
    # Common (51.49%)
    "Slingshotter": ["Common", 10],
    "Recon": ["Common", 12],
    "Knight": ["Common", 15],
    # Rare (30.89%)
    "Soldier": ["Rare", 28],
    "Paintballer": ["Rare", 32],
    "Market": ["Rare", 35],
    # Epic (15.45%)
    "Shotgunner": ["Epic", 65],
    "Marksman": ["Epic", 75],
    "Demoman": ["Epic", 80],
    # Legendary (2.06%)
    "Pyromancer": ["Legendary", 160],
    "Officer": ["Legendary", 175],
    "Musician": ["Legendary", 185],
    # Mythic (0.103%)
    "Railgunner": ["Mythical", 420],
    "Minigunner": ["Mythical", 450],
    "Catalyst": ["Mythical", 480],
    # Ultra (0.0103%)
    "Vortex": ["Ultra", 1300],
    "Deathspeaker": ["Ultra", 1500],
    "Armageddon": ["Ultra", 1800]
}

# Ивентовые юниты (Christmas Event)
EVENT_UNITS = {
    "Gingerbread": ["Rare", 40],
    "Santa Claus": ["Epic", 95],
    "ExoSanta": ["Legendary", 220],
    "Elf": ["Mythical", 520],
    "Frosty": ["Ultra", 2000]
}

ALL_UNITS = {**STANDARD_UNITS, **EVENT_UNITS}

RARITY_WEIGHTS = {
    "Common": 51.49,
    "Rare": 30.89,
    "Epic": 15.45,
    "Legendary": 2.06,
    "Mythical": 0.103,
    "Ultra": 0.0103
}

# Зачарования за 25 Gems
ENCHANTS_POOL = [
    ("Sharp I (+10%)", 7.2, 1.10),
    ("Sharp II (+20%)", 3.6, 1.20),
    ("Sharp III (+35%)", 1.2, 1.35),
    ("Swift I (+10%)", 7.2, 1.10),
    ("Swift II (+20%)", 3.6, 1.20),
    ("Swift III (+35%)", 1.2, 1.35),
    ("Deadly I (+15%)", 7.2, 1.15),
    ("Deadly II (+25%)", 3.6, 1.25),
    ("Deadly III (+40%)", 1.2, 1.40),
    ("Sniper I (+20%)", 5.0, 1.20),
    ("Sniper II (+35%)", 2.5, 1.35),
    ("Sniper III (+50%)", 0.84, 1.50),
    ("Fury I (+20%)", 5.0, 1.20),
    ("Fury II (+35%)", 2.5, 1.35),
    ("Fury III (+50%)", 0.84, 1.50),
    ("Seer (+65%)", 2.4, 1.65),
    ("Titan (+85%)", 1.8, 1.85),
    ("Overdrive (+100%)", 1.8, 2.00),
    ("Godly (+150%)", 0.60, 2.50)
]

# Враги и боссы из NTD 2
ENEMIES_LIST = [
    ("Noob", 15),
    ("Fast Noob", 22),
    ("Cone Noob [Shield]", 30),
    ("BC Noob [Shield]", 45),
    ("Noob Boss [Boss]", 70),
    ("Skater Noob", 95),
    ("Heavy Noob", 125),
    ("Regen Noob", 160),
    ("Ninja Noob [Stealth]", 200),
    ("Giant Noob", 260),
    ("Lightning Noob", 330),
    ("Turbo BC Noob [Shield]", 420),
    ("Noob Overlord [Final Boss]", 550),
    ("Retro Heavy Noob", 700),
    ("Jacked Noob Boss [Boss]", 900),
    ("Noob Necromancer [Summoner]", 1150),
    ("Samurai Noob [Stealth]", 1450),
    ("Invisible Noob", 1800),
    ("Gravity Noob Boss [Boss]", 2300),
    ("Outrageous BC Noob [Shield]", 2900),
    ("Divine Noob [Summoner]", 3600),
    ("God Noob [Boss]", 4500),
    ("Buff Noob [Final Boss]", 5600),
    ("Heavy Mutant Noob", 7000),
    ("Speedy Noob Boss [Boss]", 8800),
    ("Fusion Noob Boss [Boss]", 11000),
    ("Metal Noob Boss [Boss]", 14000),
    ("Noob Sorcerer [Summoner]", 18000),
    ("Duke of Noobs [Boss]", 23000),
    ("Noob King [Final Boss]", 30000)
]

# Снаряжение (Gear)
GEARS_SHOP = {
    "Medkit": {"price": 0, "bonus": 1.10, "desc": "Стартовый предмет (+10% мощи)"},
    "Time Bomb": {"price": 2500, "bonus": 1.35, "desc": "Взрыв на тропе (+35% мощи)"}
}

users = {}

def get_user(user_id):
    if user_id not in users:
        users[user_id] = {
            "gold": 1000,
            "gems": 50,
            "gingerbreads": 300,
            "inventory": {"Slingshotter": {"enchant": "Нет", "shiny": False}},
            "team": ["Slingshotter"],
            "owned_gears": ["Medkit"],
            "equipped_gears": ["Medkit"],
            "wave": 1
        }
    return users[user_id]

def get_unit_power(user, unit_name):
    base = ALL_UNITS[unit_name][1]
    data = user["inventory"][unit_name]
    
    ench_mult = 1.0
    for name, _, mult in ENCHANTS_POOL:
        if name == data["enchant"]:
            ench_mult = mult
            break
            
    shiny_mult = 1.56 if data["shiny"] else 1.0
    return int(base * ench_mult * shiny_mult)

def main_menu():
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row("🪙 Саммон (250 Gold)", "🪙 Саммон x10 (2,250 Gold)")
    markup.row("🎄 Xmas Саммон (150 🍪)", "⚔️ В катку")
    markup.row("🎒 Отряд и Юниты", "✨ Зачарование (25 💎)")
    markup.row("🛠 Снаряжение (Gear)", "👤 Профиль")
    return markup

@bot.message_handler(commands=['start'])
def start(message):
    get_user(message.from_user.id)
    bot.send_message(
        message.chat.id,
        "Добро пожаловать в **Noob Tower Defense 2**!\n"
        "• Крути саммон и выбивай юнитов (шанс **Shiny** — 1%)\n"
        "• Собирай отряд до 5 башен и зачаровывай их за 25 Gems\n"
        "• Проходи волны на сложности Easy, Medium или Hard",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "👤 Профиль")
def profile(message):
    user = get_user(message.from_user.id)
    team_lines = []
    base_power = 0
    for u in user["team"]:
        pwr = get_unit_power(user, u)
        base_power += pwr
        sh = "🌟" if user["inventory"][u]["shiny"] else ""
        ench = user["inventory"][u]["enchant"]
        ench_txt = f" [{ench}]" if ench != "Нет" else ""
        team_lines.append(f"{sh}{u}{ench_txt} ({pwr})")

    gear_mult = 1.0
    for g in user["equipped_gears"]:
        gear_mult *= GEARS_SHOP[g]["bonus"]
    total_power = int(base_power * gear_mult)

    text = (
        f"📊 **Профиль NTD 2:**\n"
        f"🪙 Gold: {user['gold']} | 💎 Gems: {user['gems']} | 🍪 Пряники: {user['gingerbreads']}\n"
        f"🌊 Текущая волна: {user['wave']}\n"
        f"🛠 Gear ({len(user['equipped_gears'])}/2): {', '.join(user['equipped_gears']) or 'Нет'}\n"
        f"🛡 Отряд ({len(user['team'])}/5): {', '.join(team_lines) or 'Пусто'}\n"
        f"💪 Итоговая боевая мощь: {total_power}"
    )
    bot.send_message(message.chat.id, text, parse_mode="Markdown")

def roll_from_pool(user, pool):
    rarities = list(RARITY_WEIGHTS.keys())
    weights = list(RARITY_WEIGHTS.values())
    chosen_rarity = random.choices(rarities, weights=weights, k=1)[0]
    
    available = [name for name, data in pool.items() if data[0] == chosen_rarity]
    if not available:
        available = list(pool.keys())
        
    dropped = random.choice(available)
    chosen_rarity = pool[dropped][0]
    is_shiny = random.random() < 0.01

    if dropped not in user["inventory"]:
        user["inventory"][dropped] = {"enchant": "Нет", "shiny": is_shiny}
        status = "🆕 Новый юнит!"
    else:
        if is_shiny and not user["inventory"][dropped]["shiny"]:
            user["inventory"][dropped]["shiny"] = True
            status = "🌟 Улучшен до SHINY!"
        else:
            user["gold"] += 50
            status = "♻️ Дубликат (+50 Gold)"

    return dropped, chosen_rarity, is_shiny, status

@bot.message_handler(func=lambda m: m.text == "🪙 Саммон (250 Gold)")
def summon_one(message):
    user = get_user(message.from_user.id)
    if user["gold"] < 250:
        bot.send_message(message.chat.id, "❌ Нужно 250 Gold! Проходи волны в катке.")
        return

    user["gold"] -= 250
    unit, rarity, is_shiny, status = roll_from_pool(user, STANDARD_UNITS)
    shiny_tag = "🌟 SHINY " if is_shiny else ""
    bot.send_message(
        message.chat.id,
        f"🎉 Выпал: **{shiny_tag}{unit}** [{rarity}]\n{status}",
        parse_mode="Markdown"
    )

@bot.message_handler(func=lambda m: m.text == "🪙 Саммон x10 (2,250 Gold)")
def summon_ten(message):
    user = get_user(message.from_user.id)
    if user["gold"] < 2250:
        bot.send_message(message.chat.id, "❌ Нужно 2,250 Gold!")
        return

    user["gold"] -= 2250
    lines = []
    for _ in range(10):
        unit, rarity, is_shiny, status = roll_from_pool(user, STANDARD_UNITS)
        s_tag = "🌟" if is_shiny else ""
        lines.append(f"• {s_tag}**{unit}** [{rarity}] — {status}")
    bot.send_message(message.chat.id, "🎰 **x10 Саммон NTD 2:**\n\n" + "\n".join(lines), parse_mode="Markdown")

@bot.message_handler(func=lambda m: m.text == "🎄 Xmas Саммон (150 🍪)")
def summon_xmas(message):
    user = get_user(message.from_user.id)
    if user["gingerbreads"] < 150:
        bot.send_message(message.chat.id, "❌ Нужно 150 пряников (🍪)! Они падают за победы в катке.")
        return

    user["gingerbreads"] -= 150
    unit, rarity, is_shiny, status = roll_from_pool(user, EVENT_UNITS)
    shiny_tag = "🌟 SHINY " if is_shiny else ""
    bot.send_message(
        message.chat.id,
        f"🎄 **Xmas Баннер:**\nВыпал: **{shiny_tag}{unit}** [{rarity}]\n{status}",
        parse_mode="Markdown"
    )

@bot.message_handler(func=lambda m: m.text == "🎒 Отряд и Юниты")
def manage_team(message):
    user = get_user(message.from_user.id)
    markup = types.InlineKeyboardMarkup()
    for unit, data in user["inventory"].items():
        sel = "✅ " if unit in user["team"] else ""
        sh = "🌟" if data["shiny"] else ""
        pwr = get_unit_power(user, unit)
        rarity = ALL_UNITS[unit][0]
        markup.add(types.InlineKeyboardButton(f"{sel}{sh}{unit} [{rarity}] ({pwr})", callback_data=f"team_{unit}"))
    bot.send_message(message.chat.id, "Выбери до 5 башен в отряд:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("team_"))
def toggle_team(call):
    user = get_user(call.from_user.id)
    unit = call.data.replace("team_", "")
    if unit in user["team"]:
        user["team"].remove(unit)
    else:
        if len(user["team"]) >= 5:
            bot.answer_callback_query(call.id, "❌ Максимум 5 башен в отряде!")
            return
        user["team"].append(unit)

    markup = types.InlineKeyboardMarkup()
