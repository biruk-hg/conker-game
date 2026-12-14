"""The HTTP API the browser talks to.

One human (seat 0) against computer players. The server owns the game; the
browser only ever asks it to do things and is told what it may see.
"""

import pytest
from fastapi.testclient import TestClient

from conker.web.api import app, games


@pytest.fixture(autouse=True)
def clean_table():
    games.clear()
    yield
    games.clear()


@pytest.fixture
def client():
    return TestClient(app)


def new_game(client, players=3, seed=7):
    response = client.post("/api/games", json={"players": players, "name": "You", "seed": seed})
    assert response.status_code == 200, response.text
    return response.json()


def test_creating_a_game_returns_your_view(client):
    body = new_game(client)
    assert "game_id" in body
    view = body["view"]
    assert view["seat"] == 0
    assert view["you"]["name"] == "You"
    assert len(view["players"]) == 3
    assert len(view["you"]["hand"]) in (13, 14)


def test_the_same_seed_deals_the_same_hand(client):
    first = new_game(client, seed=11)["view"]["you"]["hand"]
    second = new_game(client, seed=11)["view"]["you"]["hand"]
    assert [c["label"] for c in first] == [c["label"] for c in second]


def test_a_game_can_be_read_back(client):
    body = new_game(client)
    again = client.get(f"/api/games/{body['game_id']}")
    assert again.status_code == 200
    assert again.json()["view"]["you"]["hand"] == body["view"]["you"]["hand"]


def test_an_unknown_game_is_a_404(client):
    assert client.get("/api/games/nope").status_code == 404


def test_seat_counts_outside_the_rules_are_refused(client):
    for players in (1, 13):
        response = client.post("/api/games", json={"players": players})
        assert response.status_code == 422, players


def test_it_is_always_your_turn_when_the_server_hands_back_control(client):
    """The computers play their turns inside the request, so you never wait."""
    body = new_game(client)
    view = body["view"]
    assert view["your_turn"] or view["is_over"]


def move(client, game_id, **payload):
    return client.post(f"/api/games/{game_id}/move", json=payload)


def test_an_illegal_move_is_a_400_with_a_readable_reason(client):
    body = new_game(client)
    gid = body["game_id"]
    # On the first turn the starter may only discard, so drawing is refused.
    if body["view"]["phase"] == "discard_only":
        response = move(client, gid, action="draw")
        assert response.status_code == 400
        assert "discard" in response.json()["detail"].lower()


def test_an_illegal_move_changes_nothing(client):
    body = new_game(client)
    gid = body["game_id"]
    before = client.get(f"/api/games/{gid}").json()["view"]
    move(client, gid, action="discard", card_id=999999)
    after = client.get(f"/api/games/{gid}").json()["view"]
    assert before == after


def test_you_can_play_a_whole_turn(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    view = body["view"]
    if view["phase"] == "draw":
        response = move(client, gid, action="draw")
        assert response.status_code == 200, response.text
        view = response.json()["view"]
        assert view["phase"] == "action"
    card = next(c for c in view["you"]["hand"] if not c["is_joker"])
    response = move(client, gid, action="discard", card_id=card["id"])
    assert response.status_code == 200, response.text
    after = response.json()["view"]
    assert card["id"] not in [c["id"] for c in after["you"]["hand"]]
    assert after["your_turn"] or after["is_over"]


def test_the_log_says_what_happened(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    view = body["view"]
    if view["phase"] == "draw":
        view = move(client, gid, action="draw").json()["view"]
    card = next(c for c in view["you"]["hand"] if not c["is_joker"])
    log = move(client, gid, action="discard", card_id=card["id"]).json()["log"]
    assert any(f"discards {card['label']}" in line for line in log)


def test_no_response_ever_carries_another_players_cards(client):
    """Play a 2-player game to the end and check every response on the way."""
    body = new_game(client, players=2, seed=3)
    gid, view = body["game_id"], body["view"]
    for _ in range(300):
        if view["is_over"]:
            break
        if view["phase"] == "draw":
            view = move(client, gid, action="draw").json()["view"]
            if view["is_over"]:
                break
        choices = [c for c in view["you"]["hand"] if not c["is_joker"]]
        if not choices:
            break
        response = move(client, gid, action="discard", card_id=choices[0]["id"])
        assert response.status_code == 200, response.text
        view = response.json()["view"]
        game = games[gid].game
        shown = {c["id"] for c in view["you"]["hand"]}
        for seat, player in enumerate(game.players):
            if seat == 0:
                continue
            for card in player.hand:
                assert card.id not in shown, f"{card} belongs to {player.name} but was sent to you"


def test_the_home_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "conker" in response.text.lower()
