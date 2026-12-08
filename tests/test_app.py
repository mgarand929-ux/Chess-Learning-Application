def test_game_page_and_move_api(tmp_path):
    from app import create_app

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DATABASE": str(tmp_path / "app.sqlite3"),
        }
    )
    client = app.test_client()

    page = client.get("/")
    assert page.status_code == 200
    assert b"Chess Tutor" in page.data
    assert b"Undo turn" in page.data
    assert b"Show move hints" in page.data
    assert b"Highlight suggested squares" in page.data
    assert b"OPPONENT'S LAST MOVE" in page.data

    initial = client.get("/api/game").get_json()
    assert len(initial["game"]["legal_moves"]) == 20
    assert initial["can_undo"] is False

    invalid = client.post(
        "/api/game/move", json={"from": "e2", "to": "e5"}
    )
    assert invalid.status_code == 400

    played = client.post(
        "/api/game/move", json={"from": "e2", "to": "e4"}
    )
    assert played.status_code == 200
    assert played.get_json()["bot_move"] is not None
    assert played.get_json()["played_move"] == "e2e4"
    assert played.get_json()["game"]["turn"] == "white"
    assert played.get_json()["game"]["opponent_last_move"]["piece"]
    assert played.get_json()["can_undo"] is True

    undone = client.post("/api/game/undo")
    restored = undone.get_json()
    assert undone.status_code == 200
    assert restored["game"]["turn"] == "white"
    assert restored["game"]["opponent_last_move"] is None
    assert restored["can_undo"] is False
    with client.session_transaction() as game_session:
        assert game_session["moves"] == []


def test_undo_api_rejects_when_there_is_no_turn_to_undo(tmp_path):
    from app import create_app

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DATABASE": str(tmp_path / "empty-undo.sqlite3"),
        }
    )

    response = app.test_client().post("/api/game/undo")

    assert response.status_code == 400
    assert "completed turn" in response.get_json()["error"]


def test_statistics_survive_app_restart(tmp_path):
    from app import create_app

    config = {
        "TESTING": True,
        "SECRET_KEY": "test-key",
        "DATABASE": str(tmp_path / "persistent.sqlite3"),
    }
    first_app = create_app(config)
    first_app.extensions["statistics_repository"].record_game("finished", "win")

    second_app = create_app(config)
    stats = second_app.test_client().get("/api/game").get_json()["statistics"]

    assert stats["games"] == 1
    assert stats["win_percentage"] == 100.0


def test_checkmate_is_recorded_once_in_the_scoreboard(tmp_path):
    from app import create_app

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "DATABASE": str(tmp_path / "mate.sqlite3"),
        }
    )
    client = app.test_client()
    with client.session_transaction() as game_session:
        game_session["moves"] = ["f2f3", "e7e5", "g2g4"]
        game_session["game_id"] = "mate-game"

    response = client.post(
        "/api/game/move", json={"from": "d8", "to": "h4"}
    )
    result = response.get_json()

    assert response.status_code == 200
    assert result["game"]["status"]["result"] == "loss"
    assert result["statistics"]["games"] == 1
    assert result["statistics"]["losses"] == 1
