import copy
import os
import random
import warnings
from datetime import timedelta

from flask import Flask, jsonify, redirect, render_template, request, session, url_for

from utils.battle import attack, current_enemy, defend, encounter_enemies, exp_to_next_level, run, set_battle, start_battle
from utils.data import AMBUSH_CHANCE, AREA_IMAGES, AREAS, CLASS_ORDER, CLASSES, RECOMMENDED_LEVEL, STARTING_GOLD
from utils.game_logic import (
    buy_item,
    check_victory_condition,
    class_image,
    equip_weapon,
    get_class_data,
    inventory_view,
    sell_item,
    shop_items,
    sleep as sleep_player,
    use_item,
)
from utils.world import new_world

app = Flask(__name__)

secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    if not app.debug:
        raise RuntimeError("SECRET_KEY is not set. Set it in the environment, or run with --debug for local development.")
    warnings.warn("SECRET_KEY is not set; using an insecure development key.", stacklevel=1)
    secret_key = "dev-only-insecure-key"

app.config.update(
    SECRET_KEY=secret_key,
    PERMANENT_SESSION_LIFETIME=timedelta(days=365),
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0" if app.debug else "1") == "1",
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_HTTPONLY=True,
)


def load_game():
    """Return (player, world) copies from the session; player is None when there is no save."""
    player = session.get("player")
    world = session.get("world") or new_world()
    return copy.deepcopy(player), copy.deepcopy(world)


def save_game(player, world):
    session.permanent = True
    session["player"] = player
    session["world"] = world


def no_player():
    return jsonify({"error": "Player not found"}), 404


def guard_page(player, world):
    """Redirect or game-over response for pages that need a living player, else None."""
    if not player:
        return redirect(url_for("start"))
    if player.get("victory") or check_victory_condition(world):
        player["victory"] = True
        save_game(player, world)
        return redirect(url_for("victory"))
    if not player["HP"] > 0:
        return render_template("game/game_over.html")
    return None


def page_context(player):
    return {"player": player, "exp_needed": exp_to_next_level(player)}


@app.route("/healthz")
def healthz():
    return "ok", 200


@app.route("/")
def home():
    player, _ = load_game()
    return render_template("game/home.html", player=player)


@app.route("/start", methods=["GET", "POST"])
def start():
    player, _ = load_game()
    if player:
        return redirect(url_for("game"))

    if request.method == "POST":
        player = get_class_data(request.form.get("player_class"), request.form.get("player_name"))
        if not player:
            return redirect(url_for("start"))
        save_game(player, new_world())
        return redirect(url_for("game"))

    classes = [{**CLASSES[key], "key": key} for key in CLASS_ORDER]
    return render_template("game/start.html", classes=classes, starting_gold=STARTING_GOLD)


@app.route("/game")
def game():
    player, world = load_game()
    response = guard_page(player, world)
    if response:
        return response
    world["current_battle"] = {}
    save_game(player, world)
    areas = [{"name": area, "level": RECOMMENDED_LEVEL[area]} for area in AREAS]
    return render_template("game/game.html", areas=areas, **page_context(player))


@app.route("/reset-game", methods=["POST", "GET"])
def reset_game():
    session.clear()
    return jsonify({"success": True})


@app.route("/explore")
def explore():
    location = request.args.get("location")
    player, world = load_game()
    response = guard_page(player, world)
    if response:
        return response
    if location not in AREAS:
        return redirect(url_for("game"))

    world["current_battle"] = {}
    enemy = encounter_enemies(location, world)
    if enemy and random.random() < AMBUSH_CHANCE:
        set_battle(world, location, enemy)
        save_game(player, world)
        return redirect(url_for("battle", location=location))

    save_game(player, world)
    return render_template(
        "game/explore.html",
        location=location,
        cleared_area=enemy is None,
        location_image=AREA_IMAGES[location],
        **page_context(player),
    )


@app.route("/sleep", methods=["POST"])
def sleep():
    player, world = load_game()
    if not player:
        return no_player()
    result = sleep_player(player)
    save_game(player, world)
    return jsonify(result)


@app.route("/battle")
def battle():
    location = request.args.get("location")
    player, world = load_game()
    response = guard_page(player, world)
    if response:
        return response
    if location not in AREAS:
        return redirect(url_for("game"))

    enemy = start_battle(world, location)
    save_game(player, world)
    if not enemy:
        return redirect(url_for("explore", location=location))
    return render_template(
        "game/battle.html",
        location=location,
        enemy=enemy,
        focus=bool(world["current_battle"].get("focus")),
        player_image=class_image(player, battle=True),
        **page_context(player),
    )


def battle_action(action):
    player, world = load_game()
    if not (player and current_enemy(world)):
        return jsonify({"error": "Battle state not found"}), 400
    result = action(player, world)
    save_game(player, world)
    result["exp_needed"] = exp_to_next_level(player)
    return jsonify(result)


@app.route("/battle/attack", methods=["POST"])
def battle_attack():
    return battle_action(attack)


@app.route("/battle/defend", methods=["POST"])
def battle_defend():
    return battle_action(defend)


@app.route("/battle/run", methods=["POST"])
def battle_run():
    return battle_action(run)


def player_action(action, *args):
    player, world = load_game()
    if not player:
        return no_player()
    result = action(player, *args)
    if "error" in result:
        return jsonify(result), 400
    save_game(player, world)
    return jsonify(result)


@app.route("/inventory", methods=["GET"])
def inventory():
    player, _ = load_game()
    if not player:
        return no_player()
    return jsonify(inventory_view(player))


@app.route("/inventory/equip", methods=["POST"], endpoint="equip_weapon")
def equip():
    return player_action(equip_weapon, request.form.get("weapon_index"))


@app.route("/inventory/use", methods=["POST"], endpoint="use_item")
def use():
    return player_action(use_item, request.form.get("item_index"))


@app.route("/merchant/buy_items")
def merchant_buy_items():
    return jsonify(shop_items())


@app.route("/merchant/buy", methods=["POST"])
def merchant_buy():
    return player_action(buy_item, request.form.get("item_index"))


@app.route("/merchant/sell", methods=["POST"])
def merchant_sell():
    return player_action(sell_item, request.form.get("sell_type"), request.form.get("item_index"))


@app.route("/victory")
def victory():
    player, world = load_game()
    if not player:
        return redirect(url_for("start"))
    if player.get("victory") or check_victory_condition(world):
        return render_template("game/victory.html", player=player)
    return redirect(url_for("game"))
