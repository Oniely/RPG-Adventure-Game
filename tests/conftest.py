import os
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "flaskr"))
os.environ.setdefault("SECRET_KEY", "test-secret-key")

import app as app_module  # noqa: E402


class FixedRng:
    """Deterministic stand-in for the random module: fixed dice roll, first choice, fixed random()."""

    def __init__(self, dice=1, value=0.0):
        self.dice = dice
        self.value = value

    def randint(self, a, b):
        return self.dice

    def choice(self, seq):
        return seq[0]

    def random(self):
        return self.value


@pytest.fixture
def app():
    app_module.app.config.update(TESTING=True)
    return app_module.app


@pytest.fixture
def client(app):
    return app.test_client()


def new_game(client, player_class="2", name="Tester"):
    response = client.post("/start", data={"player_class": player_class, "player_name": name})
    assert response.status_code == 302
    return response


def edit_save(client, player=None, world=None):
    """Mutate the player/world stored in the client's session cookie."""
    with client.session_transaction() as sess:
        p, w = sess.get("player"), sess.get("world")
        if player:
            player(p)
        if world:
            world(w)
        sess["player"], sess["world"] = p, w


def read_save(client):
    with client.session_transaction() as sess:
        return sess.get("player"), sess.get("world")
