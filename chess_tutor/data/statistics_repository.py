from __future__ import annotations

import sqlite3
from pathlib import Path


class StatisticsRepository: #this section confused me a bit, I know it stores the statistics of the game but I dont understand how it's written
    """Persists completed game results and calculates aggregate statistics."""

    _VALID_RESULTS = {"win", "loss", "draw"}

    def __init__(self, database_path: str | Path):  #magic method that initializes the class, takes a database path as input
        self.database_path = str(database_path)
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS completed_games (
                    game_id TEXT PRIMARY KEY,
                    result TEXT NOT NULL CHECK (result IN ('win', 'loss', 'draw')),
                    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    def record_game(self, game_id: str, result: str) -> None:
        if result not in self._VALID_RESULTS:
            raise ValueError(f"Unknown game result: {result}")
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO completed_games (game_id, result)
                VALUES (?, ?)
                ON CONFLICT(game_id) DO NOTHING
                """,
                (game_id, result),
            )

    def get_statistics(self) -> dict[str, int | float]:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT
                    COUNT(*) AS games,
                    COALESCE(SUM(result = 'win'), 0) AS wins,
                    COALESCE(SUM(result = 'loss'), 0) AS losses,
                    COALESCE(SUM(result = 'draw'), 0) AS draws
                FROM completed_games
                """
            ).fetchone()

        games = int(row["games"])
        wins = int(row["wins"])
        return {
            "games": games,
            "wins": wins,
            "losses": int(row["losses"]),
            "draws": int(row["draws"]),
            "win_percentage": round((wins / games) * 100, 1) if games else 0.0,
        }
