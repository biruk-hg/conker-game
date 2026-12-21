"""The simulator plays a whole game and writes down what happened, one line per move."""

import pytest

from conker.simulate import main, simulate


def test_same_seed_gives_the_same_game():
    assert simulate(3, seed=7).lines == simulate(3, seed=7).lines


def test_different_seeds_give_different_games():
    assert simulate(3, seed=1).lines != simulate(3, seed=2).lines


def test_game_ends_with_a_winner_who_has_no_cards_left():
    result = simulate(3, seed=7)
    assert result.game.is_over
    assert result.game.players[result.game.winner].hand == []
    assert "wins" in result.lines[-1]


def test_transcript_has_the_basic_moves():
    text = "\n".join(simulate(4, seed=3).lines)
    for phrase in ("draws", "discards", "goes down"):
        assert phrase in text


def test_every_line_names_a_player_or_is_a_heading():
    names = {"Abe", "Bea", "Cy"}
    for line in simulate(3, seed=5, names=["Abe", "Bea", "Cy"]).lines[2:]:
        assert line.startswith(("Round", "---", "Table")) or any(n in line for n in names), line


def test_deal_is_shown_first():
    lines = simulate(2, seed=1).lines
    assert lines[0].startswith("Game of 2 players")
    assert any("starts" in line for line in lines[:6])


@pytest.mark.parametrize("seats", [2, 3, 4, 6])
def test_nearly_every_game_finishes(seats):
    """Most games end with a winner. A few end with nobody able to move.

    That is not a bug in the rules. Two players can each be left holding one
    card that fits nothing on the table, and neither can ever gather the three
    cards a new meld needs, because every turn ends in a discard. A better
    player would hold a pair back instead of laying everything down the moment
    it is legal; this bot does not. See D39.
    """
    finished = sum(1 for seed in range(20) if simulate(seats, seed=seed).game.is_over)
    assert finished >= 17, f"only {finished} of 20 games at {seats} seats finished"


def test_main_prints_the_transcript(capsys):
    assert main(["--players", "3", "--seed", "4"]) == 0
    out = capsys.readouterr().out
    assert "wins" in out
