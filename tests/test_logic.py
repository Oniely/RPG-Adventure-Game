import pathlib

import pytest
from conftest import FixedRng

from utils.battle import add_experience, attack, calculate_damage, defend, encounter_enemies, set_battle
from utils.data import BOSSES, ENEMIES, ITEMS, SHOP_ITEMS
from utils.game_logic import (
    buy_item,
    check_victory_condition,
    get_class_data,
    is_usable,
    item_value,
    sell_item,
    use_item,
    weapon_value,
)
from utils.world import new_world

STATIC = pathlib.Path(__file__).resolve().parent.parent / "flaskr" / "static"


def all_enemies():
    return [e for area in ENEMIES.values() for e in area] + list(BOSSES.values())


def test_damage_uses_diminishing_returns():
    rng = FixedRng(dice=1)
    attacker = {"ATK": 10}
    # raw = 10 * 1.1 = 11
    assert calculate_damage(attacker, {"DEF": 0}, rng=rng)[2] == 11
    assert calculate_damage(attacker, {"DEF": 10}, rng=rng)[2] == 6
    # The old raw - raw * DEF / 10 formula collapsed this to 1.
    assert calculate_damage(attacker, {"DEF": 20}, rng=rng)[2] == 4
    assert calculate_damage({"ATK": 1}, {"DEF": 50}, rng=rng)[2] == 1


def test_weapon_bonus_and_multiplier_apply_to_raw_damage():
    rng = FixedRng(dice=5)
    raw, _, final = calculate_damage({"ATK": 6}, {"DEF": 0}, weapon_bonus=2, rng=rng, multiplier=1.5)
    assert raw == pytest.approx(8 * 1.5 * 1.5)
    assert final == 18


def test_level_up_adds_max_hp_once_and_keeps_leftover_exp():
    player = {"LVL": 1, "EXP": 0, "HP": 5, "MAX_HP": 20, "ATK": 6, "DEF": 4}
    assert add_experience(player, 130) == 1
    assert player == {"LVL": 2, "EXP": 30, "HP": 25, "MAX_HP": 25, "ATK": 7, "DEF": 5}


def test_multiple_level_ups_in_one_gain():
    player = {"LVL": 1, "EXP": 0, "HP": 1, "MAX_HP": 20, "ATK": 6, "DEF": 4}
    assert add_experience(player, 350) == 2
    assert (player["LVL"], player["EXP"], player["MAX_HP"], player["HP"]) == (3, 50, 30, 30)


def test_exp_per_enemy_tier():
    for area in ENEMIES.values():
        assert [e["EXP_DROP"] for e in area] == [30, 40, 50]
    assert all(b["EXP_DROP"] == 150 for b in BOSSES.values())


def test_every_enemy_has_an_existing_portrait():
    for enemy in all_enemies():
        assert (STATIC / enemy["image"]).is_file(), enemy["name"]
    cave_bat = next(e for e in ENEMIES["Cave"] if e["name"] == "Cave Bat")
    assert cave_bat["image"] == "images/cavebat.png"


def test_bosses_are_unique_and_flagged():
    names = {area: boss["name"] for area, boss in BOSSES.items()}
    assert names == {
        "Forest": "Tikbalang King",
        "Cave": "Goblin Warlord",
        "Swamp": "Bog Behemoth",
        "Mountains": "Manananggal Queen",
    }
    assert all(boss["boss"] for boss in BOSSES.values())


def test_every_drop_heals_or_sells():
    for enemy in all_enemies():
        for drop in enemy["DROPS"]:
            if drop["type"] == "weapon":
                assert weapon_value(drop) == drop["ATK"] * 5
            else:
                assert drop["name"] in ITEMS, drop["name"]
                assert is_usable({"name": drop["name"]}) or ITEMS[drop["name"]]["value"] > 0


def test_boss_appears_after_three_kills_then_area_closes():
    world = new_world()
    world["defeated_enemies"]["Forest"] = ["Diwata", "Kapri"]
    assert encounter_enemies("Forest", world, FixedRng())["name"] == "Tikbalang"
    world["defeated_enemies"]["Forest"].append("Tikbalang")
    assert encounter_enemies("Forest", world, FixedRng())["name"] == "Tikbalang King"
    world["defeated_enemies"]["Forest"].append("Tikbalang King")
    assert encounter_enemies("Forest", world, FixedRng()) is None
    assert encounter_enemies("Nowhere", world, FixedRng()) is None


def test_victory_needs_all_four_new_bosses():
    world = new_world()
    world["defeated_enemies"] = {area: ["Big Boss"] for area in BOSSES}
    assert not check_victory_condition(world)
    world["defeated_enemies"] = {area: [boss["name"]] for area, boss in BOSSES.items()}
    assert check_victory_condition(world)
    world["defeated_enemies"]["Cave"] = []
    assert not check_victory_condition(world)


def test_defend_halves_the_hit_and_grants_focus():
    player = get_class_data("2", "Tank")
    world = new_world()
    enemy = next(e for e in ENEMIES["Mountains"] if e["name"] == "Tyanak")
    set_battle(world, "Mountains", enemy)
    rng = FixedRng(dice=6)
    full_hit = calculate_damage(enemy, player, rng=rng)[2]

    result = defend(player, world, rng)
    assert player["HP"] == 25 - max(1, round(full_hit * 0.5))
    assert result["focus"] is True
    assert world["current_battle"]["focus"] is True

    normal = calculate_damage(player, enemy, player["equipped_weapon"]["ATK"], rng)[2]
    focused = calculate_damage(player, enemy, player["equipped_weapon"]["ATK"], rng, 1.5)[2]
    result = attack(player, world, rng)
    assert result["message"].startswith(f"Focused strike! You attacked Tyanak for {focused} damage!")
    assert focused > normal
    assert result["focus"] is False


def test_bought_potion_keeps_its_item_data_and_heals():
    player = get_class_data("1", "Mage")
    potion = next(i for i, item in enumerate(SHOP_ITEMS, start=1) if item["name"] == "Health Potion")
    assert "message" in buy_item(player, potion)
    bought = player["inventory"]["items"][-1]
    assert bought == {"name": "Health Potion", "heal": 0.5, "value": 15}
    player["HP"] = 1
    assert "restored 10 HP" in use_item(player, len(player["inventory"]["items"]))["message"]
    assert player["HP"] == 11


def test_old_saves_without_item_data_fall_back_to_the_catalog():
    assert is_usable({"name": "Health Potion"})
    assert item_value({"name": "Gold Nugget"}) == 40


def test_drops_can_be_used_or_sold():
    player = get_class_data("3", "Scout")
    player["inventory"]["items"] = [{"name": "Herbs", **ITEMS["Herbs"]}, {"name": "Gold Nugget", **ITEMS["Gold Nugget"]}]
    player["HP"] = 10
    assert "restored 3 HP" in use_item(player, 1)["message"]
    assert "cannot be used" in use_item(player, 1)["error"]
    gold = player["gold"]
    assert sell_item(player, "item", 1) == {"message": "Sold Gold Nugget for 40 gold."}
    assert player["gold"] == gold + 40


def test_cannot_sell_only_copy_of_equipped_weapon():
    player = get_class_data("2", "Knight")
    assert "error" in sell_item(player, "weapon", 1)
    buy_item(player, 1)
    assert "error" in sell_item(player, "weapon", 1)
    player["inventory"]["weapons"].append({"name": "Basic Sword", "ATK": 2})
    assert sell_item(player, "weapon", 1) == {"message": "Sold Basic Sword for 10 gold."}
    assert sell_item(player, "weapon", 1) == {"message": "Sold Iron Sword for 25 gold."}


@pytest.mark.parametrize("value", [None, "", "abc", "0", "99"])
def test_bad_indexes_are_rejected(value):
    player = get_class_data("2", "Knight")
    assert "error" in use_item(player, value)
    assert "error" in buy_item(player, value)
    assert "error" in sell_item(player, "item", value)


def test_new_player_needs_class_and_name():
    assert get_class_data("9", "x") is None
    assert get_class_data(None, "x") is None
    assert get_class_data("1", "   ") is None
    assert get_class_data("1", "x" * 100)["username"] == "x" * 24
