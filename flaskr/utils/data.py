AREAS = ["Forest", "Cave", "Swamp", "Mountains"]

AREA_IMAGES = {
    "Forest": "images/forest.webp",
    "Cave": "images/cave.webp",
    "Swamp": "images/swamp.webp",
    "Mountains": "images/mountains.webp",
}

RECOMMENDED_LEVEL = {"Forest": 1, "Cave": 2, "Swamp": 3, "Mountains": 4}

CLASSES = {
    "1": {
        "class": "Wizard",
        "HP": 20,
        "ATK": 6,
        "DEF": 4,
        "weapon": {"name": "Basic Staff", "ATK": 2},
        "image": "images/wizard.png",
        "battle_image": "images/wizard2.png",
    },
    "2": {
        "class": "Swordsman",
        "HP": 25,
        "ATK": 5,
        "DEF": 6,
        "weapon": {"name": "Basic Sword", "ATK": 2},
        "image": "images/swordsman.png",
        "battle_image": "images/swordsman2.png",
    },
    "3": {
        "class": "Ranger",
        "HP": 22,
        "ATK": 5,
        "DEF": 5,
        "weapon": {"name": "Basic Bow", "ATK": 2},
        "image": "images/ranger.png",
        "battle_image": "images/ranger2.png",
    },
}

# Order shown on the class select screen.
CLASS_ORDER = ["2", "1", "3"]

STARTING_GOLD = 100

EXP = {"weak": 30, "average": 40, "strong": 50, "boss": 150}
LEVEL_UP = {"MAX_HP": 5, "ATK": 1, "DEF": 1}
BOSS_TRIGGER_KILLS = 3
DEFEND_DAMAGE_FACTOR = 0.5
FOCUS_MULTIPLIER = 1.5
WEAPON_SELL_PER_ATK = 5
SLEEP_HEAL = 0.05
AMBUSH_CHANCE = 0.3
RUN_CHANCE = 0.5

# heal = fraction of MAX_HP restored on use; value = gold the merchant pays.
ITEMS = {
    "Small Potion": {"heal": 0.25, "value": 10},
    "Health Potion": {"heal": 0.5, "value": 15},
    "Herbs": {"heal": 0.15, "value": 5},
    "Mystic Acorn": {"heal": 0.2, "value": 5},
    "Lucky Feather": {"heal": 0.25, "value": 5},
    "Bat Wing": {"heal": 0.2, "value": 5},
    "Bone Fragment": {"value": 10},
    "Echo Crystal": {"value": 20},
    "Gold Nugget": {"value": 40},
    "Toxic Fang": {"value": 20},
    "Cursed Gem": {"value": 30},
    "Dark Shard": {"value": 25},
    "Demonic Doll": {"value": 30},
    "Dark Essence": {"value": 35},
    "Forest Boss Trophy": {"value": 50},
    "Cave Boss Trophy": {"value": 50},
    "Swamp Boss Trophy": {"value": 50},
    "Mountains Boss Trophy": {"value": 50},
}

STARTING_ITEMS = ["Small Potion", "Health Potion"]

SHOP_ITEMS = [
    {"name": "Iron Sword", "ATK": 5.0, "cost": 50, "type": "weapon"},
    {"name": "Health Potion", "heal": 0.5, "value": 15, "cost": 30, "type": "item"},
]


def _enemy(name, image, hp, atk, defense, exp, drops):
    return {
        "name": name,
        "image": image,
        "HP": hp,
        "MAX_HP": hp,
        "ATK": atk,
        "DEF": defense,
        "EXP_DROP": EXP[exp],
        "DROPS": drops,
    }


def _item(name):
    return {"name": name, "type": "item"}


def _weapon(name, atk):
    return {"name": name, "type": "weapon", "ATK": atk}


ENEMIES = {
    "Forest": [
        _enemy("Diwata", "images/diwata.png", 18, 5, 4, "weak", [_item("Herbs"), _weapon("Nature Staff", 3)]),
        _enemy("Kapri", "images/kapri.png", 20, 4, 5, "average", [_item("Mystic Acorn"), _weapon("Wooden Sword", 3)]),
        _enemy("Tikbalang", "images/tikbalang.png", 22, 6, 3, "strong", [_item("Lucky Feather"), _weapon("Hoof Blade", 4)]),
    ],
    "Cave": [
        _enemy("Cave Bat", "images/cavebat.png", 17, 4, 3, "weak", [_item("Echo Crystal"), _weapon("Sonic Blade", 3)]),
        _enemy("Skeleton", "images/skeleton.png", 18, 6, 3, "average", [_item("Bone Fragment"), _weapon("Ancient Sword", 3)]),
        _enemy("Goblin", "images/goblin.png", 20, 6, 4, "strong", [_item("Gold Nugget"), _weapon("Goblin Sword", 3)]),
    ],
    "Swamp": [
        _enemy("Bog Creature", "images/bog creature.png", 23, 6, 4, "weak", [_item("Cursed Gem"), _weapon("Bog Staff", 4)]),
        _enemy("Mud Monster", "images/mud monster.png", 25, 5, 6, "average", [_item("Dark Shard"), _weapon("Mud Hammer", 3)]),
        _enemy("Swamp Beast", "images/swamp beast.png", 28, 6, 5, "strong", [_item("Toxic Fang"), _weapon("Poison Blade", 4)]),
    ],
    "Mountains": [
        _enemy("Tyanak", "images/tyanak.png", 23, 8, 4, "weak", [_item("Demonic Doll"), _weapon("Tiny Blade", 3)]),
        _enemy("Tik-tik", "images/tik-tik.png", 26, 7, 5, "average", [_item("Dark Essence"), _weapon("Shadow Bow", 4)]),
        _enemy("Manananggal", "images/manananggal.png", 33, 7, 4, "strong", [_item("Bat Wing"), _weapon("Cursed Dagger", 4)]),
    ],
}


def _boss(name, image, hp, atk, defense, area):
    return {**_enemy(name, image, hp, atk, defense, "boss", [_item(f"{area} Boss Trophy")]), "boss": True}


BOSSES = {
    "Forest": _boss("Tikbalang King", "images/tikbalang.png", 45, 7, 4, "Forest"),
    "Cave": _boss("Goblin Warlord", "images/goblin.png", 55, 8, 5, "Cave"),
    "Swamp": _boss("Bog Behemoth", "images/bog creature.png", 65, 9, 5, "Swamp"),
    "Mountains": _boss("Manananggal Queen", "images/manananggal.png", 80, 11, 6, "Mountains"),
}
