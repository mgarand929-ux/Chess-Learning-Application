import chess
import pytest

from chess_tutor.services.game_service import ChessGameService, IllegalMove


def test_initial_position_has_all_legal_white_moves():
    state = ChessGameService().get_state([])

    assert len(state["squares"]) == 64
    assert len(state["legal_moves"]) == 20
    assert state["turn"] == "white"
    assert state["status"]["over"] is False


def test_playing_a_legal_move_gets_a_bot_response():
    moves, bot_move = ChessGameService().play_turn([], "e2", "e4")

    assert moves[0] == "e2e4"
    assert bot_move is not None
    assert moves[1] == bot_move
    assert len(moves) == 2


def test_illegal_move_is_rejected():
    with pytest.raises(IllegalMove, match="not a legal move"):
        ChessGameService().play_turn([], "e2", "e5")


def test_hint_recommends_a_legal_move_and_names_its_piece():
    service = ChessGameService()
    hint = service.get_hint([])
    state = service.get_state([])

    assert hint is not None
    assert hint["piece"]
    assert hint["notation"]
    assert any(
        move["from"] == hint["from"] and move["to"] == hint["to"]
        for move in state["legal_moves"]
    )


def test_checkmate_is_reported_as_a_user_loss():
    state = ChessGameService().get_state(
        ["f2f3", "e7e5", "g2g4", "d8h4"]
    )

    assert state["status"] == {
        "over": True,
        "result": "loss",
        "message": "The bot wins this game.",
    }
    assert state["legal_moves"] == []


def test_promotion_defaults_to_a_queen():
    service = ChessGameService()
    history = [
        "a2a4",
        "h7h5",
        "a4a5",
        "h5h4",
        "a5a6",
        "h4h3",
        "a6b7",
        "h3g2",
        "b7a8",
    ]
    board = chess.Board()
    for uci in history[:-1]:
        board.push_uci(uci)

    assert board.turn == chess.WHITE
    updated, _ = service.play_turn(history[:-1], "b7", "a8")

    assert updated[0:2] == history[0:2]
    assert updated[-2] == "b7a8q"
