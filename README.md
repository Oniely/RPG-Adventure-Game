# Adventure Game

A small turn-based RPG set in a Filipino-folklore world, built with Flask. Pick a class, clear the Forest, Cave,
Swamp and Mountains, and defeat the four area bosses.

Each player's save (player stats plus world progress) lives in Flask's signed session cookie, so the server keeps
no state on disk and every browser has its own game. Clearing cookies or pressing **Reset Game** starts over.

## Run locally

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/flask --app flaskr/app run --debug --port 5050    # http://127.0.0.1:5050
```

`--debug` allows a missing `SECRET_KEY` (a dev key is used, with a warning). Without debug the app refuses to start
unless `SECRET_KEY` is set. Outside debug the session cookie is `Secure`; Chrome and Firefox still accept it on
`http://localhost`, and `SESSION_COOKIE_SECURE=0` turns it off for other plain-http setups (Safari included).

Production-style run with gunicorn:

```sh
SECRET_KEY=change-me .venv/bin/gunicorn --chdir flaskr app:app --bind 127.0.0.1:8000
```

## Tests and checks

```sh
.venv/bin/python -m pytest                              # unit and route tests
.venv/bin/python scripts/smoke.py                       # every referenced static file exists
.venv/bin/python scripts/smoke.py http://127.0.0.1:8000 # also fetch every page and asset from a running server
```

## CSS

Tailwind v3 builds `src/input.css` (Tailwind directives plus the game's custom CSS) into
`flaskr/static/css/tailwind.css`. The built file is committed, so deploys don't need Node.

```sh
pnpm install
pnpm build:css     # or pnpm watch:css while editing templates
```

Rebuild and commit the CSS after changing classes in `flaskr/templates`.

## Deploy on Render

`render.yaml` is a Blueprint for one free web service in Singapore. It installs `requirements.txt`, starts
`gunicorn --chdir flaskr app:app`, checks `/healthz`, pins Python 3.13.18 and generates a random `SECRET_KEY`.

1. Push the branch to GitHub.
2. In the Render dashboard choose **New > Blueprint**, pick the `RPG-Adventure-Game` repo and apply.
3. Custom domain: add it under the service's **Settings > Custom Domains** in Render, then in Cloudflare DNS
   create the `CNAME` record Render shows (pointing at `<service>.onrender.com`) with the proxy **off**
   (grey cloud, DNS only) so Render can issue the certificate.

Free services spin down when idle, so the first request after a while takes a few seconds. Saves are unaffected
because they live in the player's cookie. Changing `SECRET_KEY` invalidates every existing save.

## Project layout

```
flaskr/
  app.py               routes, session load/save, SECRET_KEY and cookie settings
  utils/data.py        classes, enemies, bosses, items, shop, balance constants
  utils/battle.py      damage, encounters, drops, EXP, attack/defend/run
  utils/game_logic.py  new player, victory check, inventory, merchant, sleep
  utils/world.py       new world state, defeat tracking
  templates/           Jinja pages and the inventory/merchant modals
  static/css/          built Tailwind CSS
  static/images/       art, transition video, effects
src/input.css          Tailwind entry plus the custom CSS
tests/                 pytest suite
scripts/smoke.py       static asset and live-server smoke check
render.yaml            Render Blueprint
```

## Balance

All numbers live in `flaskr/utils/data.py`.

### Combat

- Player damage: `raw = (ATK + weapon ATK) * (1 + d6 * 0.1)`; enemies use the same formula with no weapon.
- Damage taken: `final = max(1, round(raw * 10 / (10 + DEF)))`. 10 DEF halves a hit and 20 DEF cuts it to a third,
  but damage never collapses to 1 the way the old `raw - raw * DEF / 10` did.
- **Defend**: the enemy's hit that turn is halved after the formula (`max(1, round(final * 0.5))`), and the player gains
  **Focus**: the next Attack deals x1.5 raw damage. Focus doesn't stack and is shown as a `FOCUS +50%` badge.
- **Run**: 50% chance to escape; on a failure the enemy gets a free hit.
- **Sleep** (explore screen): restores 5% of MAX HP per use, outside battle only.
- Entering an area has a 30% chance of an immediate ambush; otherwise press Explore to fight.

### Classes

| Class | HP | ATK | DEF | Starting weapon |
| --- | --- | --- | --- | --- |
| Swordsman | 25 | 5 | 6 | Basic Sword (ATK 2) |
| Wizard | 20 | 6 | 4 | Basic Staff (ATK 2) |
| Ranger | 22 | 5 | 5 | Basic Bow (ATK 2) |

Everyone starts with 100 gold, a Small Potion and a Health Potion.

### Experience and levels

- Level threshold: `LVL * 100` EXP; leftover EXP carries over.
- Level up: +5 MAX HP (once), full heal, +1 ATK, +1 DEF.
- EXP per enemy, ranked inside each area by HP + 2 x ATK (DEF breaks ties): weak 30, average 40, strong 50; bosses 150.
- One area gives 270 EXP, so clearing areas in order lands you at Lv 2 after Forest, Lv 3 after Cave, Lv 4 after
  Swamp and Lv 5 after Mountains, which matches the recommended levels.

### Areas and enemies

The boss appears after 3 regular kills in the area. Once the boss is defeated, the area closes. Victory requires all four bosses.

| Area (rec. level) | Enemy | HP | ATK | DEF | EXP | Drops (one at random) |
| --- | --- | --- | --- | --- | --- | --- |
| Forest (Lv 1, base stats) | Diwata | 18 | 5 | 4 | 30 | Herbs / Nature Staff (ATK 3) |
| | Kapri | 20 | 4 | 5 | 40 | Mystic Acorn / Wooden Sword (ATK 3) |
| | Tikbalang | 22 | 6 | 3 | 50 | Lucky Feather / Hoof Blade (ATK 4) |
| | **Tikbalang King** (boss) | 45 | 7 | 4 | 150 | Forest Boss Trophy |
| Cave (Lv 2, ~+10% HP/ATK) | Cave Bat | 17 | 4 | 3 | 30 | Echo Crystal / Sonic Blade (ATK 3) |
| | Skeleton | 18 | 6 | 3 | 40 | Bone Fragment / Ancient Sword (ATK 3) |
| | Goblin | 20 | 6 | 4 | 50 | Gold Nugget / Goblin Sword (ATK 3) |
| | **Goblin Warlord** (boss) | 55 | 8 | 5 | 150 | Cave Boss Trophy |
| Swamp (Lv 3, ~+15% HP/ATK) | Bog Creature | 23 | 6 | 4 | 30 | Cursed Gem / Bog Staff (ATK 4) |
| | Mud Monster | 25 | 5 | 6 | 40 | Dark Shard / Mud Hammer (ATK 3) |
| | Swamp Beast | 28 | 6 | 5 | 50 | Toxic Fang / Poison Blade (ATK 4) |
| | **Bog Behemoth** (boss) | 65 | 9 | 5 | 150 | Swamp Boss Trophy |
| Mountains (Lv 4, ~+30% HP/ATK) | Tyanak | 23 | 8 | 4 | 30 | Demonic Doll / Tiny Blade (ATK 3) |
| | Tik-tik | 26 | 7 | 5 | 40 | Dark Essence / Shadow Bow (ATK 4) |
| | Manananggal | 33 | 7 | 4 | 50 | Bat Wing / Cursed Dagger (ATK 4) |
| | **Manananggal Queen** (boss) | 80 | 11 | 6 | 150 | Mountains Boss Trophy |

Bosses reuse their area's enemy art (Tikbalang, Goblin, Bog Creature, Manananggal), drawn larger with a red glow and a BOSS badge.

### Items

| Item | Use | Merchant pays |
| --- | --- | --- |
| Small Potion | Heals 25% MAX HP | 10 |
| Health Potion | Heals 50% MAX HP | 15 |
| Herbs | Heals 15% | 5 |
| Mystic Acorn | Heals 20% | 5 |
| Lucky Feather | Heals 25% | 5 |
| Bat Wing | Heals 20% | 5 |
| Bone Fragment | Sell | 10 |
| Echo Crystal | Sell | 20 |
| Toxic Fang | Sell | 20 |
| Dark Shard | Sell | 25 |
| Cursed Gem | Sell | 30 |
| Demonic Doll | Sell | 30 |
| Dark Essence | Sell | 35 |
| Gold Nugget | Sell | 40 |
| Boss trophies (x4) | Sell | 50 each |
| Any weapon | Equip | ATK x 5 (e.g. Hoof Blade 20) |

Healing amounts round down, with a minimum of 1 HP. You can't sell your only copy of the equipped weapon.

### Shop

| Item | Cost |
| --- | --- |
| Iron Sword (ATK 5) | 50 gold |
| Health Potion (heals 50%) | 30 gold |

### Sanity check

A simulation of 2,000 runs per class (run against the same numbers during the earlier static-site port) played the
areas in order, slept to full between fights, bought the Iron Sword and Health Potions, equipped the best weapon,
and drank a potion below 40% HP. It cleared the game 97-100% of the time. Without potions, no run beat every boss.
Bosses are meant to need potions, Defend and the merchant.
