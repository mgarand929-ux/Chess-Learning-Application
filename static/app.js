const boardElement = document.querySelector("#chessboard");
const hintToggle = document.querySelector("#hints-toggle");
const highlightToggle = document.querySelector("#highlight-toggle");
const hintMessage = document.querySelector("#hint-message");
const hintNotation = document.querySelector("#hint-notation");
const errorMessage = document.querySelector("#error-message");
const undoButton = document.querySelector("#undo-turn");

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
let audioContext = null;

function showError(message = "") {
  errorMessage.textContent = message;
}

function animateMoves(moves) {
  const bounds = boardElement.getBoundingClientRect();
  const squareWidth = bounds.width / 8;
  const squareHeight = bounds.height / 8;

  moves.forEach((move, index) => {
    if (!move || move.length < 4) return;
    const fromFile = "abcdefgh".indexOf(move[0]);
    const fromRank = Number(move[1]) - 1;
    const toFile = "abcdefgh".indexOf(move[2]);
    const toRank = Number(move[3]) - 1;
    if ([fromFile, fromRank, toFile, toRank].some((value) => value < 0 || value > 7)) return;
    const destination = boardElement.querySelector(`[data-square="${move.slice(2, 4)}"] .piece`);
    if (!destination) return;

    const animate = () => {
      destination.animate(
        [
          {
            transform: `translate(${(fromFile - toFile) * squareWidth}px, ${(toRank - fromRank) * squareHeight}px)`,
          },
          { transform: "translate(0, 0)" },
        ],
        { duration: 280, easing: "ease-out" },
      );
      playMoveSound(index === 0 ? 520 : 390);
    };

    if (index === 0) animate();
    else window.setTimeout(animate, 100);
  });
}

function renderBoard(movesToAnimate = []) {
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
    if (highlightToggle.checked && recommendedMove
      && [recommendedMove.from, recommendedMove.to].includes(square.square)) {
      button.classList.add("recommended");
    }
    button.addEventListener("click", () => selectSquare(square));
    boardElement.append(button);
  });
  if (movesToAnimate.length) animateMoves(movesToAnimate);
}

function renderGame(nextGame, statistics, movesToAnimate = [], canUndo = false) {
  game = nextGame;
  selectedSquare = null;
  undoButton.disabled = !canUndo;
  document.querySelector("#game-message").textContent = game.status.message;
  document.querySelector(".status-dot").classList.toggle("finished", game.status.over);
  renderOpponentLastMove(game.opponent_last_move);
  renderBoard(movesToAnimate);
  if (statistics) renderStatistics(statistics);
}

function renderOpponentLastMove(lastMove) {
  const message = lastMove
    ? `Bot moved ${lastMove.piece} from ${lastMove.from} to ${lastMove.to} (${lastMove.notation}).`
    : "No moves yet.";
  document.querySelector("#opponent-last-move").textContent = message;
}

function playMoveSound(frequency) {
  if (!audioContext) return;
  const oscillator = audioContext.createOscillator();
  const volume = audioContext.createGain();
  const now = audioContext.currentTime;
  oscillator.type = "sine";
  oscillator.frequency.value = frequency;
  volume.gain.setValueAtTime(0.0001, now);
  volume.gain.exponentialRampToValueAtTime(0.12, now + 0.015);
  volume.gain.exponentialRampToValueAtTime(0.0001, now + 0.14);
  oscillator.connect(volume);
  volume.connect(audioContext.destination);
  oscillator.start(now);
  oscillator.stop(now + 0.15);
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
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!audioContext && AudioContextClass) audioContext = new AudioContextClass();
    if (audioContext?.state === "suspended") await audioContext.resume();
  } catch (error) {
    audioContext = null;
    showError(`Move sound is unavailable: ${error.message}`);
  }
  try {
    const data = await postJson("/api/game/move", { from, to });
    recommendedMove = null;
    renderGame(
      data.game,
      data.statistics,
      [data.played_move, data.bot_move],
      data.can_undo,
    );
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
    renderGame(data.game, data.statistics, [], data.can_undo);
    await loadHint();
  } catch (error) {
    showError(error.message);
  }
});

undoButton.addEventListener("click", async () => {
  showError();
  try {
    const data = await postJson("/api/game/undo");
    recommendedMove = null;
    renderGame(data.game, data.statistics, [], data.can_undo);
    await loadHint();
  } catch (error) {
    showError(error.message);
  }
});

hintToggle.addEventListener("change", () => {
  localStorage.setItem("chess-tutor-hints", hintToggle.checked ? "on" : "off");
  loadHint();
});

highlightToggle.addEventListener("change", () => {
  localStorage.setItem("chess-tutor-highlight", highlightToggle.checked ? "on" : "off");
  renderBoard();
});

if (localStorage.getItem("chess-tutor-hints") === "off") {
  hintToggle.checked = false;
}
if (localStorage.getItem("chess-tutor-highlight") === "off") {
  highlightToggle.checked = false;
}

renderBoard();
renderOpponentLastMove(game.opponent_last_move);
loadHint();
