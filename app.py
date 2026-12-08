from __future__ import annotations

import os
import secrets
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, render_template, request, session

from chess_tutor.data.statistics_repository import StatisticsRepository
from chess_tutor.services.game_service import ChessGameService, IllegalMove


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("CHESS_TUTOR_SECRET", secrets.token_hex(32)),
        DATABASE=os.environ.get(
            "CHESS_TUTOR_DATABASE",
            str(Path(app.instance_path) / "chess_tutor.sqlite3"),
        ),
    )
    if test_config:
        app.config.update(test_config)

    app.extensions["game_service"] = ChessGameService()
    app.extensions["statistics_repository"] = StatisticsRepository(
        app.config["DATABASE"]
    )

    def ensure_game() -> list[str]:
        if "moves" not in session or "game_id" not in session:
            session["moves"] = []
            session["game_id"] = str(uuid4())
        return session["moves"]

    def response_payload(moves: list[str]) -> dict:
        service: ChessGameService = app.extensions["game_service"]
        repository: StatisticsRepository = app.extensions["statistics_repository"]
        game = service.get_state(moves)
        return {
            "game": game,
            "statistics": repository.get_statistics(),
            "can_undo": len(moves) >= 2 and not game["status"]["over"],
        }

    @app.get("/")
    def index():
        moves = ensure_game()
        payload = response_payload(moves)
        return render_template(
            "index.html",
            game=payload["game"],
            statistics=payload["statistics"],
            can_undo=payload["can_undo"],
        )

    @app.get("/api/game")
    def get_game():
        return jsonify(response_payload(ensure_game()))

    @app.post("/api/game/new")
    def new_game():
        session["moves"] = []
        session["game_id"] = str(uuid4())
        return jsonify(response_payload([]))

    @app.post("/api/game/undo")
    def undo_turn():
        service: ChessGameService = app.extensions["game_service"]
        try:
            session["moves"] = service.undo_turn(ensure_game())
        except IllegalMove as error:
            return jsonify(error=str(error)), 400
        return jsonify(response_payload(session["moves"]))

    @app.post("/api/game/move")
    def make_move():
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict):
            return jsonify(error="Send a JSON object with 'from' and 'to' squares."), 400

        service: ChessGameService = app.extensions["game_service"]
        repository: StatisticsRepository = app.extensions["statistics_repository"]
        moves = ensure_game()
        try:
            updated_moves, bot_move = service.play_turn(
                moves,
                payload.get("from"),
                payload.get("to"),
                payload.get("promotion"),
            )
        except IllegalMove as error:
            return jsonify(error=str(error)), 400

        session["moves"] = updated_moves
        game = service.get_state(updated_moves)
        if game["status"]["over"]:
            repository.record_game(session["game_id"], game["status"]["result"])

        return jsonify(
            game=game,
            statistics=repository.get_statistics(),
            can_undo=len(updated_moves) >= 2 and not game["status"]["over"],
            played_move=updated_moves[-2] if bot_move else updated_moves[-1],
            bot_move=bot_move,
        )

    @app.post("/api/game/hint")
    def get_hint():
        service: ChessGameService = app.extensions["game_service"]
        return jsonify(hint=service.get_hint(ensure_game()))

    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("FLASK_DEBUG") == "1")
