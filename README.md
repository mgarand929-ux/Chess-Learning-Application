# Chess Tutor

A local chess learning game built with Python and Flask. You always play White
against a search-based bot. Hover over a piece to see how it moves, and use the
hints switch to show or hide a recommended move for the current position.

The app is organized in three tiers:

- **Presentation:** Flask routes, HTML templates, and browser-side JavaScript.
- **Business logic:** legal moves, game status, bot search, and hint advice.
- **Data:** a SQLite repository for completed game results and win statistics.

## Run locally

Python 3.10 or newer is required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open <http://127.0.0.1:5000>. To use a non-default database location, set
`CHESS_TUTOR_DATABASE` before launching the app. A `CHESS_TUTOR_SECRET`
environment variable can be set to keep Flask sessions valid across restarts;
otherwise a fresh session key is generated when the app starts.

The bundled bot uses a depth-limited alpha-beta search. Its hint is the strongest
move found by that search, not a guarantee of perfect chess. Completed game
results are stored locally in `instance/chess_tutor.sqlite3`; win percentage is
wins divided by all completed games, including draws.

## Tests

```powershell
python -m pytest
```