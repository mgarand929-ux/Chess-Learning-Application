const boardElement = document.querySelector("#chessboard");
const hintToggle = document.querySelector("#hints-toggle");
const hintMessage = document.querySelector("#hint-message");
const hintNotation = document.querySelector("#hint-notation");
const errorMessage = document.querySelector("#error-message");

const movementDescriptions = {
  p: "Pawn: moves forward one square (or two from its starting square) and captures diagonally.",
  n: "Knight: jumps in an L shape—two squares one way and one square sideways.",
  b: "Bishop: slides any number of squares diagonally.",
  r: "Rook: slides any number of squares horizontally or vertically.",
  q: "Queen: slides any number of squares horizontally, vertically, or diagonally.",
  k: "King: moves one square in any direction; it can also castle in special circumstances.",
};
const pieceNames = {
  p: "pawn",
  n: "knight",
  b: "bishop",
  r: "rook",
  q: "queen",
  k: "king",
};

let game = JSON.parse(document.querySelector("#initial-game").textContent);
let selectedSquare = null;
let recommendedMove = null;

function showError(message = "") {
  errorMessage.textContent = message;
}

function renderBoard() {
  const legalFromSelection = selectedSquare
    ? game.legal_moves.filter((move) => move.from === selectedSquare)
    : [];
  boardElement.replaceChildren();

  game.squares.forEach((square, index) => {
    const rank = 7 - Math.floor(index / 8);
    const file = index % 8;
    const button = document.createElement("button");
    button.type = "button";
    button.className = `square ${(rank + file) % 2 === 0 ? "light" : "dark"}`;
    button.dataset.square = square.square;
    button.setAttribute("role", "gridcell");

    if (square.piece) {
      const pieceType = square.piece.toLowerCase();
      const colorName = square.color === "white" ? "White" : "Black";
      button.dataset.tip = `${colorName} ${pieceNames[pieceType]}: ${movementDescriptions[pieceType]}`;
      button.setAttribute("aria-label", `${colorName} ${pieceNames[pieceType]} on ${square.square}. ${movementDescriptions[pieceType]}`);
      const piece = document.createElement("span");
      piece.className = `piece ${square.color}`;
      piece.textContent = square.symbol;
      piece.setAttribute("aria-hidden", "true");
      button.append(piece);
    } else {
      button.dataset.tip = "";
      button.setAttribute("aria-label", square.square);
    }

    if (square.square === selectedSquare) button.classList.add("selected");
    if (legalFromSelection.some((move) => move.to === square.square)) {
      button.classList.add("legal-target");
    }
    if (recommendedMove && [recommendedMove.from, recommendedMove.to].includes(square.square)) {
      button.classList.add("recommended");
    }
    button.addEventListener("click", () => selectSquare(square));
    boardElement.append(button);
  });
}

function renderGame(nextGame, statistics) {
  game = nextGame;
  selectedSquare = null;
  document.querySelector("#game-message").textContent = game.status.message;
  document.querySelector(".status-dot").classList.toggle("finished", game.status.over);
  renderBoard();
  if (statistics) renderStatistics(statistics);
}

function renderStatistics(stats) {
  document.querySelector("#win-percentage").textContent = `${stats.win_percentage}%`;
  document.querySelector("#games-count").textContent = stats.games;
  document.querySelector("#wins-count").textContent = stats.wins;
  document.querySelector("#losses-count").textContent = stats.losses;
  document.querySelector("#draws-count").textContent = stats.draws;
}

async function postJson(url, payload = {}) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "The request could not be completed.");
  return data;
}

function selectSquare(square) {
  showError();
  if (game.status.over || game.turn !== "white") return;
  if (selectedSquare && game.legal_moves.some((move) => move.from === selectedSquare && move.to === square.square)) {
    submitMove(selectedSquare, square.square);
    return;
  }
  if (square.piece && square.piece === square.piece.toUpperCase()) {
    selectedSquare = square.square;
  } else {
    selectedSquare = null;
  }
  renderBoard();
}

async function submitMove(from, to) {
  showError();
  try {
    const data = await postJson("/api/game/move", { from, to });
    recommendedMove = null;
    renderGame(data.game, data.statistics);
    await loadHint();
  } catch (error) {
    showError(error.message);
  }
}

async function loadHint() {
  recommendedMove = null;
  if (!hintToggle.checked || game.status.over) {
    hintMessage.textContent = hintToggle.checked ? "The game is over." : "Hints are turned off.";
    hintNotation.textContent = "";
    renderBoard();
    return;
  }
  hintMessage.textContent = "Looking for a helpful move...";
  hintNotation.textContent = "";
  try {
    const response = await fetch("/api/game/hint", { method: "POST" });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Could not load a hint.");
    if (data.hint) {
      recommendedMove = data.hint;
      hintMessage.textContent = data.hint.message;
      hintNotation.textContent = `Suggested move: ${data.hint.notation}`;
    } else {
      hintMessage.textContent = "No move is available in this position.";
    }
    renderBoard();
  } catch (error) {
    hintMessage.textContent = "Hints are temporarily unavailable.";
    showError(error.message);
  }
}

document.querySelector("#new-game").addEventListener("click", async () => {
  showError();
  try {
    const data = await postJson("/api/game/new");
    recommendedMove = null;
    renderGame(data.game, data.statistics);
    await loadHint();
  } catch (error) {
    showError(error.message);
  }
});

hintToggle.addEventListener("change", () => {
  localStorage.setItem("chess-tutor-hints", hintToggle.checked ? "on" : "off");
  loadHint();
});

if (localStorage.getItem("chess-tutor-hints") === "off") {
  hintToggle.checked = false;
}

renderBoard();
loadHint();
