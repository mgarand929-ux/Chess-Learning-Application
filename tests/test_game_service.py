import chess
import pytest

from chess_tutor.services.game_service import ChessGameService, ChessSearch, IllegalMove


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


def test_undo_turn_removes_player_move_and_bot_reply():
    service = ChessGameService()
    moves, _ = service.play_turn([], "e2", "e4")

    assert service.undo_turn(moves) == []
    assert service.get_state(service.undo_turn(moves))["turn"] == "white"


def test_undo_turn_rejects_empty_or_finished_games():
    service = ChessGameService()

    with pytest.raises(IllegalMove, match="completed turn"):
        service.undo_turn([])
    with pytest.raises(IllegalMove, match="Start a new game"):
        service.undo_turn(["f2f3", "e7e5", "g2g4", "d8h4"])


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
    assert "strongest move" not in hint["message"]
    assert len(hint["message"]) < 150


def test_hint_reports_the_bot_move_in_a_later_position():
    state = ChessGameService().get_state(["e2e4", "e7e5"])

    assert state["opponent_last_move"] == {
        "piece": "pawn",
        "from": "e7",
        "to": "e5",
        "notation": "e5",
    }


def test_opponent_last_move_survives_a_player_move():
    state = ChessGameService().get_state(["e2e4", "e7e5", "g1f3"])

    assert state["opponent_last_move"]["notation"] == "e5"


def test_search_randomizes_equally_scored_moves(monkeypatch):
    search = ChessSearch(depth=1)
    monkeypatch.setattr(search, "_negamax", lambda *args: 0)
    selections = iter((lambda moves: moves[0], lambda moves: moves[-1]))
    monkeypatch.setattr(
        "chess_tutor.services.game_service.random.choice",
        lambda moves: next(selections)(moves),
    )
    board = chess.Board()
    board.push_uci("e2e4")

    first = search.best_move(board)
    second = search.best_move(board)

    assert first is not None
    assert second is not None
    assert first != second


def test_bot_has_multiple_near_best_replies_to_the_opening(monkeypatch):
    board = chess.Board()
    board.push_uci("e2e4")
    search = ChessSearch()
    available_moves = []

    def choose_last(moves):
        available_moves.extend(moves)
        return moves[-1]

    monkeypatch.setattr(
        "chess_tutor.services.game_service.random.choice", choose_last
    )

    selected = search.best_move(board)

    assert selected is not None
    assert selected in available_moves
    assert len(available_moves) > 1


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
