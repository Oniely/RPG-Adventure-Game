import copy
import random

from utils.data import (
    AREAS,
    BOSSES,
    BOSS_TRIGGER_KILLS,
    DEFEND_DAMAGE_FACTOR,
    ENEMIES,
    FOCUS_MULTIPLIER,
    LEVEL_UP,
    RUN_CHANCE,
)
from utils.game_logic import check_victory_condition, make_item
from utils.world import update_world_state


def roll_dice(rng=None):
    return (rng or random).randint(1, 6)


# Diminishing returns: each point of DEF matters less, and damage never collapses to a flat 1.
def calculate_damage(attacker, defender, weapon_bonus=0, rng=None, multiplier=1):
    base = attacker["ATK"] + weapon_bonus
    raw = base * (1 + roll_dice(rng) * 0.1) * multiplier
    final = max(1, round(raw * 10 / (10 + defender["DEF"])))
    return raw, raw - final, final


def find_enemy(area, name):
    boss = BOSSES.get(area)
    if boss and boss["name"] == name:
        return copy.deepcopy(boss)
    for enemy in ENEMIES.get(area, []):
        if enemy["name"] == name:
            return copy.deepcopy(enemy)
    return None


def encounter_enemies(area, world_state, rng=None):
    """Pick an enemy for the area, or None when the area is cleared."""
    if area not in AREAS:
        return None
    defeated = world_state.get("defeated_enemies", {}).get(area, [])
    boss = BOSSES[area]
    if boss["name"] in defeated:
        return None
    regular_kills = len([name for name in defeated if name != boss["name"]])
    if regular_kills >= BOSS_TRIGGER_KILLS:
        return copy.deepcopy(boss)
    available = [e for e in ENEMIES[area] if e["name"] not in defeated]
    if not available:
        return None
    return copy.deepcopy((rng or random).choice(available))


def add_drops(player, enemy, rng=None):
    drop = (rng or random).choice(enemy["DROPS"])
    if drop["type"] == "weapon":
        player["inventory"]["weapons"].append({"name": drop["name"], "ATK": drop["ATK"]})
    else:
        player["inventory"]["items"].append(make_item(drop["name"]))
    return drop


def exp_to_next_level(player):
    return player["LVL"] * 100


def add_experience(player, amount):
    """Add EXP, apply every level-up it triggers and return how many levels were gained."""
    player["EXP"] = player.get("EXP", 0) + amount
    player["LVL"] = player.get("LVL", 1)
    levels = 0
    while player["EXP"] >= exp_to_next_level(player):
        player["EXP"] -= exp_to_next_level(player)
        player["LVL"] += 1
        player["MAX_HP"] += LEVEL_UP["MAX_HP"]
        player["HP"] = player["MAX_HP"]
        player["ATK"] += LEVEL_UP["ATK"]
        player["DEF"] += LEVEL_UP["DEF"]
        levels += 1
    return levels


def start_battle(world, area, rng=None):
    """Resume the saved battle for this area or start a new one. Returns the enemy or None."""
    current = current_enemy(world)
    if current and world["current_battle"].get("area") == area:
        return current
    enemy = encounter_enemies(area, world, rng)
    set_battle(world, area, enemy)
    return enemy


def set_battle(world, area, enemy, focus=False):
    # Only the name and HP are saved; the rest comes from the enemy tables.
    if enemy:
        world["current_battle"] = {"area": area, "name": enemy["name"], "HP": enemy["HP"], "focus": focus}
    else:
        world["current_battle"] = {}


def current_enemy(world):
    battle = world.get("current_battle") or {}
    enemy = find_enemy(battle.get("area"), battle.get("name"))
    if enemy is None:
        return None
    enemy["HP"] = battle.get("HP", enemy["HP"])
    return enemy


def _end_battle(world):
    world["current_battle"] = {}


def _result(player, world, enemy, message):
    if player["HP"] <= 0:
        player["HP"] = 0
        _end_battle(world)
        return {
            "message": message + " You have been defeated!",
            "battle_over": True,
            "player": player,
            "enemy": enemy,
            "focus": False,
        }
    world["current_battle"]["HP"] = enemy["HP"]
    return {
        "message": message,
        "battle_over": False,
        "player": player,
        "enemy": enemy,
        "focus": bool(world["current_battle"].get("focus")),
    }


def attack(player, world, rng=None):
    enemy = current_enemy(world)
    if not (player and enemy):
        return {"error": "Battle state not found"}
    battle = world["current_battle"]
    area = battle["area"]

    focused = bool(battle.get("focus"))
    battle["focus"] = False
    weapon_bonus = (player.get("equipped_weapon") or {}).get("ATK", 0)
    multiplier = FOCUS_MULTIPLIER if focused else 1
    _, _, damage = calculate_damage(player, enemy, weapon_bonus, rng, multiplier)
    enemy["HP"] = max(0, enemy["HP"] - damage)
    message = f"{'Focused strike! ' if focused else ''}You attacked {enemy['name']} for {damage} damage!"

    if enemy["HP"] <= 0:
        message += f" {enemy['name']} is defeated!"
        update_world_state(world, area, enemy["name"])
        drop = add_drops(player, enemy, rng)
        message += f" It dropped {drop['name']}."
        levels = add_experience(player, enemy["EXP_DROP"])
        if levels:
            message += (
                f" Level up! You are now level {player['LVL']}"
                f" (+{LEVEL_UP['MAX_HP'] * levels} MAX HP, +{LEVEL_UP['ATK'] * levels} ATK,"
                f" +{LEVEL_UP['DEF'] * levels} DEF)."
            )
        _end_battle(world)
        result = {"message": message, "battle_over": True, "player": player, "enemy": enemy, "focus": False}
        if check_victory_condition(world):
            player["victory"] = True
            result["message"] += " You have cleared all areas!"
            result["victory"] = True
        return result

    _, _, hit = calculate_damage(enemy, player, 0, rng)
    player["HP"] -= hit
    return _result(player, world, enemy, f"{message} {enemy['name']} counterattacked for {hit} damage!")


def defend(player, world, rng=None):
    enemy = current_enemy(world)
    if not (player and enemy):
        return {"error": "Battle state not found"}
    _, _, damage = calculate_damage(enemy, player, 0, rng)
    hit = max(1, round(damage * DEFEND_DAMAGE_FACTOR))
    player["HP"] -= hit
    world["current_battle"]["focus"] = True
    bonus = round((FOCUS_MULTIPLIER - 1) * 100)
    message = (
        f"You brace yourself! {enemy['name']} attacked for {hit} damage (halved by your guard)."
        f" You gain Focus: your next attack deals +{bonus}% damage!"
    )
    return _result(player, world, enemy, message)


def run(player, world, rng=None):
    enemy = current_enemy(world)
    if not (player and enemy):
        return {"error": "Battle state not found"}
    if (rng or random).random() > RUN_CHANCE:
        _end_battle(world)
        return {
            "message": "You successfully escaped the battle!",
            "battle_over": True,
            "player": player,
            "enemy": enemy,
            "focus": False,
        }
    _, _, hit = calculate_damage(enemy, player, 0, rng)
    player["HP"] -= hit
    return _result(
        player, world, enemy, f"Escape failed! As you try to run, {enemy['name']} attacked you for {hit} damage!"
    )
