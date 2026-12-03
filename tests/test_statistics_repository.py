import pytest

from chess_tutor.data.statistics_repository import StatisticsRepository


def test_statistics_count_draws_in_win_percentage(tmp_path):
    repository = StatisticsRepository(tmp_path / "stats.sqlite3")
    repository.record_game("game-1", "win")
    repository.record_game("game-2", "draw")
    repository.record_game("game-3", "loss")

    assert repository.get_statistics() == {
        "games": 3,
        "wins": 1,
        "losses": 1,
        "draws": 1,
        "win_percentage": 33.3,
    }


def test_recording_a_game_twice_does_not_double_count(tmp_path):
    repository = StatisticsRepository(tmp_path / "stats.sqlite3")
    repository.record_game("same-game", "win")
    repository.record_game("same-game", "win")

    assert repository.get_statistics()["games"] == 1


def test_unknown_game_result_is_rejected(tmp_path):
    repository = StatisticsRepository(tmp_path / "stats.sqlite3")

    with pytest.raises(ValueError, match="Unknown game result"):
        repository.record_game("game-1", "victory")


def test_empty_statistics_are_zeroed(tmp_path):
    repository = StatisticsRepository(tmp_path / "stats.sqlite3")

    assert repository.get_statistics()["win_percentage"] == 0.0
