from __future__ import annotations

import random
from dataclasses import dataclass
from math import inf

import chess


class IllegalMove(ValueError):
    """Raised when a submitted move is invalid for the current position."""


@dataclass(frozen=True)
class MoveHint:
    piece: str
    from_square: str
    to_square: str
    notation: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {
            "piece": self.piece,
            "from": self.from_square,
            "to": self.to_square,
            "notation": self.notation,
            "message": self.message,
        }


class ChessSearch:
    """A small alpha-beta negamax search used by both the bot and tutor hints."""
# could understand this dictionary better
    _PIECE_VALUES = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 335,
        chess.ROOK: 500,
        chess.QUEEN: 900,
        chess.KING: 20_000,
    }
    _MATE_SCORE = 100_000

    def __init__(self, depth: int = 3):
        self.depth = depth
# def best_move gets all the legal moves from python-chess so only the valid moves are considered. It tries each move with board.push(move), temporarily changing the board state, and the negamax searches the resulting position. The board.pop()  restores the board to its original state after.
    def best_move(self, board: chess.Board) -> chess.Move | None:
        legal_moves = list(board.legal_moves)
        if not legal_moves:
            return None

        best_score = -inf
        scored_moves = []
        for move in self._ordered_moves(board, legal_moves):
            board.push(move)
            score = -self._negamax(board, self.depth - 1, -inf, inf, 1)
            board.pop()
            best_score = max(best_score, score)
            scored_moves.append((move, score))

        opening_reply = (
            board.turn == chess.BLACK
            and board.fullmove_number == 1
            and len(board.move_stack) == 1
        )
        tolerance = 20 if opening_reply else 0
        candidates = [
            move for move, score in scored_moves if score >= best_score - tolerance
        ]
        return random.choice(candidates)

    def _negamax(
        self, board: chess.Board, depth: int, alpha: float, beta: float, ply: int
    ) -> float:
        if board.is_checkmate():
            return -self._MATE_SCORE + ply
        if board.is_game_over(claim_draw=True):
            return 0
        if depth <= 0:
            white_score = self._evaluate_white(board)
            return white_score if board.turn == chess.WHITE else -white_score

        best_score = -inf
        for move in self._ordered_moves(board, list(board.legal_moves)):
            board.push(move)
            score = -self._negamax(board, depth - 1, -beta, -alpha, ply + 1)
            board.pop()
            best_score = max(best_score, score)
            alpha = max(alpha, score)
            if alpha >= beta:
                break
        return best_score

    def _evaluate_white(self, board: chess.Board) -> int:
        score = 0
        for square, piece in board.piece_map().items():
            file_index = chess.square_file(square)
            rank_index = chess.square_rank(square)
            forward_rank = rank_index if piece.color == chess.WHITE else 7 - rank_index
            center_bonus = 7 - int(
                abs(3.5 - file_index) + abs(3.5 - rank_index)
            )
            value = self._PIECE_VALUES[piece.piece_type]
            if piece.piece_type == chess.PAWN:
                value += forward_rank * 7
            elif piece.piece_type == chess.KNIGHT:
                value += center_bonus * 8
            elif piece.piece_type == chess.BISHOP:
                value += center_bonus * 4
            elif piece.piece_type == chess.QUEEN:
                value += center_bonus * 2
            score += value if piece.color == chess.WHITE else -value
        return score

    def _ordered_moves(
        self, board: chess.Board, moves: list[chess.Move]
    ) -> list[chess.Move]:
        def priority(move: chess.Move) -> int:
            score = 0
            if board.is_capture(move):
                captured = (
                    chess.PAWN
                    if board.is_en_passant(move)
                    else board.piece_type_at(move.to_square)
                )
                attacker = board.piece_type_at(move.from_square)
                score += 10 * self._PIECE_VALUES[captured or chess.PAWN]
                score -= self._PIECE_VALUES[attacker or chess.PAWN]
            if move.promotion:
                score += self._PIECE_VALUES[move.promotion]
            return score

        return sorted(moves, key=priority, reverse=True)


class ChessGameService:
    """Owns chess rules, move validation, bot turns, and hint advice."""

    def __init__(self, search: ChessSearch | None = None):
        self.search = search or ChessSearch()

    def get_state(self, moves: list[str]) -> dict:
        board = self._board_from_history(moves)
        status = self._status(board)
        squares = []
        for rank in range(7, -1, -1):
            for file_index in range(8):
                square = chess.square(file_index, rank)
                piece = board.piece_at(square)
                squares.append(
                    {
                        "square": chess.square_name(square),
                        "piece": piece.symbol() if piece else None,
                        "symbol": piece.unicode_symbol() if piece else None,
                        "color": (
                            "white" if piece.color == chess.WHITE else "black"
                        )
                        if piece
                        else None,
                    }
                )

        legal_moves = []
        if not status["over"] and board.turn == chess.WHITE:
            legal_moves = [
                {
                    "from": chess.square_name(move.from_square),
                    "to": chess.square_name(move.to_square),
                    "uci": move.uci(),
                }
                for move in board.legal_moves
            ]

        opponent_last_move = None
        last_opponent_move_index = len(moves) - (1 if len(moves) % 2 == 0 else 2)
        if last_opponent_move_index >= 1:
            previous_moves = moves[:last_opponent_move_index]
            previous_board = self._board_from_history(previous_moves)
            last_move = chess.Move.from_uci(moves[last_opponent_move_index])
            moved_piece = previous_board.piece_at(last_move.from_square)
            if moved_piece is not None:
                opponent_last_move = {
                    "piece": chess.piece_name(moved_piece.piece_type),
                    "from": chess.square_name(last_move.from_square),
                    "to": chess.square_name(last_move.to_square),
                    "notation": previous_board.san(last_move),
                }

        return {
            "squares": squares,
            "legal_moves": legal_moves,
            "turn": "white" if board.turn == chess.WHITE else "black",
            "in_check": board.is_check(),
            "status": status,
            "opponent_last_move": opponent_last_move,
        }

#Partly created by me. play_turn applies the player's move to the board and checks if the game is over. The parameter explain the move history, the to and from squares and the promotion piece. The board_from_history recreates the chess position. updated_moves creates a new history list, and pushes the move onto the board. The original moves list isn’t changed. search.best_move(board) selects the bot’s move. That move is added to the new history too.
    def play_turn(
        self,
        moves: list[str],
        from_square: object,
        to_square: object,
        promotion: object = None,
    ) -> tuple[list[str], str | None]:
        board = self._board_from_history(moves)
        if board.is_game_over(claim_draw=True):
            raise IllegalMove("This game has ended. Start a new game to continue.")
        if not isinstance(from_square, str) or not isinstance(to_square, str):
            raise IllegalMove("Choose a piece and a destination square.")
        if not isinstance(promotion, (str, type(None))):
            raise IllegalMove("Invalid promotion piece.")

        uci = from_square + to_square
        if promotion:
            promotion_piece = promotion.lower()
            promotion_symbols = {
                "q": chess.QUEEN,
                "r": chess.ROOK,
                "b": chess.BISHOP,
                "n": chess.KNIGHT,
            }
            if promotion_piece not in promotion_symbols:
                raise IllegalMove("Promotion must be to a queen, rook, bishop, or knight.")
            uci += promotion_piece
        else:
            try:
                source = chess.parse_square(from_square)
                destination = chess.parse_square(to_square)
            except ValueError as error:
                raise IllegalMove("That move uses an invalid square.") from error
            piece = board.piece_at(source)
            if (
                piece
                and piece.piece_type == chess.PAWN
                and chess.square_rank(destination) in (0, 7)
            ):
                uci += "q"

        try:
            move = chess.Move.from_uci(uci)
        except ValueError as error:
            raise IllegalMove("That move uses an invalid square.") from error
        if move not in board.legal_moves:
            raise IllegalMove("That is not a legal move. Try one of the highlighted squares.")

        updated_moves = [*moves, move.uci()]
        board.push(move)
        bot_move = None
        if not board.is_game_over(claim_draw=True):
            response = self.search.best_move(board)
            if response is not None:
                bot_move = response.uci()
                board.push(response)
                updated_moves.append(bot_move)
        return updated_moves, bot_move

    def get_hint(self, moves: list[str]) -> dict[str, str] | None:
        board = self._board_from_history(moves)
        if board.is_game_over(claim_draw=True) or board.turn != chess.WHITE:
            return None
        move = self.search.best_move(board)
        if move is None:
            return None

        piece = board.piece_at(move.from_square)
        if piece is None:
            return None
        piece_name = chess.piece_name(piece.piece_type) #created by me
        source = chess.square_name(move.from_square)
        destination = chess.square_name(move.to_square)
        notation = board.san(move)

        if move.promotion:
            reason = f"It promotes to a {chess.piece_name(move.promotion)}."
        elif board.is_capture(move):
            captured = board.piece_at(move.to_square)
            captured_name = (
                chess.piece_name(captured.piece_type)
                if captured
                else "pawn"
            )
            reason = f"It captures the opponent's {captured_name}."
        elif board.gives_check(move):
            reason = "It puts the opponent's king in check."
        else:
            reason = self._explain_quiet_move(board, move, piece_name)

        return MoveHint(
            piece=piece_name,
            from_square=source,
            to_square=destination,
            notation=notation,
            message=f"Try your {piece_name} on {source} to {destination}. {reason}",
        ).as_dict()

    @staticmethod
    def _explain_quiet_move(
        board: chess.Board, move: chess.Move, piece_name: str
    ) -> str:
        if board.is_castling(move):
            return "Castling moves your king toward safety and brings a rook into play."

        source = move.from_square
        destination = move.to_square
        file_index = chess.square_file(destination)
        rank_index = chess.square_rank(destination)
        is_center_square = file_index in (3, 4) and rank_index in (3, 4)
        if is_center_square:
            return "Moving into the center helps your piece influence more of the board."

        if (
            piece_name in {"knight", "bishop"}
            and chess.square_rank(source)
            == (0 if board.turn == chess.WHITE else 7)
        ):
            return f"It develops your {piece_name}, bringing a back-rank piece into play."

        return (
            f"It repositions your {piece_name} to influence different squares "
            "and improve your control of the board."
        )

    @staticmethod
    def _board_from_history(moves: list[str]) -> chess.Board:
        if not isinstance(moves, list):
            raise ValueError("Move history must be a list.")
        board = chess.Board()
        for uci in moves:
            try:
                move = chess.Move.from_uci(uci)
            except (TypeError, ValueError) as error:
                raise ValueError("Move history contains an invalid move.") from error
            if board.is_game_over(claim_draw=True) or move not in board.legal_moves:
                raise ValueError("Move history contains an illegal move.")
            board.push(move)
        return board

    @staticmethod
    def _status(board: chess.Board) -> dict[str, str | bool | None]:
        if not board.is_game_over(claim_draw=True):
            message = "Your king is in check." if board.is_check() else "Your move."
            return {"over": False, "result": None, "message": message}

        outcome = board.outcome(claim_draw=True)
        if outcome is None or outcome.winner is None:
            if board.is_stalemate():
                message = "Draw by stalemate."
            elif board.is_insufficient_material():
                message = "Draw: neither side has enough material to checkmate."
            else:
                message = "The game is a draw."
            return {"over": True, "result": "draw", "message": message}
        if outcome.winner == chess.WHITE:
            return {"over": True, "result": "win", "message": "You win!"}
        return {"over": True, "result": "loss", "message": "The bot wins this game."}

    def undo_turn(self, moves: list[str]) -> list[str]: #started the undo function myself
        board = self._board_from_history(moves)
        if board.is_game_over(claim_draw=True):
            raise IllegalMove("Start a new game to continue.")
        if len(moves) < 2 or len(moves) % 2 != 0:
            raise IllegalMove("There is no completed turn to undo.")
        if board.turn != chess.WHITE:
            raise IllegalMove("Wait for the bot to finish its turn before undoing.")
        return moves[:-2]
