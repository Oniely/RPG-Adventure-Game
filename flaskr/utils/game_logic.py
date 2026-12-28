import copy

from utils.data import (
    AREAS,
    BOSSES,
    CLASSES,
    ITEMS,
    SHOP_ITEMS,
    SLEEP_HEAL,
    STARTING_GOLD,
    STARTING_ITEMS,
    WEAPON_SELL_PER_ATK,
)

MAX_NAME_LENGTH = 24


def make_item(name):
    return {"name": name, **ITEMS.get(name, {})}


def get_class_data(choice, username="Hero"):
    """Return a new player for the chosen class, or None for an unknown class or empty name."""
    data = CLASSES.get(str(choice))
    name = str(username or "").strip()[:MAX_NAME_LENGTH]
    if not data or not name:
        return None
    return {
        "class": data["class"],
        "HP": data["HP"],
        "MAX_HP": data["HP"],
        "ATK": data["ATK"],
        "DEF": data["DEF"],
        "LVL": 1,
        "EXP": 0,
        "username": name,
        "gold": STARTING_GOLD,
        "inventory": {
            "weapons": [copy.deepcopy(data["weapon"])],
            "items": [make_item(n) for n in STARTING_ITEMS],
        },
        "equipped_weapon": copy.deepcopy(data["weapon"]),
    }


def class_image(player, battle=False):
    for data in CLASSES.values():
        if data["class"] == (player or {}).get("class"):
            return data["battle_image"] if battle else data["image"]
    return None


def check_victory_condition(world_state):
    """Victory needs every area's boss defeated."""
    defeated = (world_state or {}).get("defeated_enemies", {})
    return all(BOSSES[area]["name"] in defeated.get(area, []) for area in AREAS)


# Saved items may lack fields, so fall back to the catalog by name.
def item_heal(item):
    return item.get("heal", ITEMS.get(item.get("name"), {}).get("heal", 0))


def item_value(item):
    return item.get("value", ITEMS.get(item.get("name"), {}).get("value", 5))


def weapon_value(weapon):
    return max(1, round((weapon.get("ATK") or 0) * WEAPON_SELL_PER_ATK))


def is_usable(item):
    return item_heal(item) > 0


def describe_item(item):
    heal = item_heal(item)
    if heal:
        return f"Heals {round(heal * 100)}% HP, sells for {item_value(item)} gold"
    return f"Sell to the merchant: {item_value(item)} gold"


def to_index(value, items):
    try:
        idx = int(value) - 1
    except (TypeError, ValueError):
        return -1
    return idx if 0 <= idx < len(items) else -1


def inventory_view(player):
    return {
        "gold": player.get("gold", 0),
        "HP": player["HP"],
        "MAX_HP": player["MAX_HP"],
        "equipped_weapon": player.get("equipped_weapon"),
        "weapons": [{**w, "sell_value": weapon_value(w)} for w in player["inventory"]["weapons"]],
        "items": [
            {**i, "usable": is_usable(i), "description": describe_item(i), "sell_value": item_value(i)}
            for i in player["inventory"]["items"]
        ],
    }


def equip_weapon(player, weapon_index):
    weapons = player["inventory"]["weapons"]
    idx = to_index(weapon_index, weapons)
    if idx < 0:
        return {"error": "Invalid weapon index"}
    player["equipped_weapon"] = copy.deepcopy(weapons[idx])
    return {"message": f"You have equipped {weapons[idx]['name']}."}


def use_item(player, item_index):
    items = player["inventory"]["items"]
    idx = to_index(item_index, items)
    if idx < 0:
        return {"error": "Invalid item index"}
    item = items[idx]
    if not is_usable(item):
        return {"error": f"{item['name']} cannot be used. Sell it to the merchant instead."}
    if player["HP"] >= player["MAX_HP"]:
        return {"error": "HP is full, cannot use this item!"}
    items.pop(idx)
    old_hp = player["HP"]
    amount = max(1, int(player["MAX_HP"] * item_heal(item)))
    player["HP"] = min(player["HP"] + amount, player["MAX_HP"])
    return {"message": f"You used a {item['name']} and restored {player['HP'] - old_hp} HP."}


def shop_items():
    return [{**item, "description": describe_item(item)} if item["type"] == "item" else dict(item) for item in SHOP_ITEMS]


def buy_item(player, item_index):
    idx = to_index(item_index, SHOP_ITEMS)
    if idx < 0:
        return {"error": "Invalid item selection."}
    selected = SHOP_ITEMS[idx]
    if player["gold"] < selected["cost"]:
        return {"error": "Not enough gold!"}
    player["gold"] -= selected["cost"]
    item = {k: v for k, v in selected.items() if k not in ("cost", "type")}
    player["inventory"]["weapons" if selected["type"] == "weapon" else "items"].append(item)
    return {"message": f"Purchased {selected['name']}!"}


def sell_item(player, sell_type, item_index):
    if sell_type not in ("weapon", "item"):
        return {"error": "Invalid sell type."}
    items = player["inventory"]["weapons" if sell_type == "weapon" else "items"]
    idx = to_index(item_index, items)
    if idx < 0:
        return {"error": "Invalid selection."}
    if sell_type == "weapon":
        name = items[idx]["name"]
        copies = len([w for w in items if w["name"] == name])
        if name == (player.get("equipped_weapon") or {}).get("name") and copies == 1:
            return {"error": "You can't sell your equipped weapon. Equip another one first."}
    sold = items.pop(idx)
    price = weapon_value(sold) if sell_type == "weapon" else item_value(sold)
    player["gold"] += price
    return {"message": f"Sold {sold['name']} for {price} gold."}


def sleep(player):
    if player["HP"] >= player["MAX_HP"]:
        return {"message": "HP is Full, Cannot Sleep!", "healed": 0, "current_hp": player["HP"], "max_hp": player["MAX_HP"]}
    old_hp = player["HP"]
    player["HP"] = round(min(player["HP"] + player["MAX_HP"] * SLEEP_HEAL, player["MAX_HP"]))
    return {
        "message": "You slept and restored some HP",
        "healed": player["HP"] - old_hp,
        "current_hp": player["HP"],
        "max_hp": player["MAX_HP"],
    }
