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


def test_the_computers_do_not_play_until_they_are_asked_to(client):
    """One computer turn per request, so the browser can pause between them.

    They used to all play inside whichever request you sent, which meant their
    whole round arrived in one lump and you could not see it happen.
    """
    body = new_game(client, players=3, seed=7)
    view = body["view"]
    if not view["your_turn"]:
        assert view["players"][view["current"]]["is_you"] is False


def move(client, game_id, **payload):
    return client.post(f"/api/games/{game_id}/move", json=payload)


def advance_to_you(client, gid, view):
    """Play computer turns, one request each, until it is your turn again."""
    for _ in range(40):
        if view["your_turn"] or view["is_over"] or view["stuck"]:
            return view
        response = client.post(f"/api/games/{gid}/advance")
        assert response.status_code == 200, response.text
        view = response.json()["view"]
    raise AssertionError("the computers never handed the turn back")


def test_an_illegal_move_is_a_400_with_a_readable_reason(client):
    body = new_game(client)
    gid = body["game_id"]
    view = advance_to_you(client, gid, body["view"])
    # On the first turn the starter may only discard, so drawing is refused.
    if view["phase"] == "discard_only":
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


def test_advance_plays_exactly_one_computer_turn(client):
    body = new_game(client, players=3, seed=7)
    gid, view = body["game_id"], body["view"]
    if view["your_turn"]:
        return
    before = view["current"]
    after = client.post(f"/api/games/{gid}/advance").json()["view"]
    assert after["current"] != before


def test_advance_does_nothing_when_it_is_your_turn(client):
    body = new_game(client, players=3, seed=7)
    gid = body["game_id"]
    view = advance_to_you(client, gid, body["view"])
    if not view["your_turn"]:
        return
    again = client.post(f"/api/games/{gid}/advance").json()
    assert again["view"] == view
    assert again["advanced"] is False


def test_a_game_nobody_can_finish_is_reported_as_stuck_not_frozen(client):
    """A computer holding only jokers cannot discard. The game has to say so,
    or the player is left staring at a table that will never move again."""
    from conker.cards import Card

    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    session = games[gid]
    game = session.game
    game.current = 1
    game.phase = game.phase.__class__("action")
    game.players[1].hand[:] = [Card(9500, "JOKER", None), Card(9501, "JOKER", None)]
    result = client.post(f"/api/games/{gid}/advance").json()
    assert result["view"]["stuck"] is True
    assert any("cannot" in line or "stuck" in line for line in result["log"])


def test_you_can_play_a_whole_turn(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    view = advance_to_you(client, gid, body["view"])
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
    assert advance_to_you(client, gid, after)["your_turn"] or after["is_over"]


def test_the_log_says_what_happened(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    view = advance_to_you(client, gid, body["view"])
    if view["phase"] == "draw":
        view = move(client, gid, action="draw").json()["view"]
    card = next(c for c in view["you"]["hand"] if not c["is_joker"])
    log = move(client, gid, action="discard", card_id=card["id"]).json()["log"]
    assert any(f"discard {card['label']}" in line for line in log)


def test_no_response_ever_carries_another_players_cards(client):
    """Play a 2-player game to the end and check every response on the way."""
    body = new_game(client, players=2, seed=3)
    gid, view = body["game_id"], body["view"]
    for _ in range(300):
        view = advance_to_you(client, gid, view)
        if view["is_over"] or view["stuck"]:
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


# ----- scoring a proposed set of melds without playing them ------------------------


def test_check_scores_melds_without_changing_the_game(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    before = client.get(f"/api/games/{gid}").json()["view"]
    hand = before["you"]["hand"]
    response = client.post(f"/api/games/{gid}/check", json={"melds": [[{"card_id": hand[0]["id"]}]]})
    assert response.status_code == 200, response.text
    assert client.get(f"/api/games/{gid}").json()["view"] == before


def test_check_explains_why_a_meld_is_not_legal(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    hand = body["view"]["you"]["hand"]
    result = client.post(f"/api/games/{gid}/check", json={"melds": [[{"card_id": hand[0]["id"]}]]}).json()
    assert result["ok"] is False
    assert result["problem"]
    assert result["total"] == 0


def test_check_adds_up_a_legal_meld(client):
    """Build a hand by hand so the arithmetic is checkable: J Q K A of hearts is 41."""
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    session = games[gid]
    from conker.cards import Card

    hand = session.game.players[0].hand
    royals = [Card(9001, "J", "H"), Card(9002, "Q", "H"), Card(9003, "K", "H"), Card(9004, "A", "H")]
    hand.extend(royals)
    result = client.post(
        f"/api/games/{gid}/check",
        json={"melds": [[{"card_id": card.id} for card in royals]]},
    ).json()
    assert result["ok"] is True
    assert result["total"] == 41
    assert result["enough_to_go_down"] is True
    assert result["melds"][0]["kind"] == "run"


def test_check_knows_you_do_not_need_41_once_you_are_down(client):
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    games[gid].game.players[0].is_down = True
    result = client.post(f"/api/games/{gid}/check", json={"melds": []}).json()
    assert result["already_down"] is True


def test_you_may_use_the_card_you_are_taking_in_the_melds_you_go_down_with(client):
    """The discard you take is yours the moment you take it, so it may be in a meld."""
    body = new_game(client, players=2, seed=3)
    gid = body["game_id"]
    session = games[gid]
    from conker.cards import Card

    game = session.game
    game.phase = game.phase.__class__("draw")
    game.current = 0
    taken = Card(9100, "A", "H")
    game.discard_pile.append(taken)
    rest = [Card(9101, "J", "H"), Card(9102, "Q", "H"), Card(9103, "K", "H")]
    game.players[0].hand.extend(rest)
    response = move(
        client,
        gid,
        action="take_discard",
        melds=[[{"card_id": c.id} for c in rest + [taken]]],
    )
    assert response.status_code == 200, response.text
    assert games[gid].game.players[0].is_down


def test_your_own_moves_are_written_in_the_second_person(client):
    """"You draws 7H" is wrong English. The log must say "You draw 7H"."""
    body = new_game(client, players=2, seed=3)
    gid, view = body["game_id"], body["view"]
    view = advance_to_you(client, gid, view)
    if view["phase"] == "draw":
        view = move(client, gid, action="draw").json()["view"]
    card = next(c for c in view["you"]["hand"] if not c["is_joker"])
    log = move(client, gid, action="discard", card_id=card["id"]).json()["log"]
    mine = [line for line in log if line.startswith("You ")]
    assert mine, "your own moves should be in the log"
    for line in mine:
        assert " draws " not in line and " discards " not in line and " takes " not in line, line
    assert any(line.startswith("You discard ") for line in mine)


# ----- the things a public server needs ------------------------------------------


def test_there_is_a_health_check(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_every_page_carries_security_headers(client):
    headers = client.get("/").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" in headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]


def test_old_games_are_forgotten_so_memory_cannot_grow_without_end(client):
    from conker.web import api

    for _ in range(api.MAX_GAMES + 5):
        client.post("/api/games", json={"players": 2})
    assert len(games) <= api.MAX_GAMES


def test_a_forgotten_game_says_so_instead_of_crashing(client):
    from conker.web import api

    first = new_game(client, players=2)["game_id"]
    for _ in range(api.MAX_GAMES + 1):
        client.post("/api/games", json={"players": 2})
    response = client.get(f"/api/games/{first}")
    assert response.status_code == 404
    assert "new one" in response.json()["detail"]


def test_static_files_must_be_checked_before_they_are_reused(client):
    """A browser holding an old stylesheet runs new JavaScript against old CSS.

    That is not hypothetical: it once left a dragged card keeping its place in
    the row while being drawn somewhere else, because the rule that takes it
    out of the row had not arrived.
    """
    for path in ("/static/style.css", "/static/app.js"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.headers.get("cache-control") == "no-cache", path
