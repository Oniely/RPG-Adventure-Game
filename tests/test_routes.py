import os
import pathlib
import subprocess
import sys

import pytest
from conftest import FixedRng, edit_save, new_game, read_save

import app as app_module
from utils.battle import current_enemy
from utils.data import BOSSES, ENEMIES, ITEMS

FLASKR = pathlib.Path(__file__).resolve().parent.parent / "flaskr"


@pytest.mark.parametrize("path", ["/game", "/explore?location=Forest", "/battle?location=Forest", "/victory"])
def test_pages_without_a_player_redirect_to_start(client, path):
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"] == "/start"


@pytest.mark.parametrize(
    "method,path",
    [
        ("post", "/sleep"),
        ("get", "/inventory"),
        ("post", "/inventory/use"),
        ("post", "/inventory/equip"),
        ("post", "/merchant/buy"),
        ("post", "/merchant/sell"),
    ],
)
def test_json_endpoints_without_a_player_return_404_json(client, method, path):
    response = getattr(client, method)(path)
    assert response.status_code == 404
    assert response.get_json() == {"error": "Player not found"}


@pytest.mark.parametrize("action", ["attack", "defend", "run"])
def test_battle_actions_without_a_battle_return_400_json(client, action):
    assert client.post(f"/battle/{action}").status_code == 400
    new_game(client)
    response = client.post(f"/battle/{action}")
    assert response.status_code == 400
    assert response.get_json() == {"error": "Battle state not found"}


@pytest.mark.parametrize("player_class", ["9", "", "abc"])
def test_start_with_invalid_class_redirects_back(client, player_class):
    response = client.post("/start", data={"player_class": player_class, "player_name": "x"})
    assert response.status_code == 302
    assert response.headers["Location"] == "/start"
    assert read_save(client)[0] is None


def test_start_without_class_or_name_redirects_back(client):
    assert client.post("/start", data={}).headers["Location"] == "/start"
    assert client.post("/start", data={"player_class": "1", "player_name": " "}).headers["Location"] == "/start"


@pytest.mark.parametrize("path", ["/explore?location=Nowhere", "/explore", "/battle?location=Nowhere", "/battle"])
def test_unknown_location_redirects_to_game(client, path):
    new_game(client)
    response = client.get(path)
    assert response.status_code == 302
    assert response.headers["Location"] == "/game"


def test_bad_form_input_returns_400_json(client):
    new_game(client)
    for path, data in [
        ("/inventory/use", {}),
        ("/inventory/use", {"item_index": "x"}),
        ("/inventory/equip", {"weapon_index": "99"}),
        ("/merchant/buy", {"item_index": "0"}),
        ("/merchant/sell", {"sell_type": "armor", "item_index": "1"}),
    ]:
        response = client.post(path, data=data)
        assert response.status_code == 400, path
        assert "error" in response.get_json()


def test_new_game_is_saved_in_the_session(client):
    new_game(client, "1", "Merlin")
    player, world = read_save(client)
    assert player["class"] == "Wizard"
    assert player["username"] == "Merlin"
    assert world == {"defeated_enemies": {}, "visited_areas": [], "current_battle": {}}
    assert client.get("/game").status_code == 200
    assert client.get("/start").headers["Location"] == "/game"


def test_two_clients_have_independent_saves(app):
    alice, bob = app.test_client(), app.test_client()
    new_game(alice, "1", "Alice")
    assert alice.get("/game").status_code == 200
    assert bob.get("/game").headers["Location"] == "/start"

    new_game(bob, "2", "Bob")
    edit_save(alice, player=lambda p: p.update(HP=3))
    assert b"Alice" in alice.get("/game").data
    assert b"Bob" in bob.get("/game").data
    assert read_save(alice)[0]["HP"] == 3
    assert read_save(bob)[0]["HP"] == 25

    alice.post("/reset-game")
    assert read_save(alice)[0] is None
    assert read_save(bob)[0]["username"] == "Bob"


def test_no_save_files_are_written(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    new_game(client)
    client.get("/game")
    client.post("/sleep")
    assert list(tmp_path.iterdir()) == []


def test_ambush_keeps_the_enemy_out_of_the_url(client, monkeypatch):
    new_game(client)
    monkeypatch.setattr(app_module.random, "random", lambda: 0.0)
    response = client.get("/explore?location=Forest")
    assert response.status_code == 302
    assert response.headers["Location"] == "/battle?location=Forest"
    _, world = read_save(client)
    assert world["current_battle"]["area"] == "Forest"
    assert world["current_battle"]["name"] in [e["name"] for e in ENEMIES["Forest"]]

    page = client.get("/battle?location=Forest").data.decode()
    assert world["current_battle"]["name"] in page


def test_battle_resumes_the_saved_enemy(client):
    new_game(client)
    client.get("/battle?location=Cave")
    _, first = read_save(client)
    for _ in range(3):
        client.get("/battle?location=Cave")
    assert read_save(client)[1]["current_battle"] == first["current_battle"]


def test_battle_page_shows_portrait_and_boss_badge(client):
    new_game(client)
    edit_save(client, world=lambda w: w["defeated_enemies"].update(Cave=["Cave Bat", "Skeleton", "Goblin"]))
    page = client.get("/battle?location=Cave").data.decode()
    assert "Goblin Warlord" in page
    assert "BOSS" in page
    assert "boss-portrait" in page
    assert "/static/images/goblin.png" in page


def test_cave_bat_portrait_path(client):
    new_game(client)
    edit_save(client, world=lambda w: w["defeated_enemies"].update(Cave=["Skeleton", "Goblin"]))
    page = client.get("/battle?location=Cave").data.decode()
    assert "/static/images/cavebat.png" in page


def test_cleared_area_shows_closed_and_battle_redirects(client, monkeypatch):
    new_game(client)
    edit_save(client, world=lambda w: w["defeated_enemies"].update(Swamp=["a", "b", "c", "Bog Behemoth"]))
    monkeypatch.setattr(app_module.random, "random", lambda: 0.0)
    assert b"Area is Closed" in client.get("/explore?location=Swamp").data
    response = client.get("/battle?location=Swamp")
    assert response.headers["Location"] == "/explore?location=Swamp"


def test_bought_potion_can_be_used(client):
    new_game(client, "1")
    assert client.post("/merchant/buy", data={"item_index": "2"}).get_json() == {"message": "Purchased Health Potion!"}
    edit_save(client, player=lambda p: p.update(HP=2))
    items = client.get("/inventory").get_json()["items"]
    assert items[-1]["name"] == "Health Potion" and items[-1]["usable"]
    response = client.post("/inventory/use", data={"item_index": str(len(items))})
    assert response.status_code == 200
    assert read_save(client)[0]["HP"] == 12


def test_inventory_describes_items_and_sell_values(client):
    new_game(client)
    edit_save(client, player=lambda p: p["inventory"]["items"].append({"name": "Echo Crystal", **ITEMS["Echo Crystal"]}))
    data = client.get("/inventory").get_json()
    crystal = data["items"][-1]
    assert crystal["usable"] is False
    assert crystal["sell_value"] == 20
    assert data["weapons"][0]["sell_value"] == 10
    assert client.post("/merchant/sell", data={"sell_type": "weapon", "item_index": "1"}).status_code == 400


def test_defend_then_attack_through_the_api(client, monkeypatch):
    new_game(client, "2")
    client.get("/battle?location=Forest")
    monkeypatch.setattr("utils.battle.random", FixedRng(dice=3))
    hp = read_save(client)[0]["HP"]
    data = client.post("/battle/defend").get_json()
    assert data["focus"] is True
    assert data["player"]["HP"] < hp
    assert read_save(client)[1]["current_battle"]["focus"] is True
    data = client.post("/battle/attack").get_json()
    assert data["message"].startswith("Focused strike!")
    assert data["focus"] is False


def test_killing_a_boss_records_it_and_levels_up(client, monkeypatch):
    new_game(client, "2")
    edit_save(client, world=lambda w: w["defeated_enemies"].update(Forest=["Diwata", "Kapri", "Tikbalang"]))
    client.get("/battle?location=Forest")
    edit_save(client, world=lambda w: w["current_battle"].update(HP=1))
    monkeypatch.setattr("utils.battle.random", FixedRng())
    data = client.post("/battle/attack").get_json()
    assert data["battle_over"] is True
    assert "Tikbalang King is defeated!" in data["message"]
    assert "Level up!" in data["message"]
    player, world = read_save(client)
    assert world["defeated_enemies"]["Forest"][-1] == "Tikbalang King"
    assert world["current_battle"] == {}
    assert player["LVL"] == 2 and player["EXP"] == 50 and player["MAX_HP"] == 30
    assert player["inventory"]["items"][-1]["name"] == "Forest Boss Trophy"


def test_victory_after_the_last_boss(client, monkeypatch):
    new_game(client)

    def nearly_done(w):
        w["defeated_enemies"] = {area: ["x", "y", "z", boss["name"]] for area, boss in BOSSES.items()}
        w["defeated_enemies"]["Mountains"] = ["Tyanak", "Tik-tik", "Manananggal"]

    edit_save(client, world=nearly_done)
    client.get("/battle?location=Mountains")
    assert read_save(client)[1]["current_battle"]["name"] == "Manananggal Queen"
    edit_save(client, world=lambda w: w["current_battle"].update(HP=1))
    monkeypatch.setattr("utils.battle.random", FixedRng())
    data = client.post("/battle/attack").get_json()
    assert data["victory"] is True
    assert client.get("/victory").status_code == 200
    assert client.get("/game").headers["Location"] == "/victory"


def test_defeated_player_sees_game_over(client):
    new_game(client)
    edit_save(client, player=lambda p: p.update(HP=0))
    for path in ["/game", "/explore?location=Forest", "/battle?location=Forest"]:
        response = client.get(path)
        assert response.status_code == 200
        assert b"Game Over" in response.data


def test_sleep_heals_five_percent(client):
    new_game(client, "2")
    edit_save(client, player=lambda p: p.update(HP=10))
    data = client.post("/sleep").get_json()
    assert data["current_hp"] == 11
    assert client.post("/sleep").status_code == 200


def test_late_game_save_fits_in_the_cookie(app, client):
    new_game(client, "2", "x" * 24)

    def late_game(p):
        p.update(LVL=9, EXP=799, HP=61, MAX_HP=65, ATK=13, DEF=14, gold=9999)
        p["inventory"]["items"] = [{"name": name, **data} for name in ITEMS for data in [ITEMS[name]]] * 2
        p["inventory"]["weapons"] = [
            {"name": d["name"], "ATK": d["ATK"]}
            for area in ENEMIES.values()
            for e in area
            for d in e["DROPS"]
            if d["type"] == "weapon"
        ] + [{"name": "Iron Sword", "ATK": 5.0}] * 4

    def all_defeated(w):
        w["defeated_enemies"] = {
            area: [e["name"] for e in ENEMIES[area]] + ([BOSSES[area]["name"]] if area != "Mountains" else [])
            for area in ENEMIES
        }
        w["visited_areas"] = list(ENEMIES)

    edit_save(client, player=late_game, world=all_defeated)
    client.get("/battle?location=Mountains")
    player, world = read_save(client)
    assert len(player["inventory"]["items"]) == 36
    assert len(player["inventory"]["weapons"]) == 16
    assert current_enemy(world)["name"] == "Manananggal Queen"

    response = client.post("/battle/defend")
    assert response.status_code == 200
    cookie = next(h for h in response.headers.getlist("Set-Cookie") if h.startswith("session="))
    value = cookie.split(";", 1)[0]
    print(f"late-game session cookie: {len(value)} bytes, full header {len(cookie)} bytes")
    assert len(cookie) < 3500


def test_session_cookie_flags(client):
    response = new_game(client)
    cookie = response.headers["Set-Cookie"]
    for flag in ["HttpOnly", "SameSite=Lax", "Secure", "Expires="]:
        assert flag in cookie


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.data == b"ok"


def run_import(env):
    env = {k: v for k, v in {**os.environ, **env}.items() if v is not None}
    return subprocess.run([sys.executable, "-c", "import app"], cwd=FLASKR, env=env, capture_output=True, text=True)


def test_missing_secret_key_refuses_to_start():
    result = run_import({"SECRET_KEY": None, "FLASK_DEBUG": None})
    assert result.returncode != 0
    assert "SECRET_KEY is not set" in result.stderr


def test_missing_secret_key_is_allowed_in_debug():
    result = run_import({"SECRET_KEY": None, "FLASK_DEBUG": "1"})
    assert result.returncode == 0, result.stderr
    assert "insecure development key" in result.stderr
