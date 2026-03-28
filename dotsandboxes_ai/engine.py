from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal, Optional


Orientation = Literal["h", "v"]


@dataclass(frozen=True, slots=True)
class Move:
    row: int
    col: int
    orientation: Orientation


@dataclass(frozen=True, slots=True)
class ApplyResult:
    boxes_completed: int
    next_player: int


@dataclass(slots=True)
class _HistoryEntry:
    move: Move
    player: int
    captured_boxes: tuple[tuple[int, int], ...]
    prev_current_player: int


class DotsAndBoxesState:
    """Authoritative Dots and Boxes game state with apply/undo support."""

    def __init__(self, rows: int, cols: int, starting_player: int = 1):
        if rows <= 0 or cols <= 0:
            raise ValueError("rows and cols must both be positive integers")
        if starting_player not in (1, 2):
            raise ValueError("starting_player must be 1 or 2")

        self.rows = rows
        self.cols = cols
        self.current_player = starting_player

        self.h_edges: list[list[int]] = [[0 for _ in range(cols)] for _ in range(rows + 1)]
        self.v_edges: list[list[int]] = [[0 for _ in range(cols + 1)] for _ in range(rows)]
        self.box_owners: list[list[int]] = [[0 for _ in range(cols)] for _ in range(rows)]

        # Index 0 is intentionally unused so scores can be indexed by player id.
        self.scores: list[int] = [0, 0, 0]
        self.remaining_moves = (rows + 1) * cols + rows * (cols + 1)
        self._history: list[_HistoryEntry] = []

    def legal_moves(self) -> list[Move]:
        moves: list[Move] = []
        for r in range(self.rows + 1):
            for c in range(self.cols):
                if self.h_edges[r][c] == 0:
                    moves.append(Move(r, c, "h"))
        for r in range(self.rows):
            for c in range(self.cols + 1):
                if self.v_edges[r][c] == 0:
                    moves.append(Move(r, c, "v"))
        return moves

    def is_terminal(self) -> bool:
        return self.remaining_moves == 0

    def is_legal_move(self, move: Move) -> bool:
        if move.orientation == "h":
            if not (0 <= move.row <= self.rows and 0 <= move.col < self.cols):
                return False
            return self.h_edges[move.row][move.col] == 0
        if move.orientation == "v":
            if not (0 <= move.row < self.rows and 0 <= move.col <= self.cols):
                return False
            return self.v_edges[move.row][move.col] == 0
        return False

    def apply_move(self, move: Move, player: Optional[int] = None) -> ApplyResult:
        if player is None:
            player = self.current_player
        if player not in (1, 2):
            raise ValueError("player must be 1 or 2")
        if not self.is_legal_move(move):
            raise ValueError(f"illegal move: {move}")

        prev_current_player = self.current_player
        if player != self.current_player:
            # Keep synchronization robust when replaying external protocol events.
            self.current_player = player

        if move.orientation == "h":
            self.h_edges[move.row][move.col] = player
        else:
            self.v_edges[move.row][move.col] = player
        self.remaining_moves -= 1

        captured: list[tuple[int, int]] = []
        for br, bc in self._adjacent_boxes(move):
            if self.box_owners[br][bc] == 0 and self.is_box_complete(br, bc):
                self.box_owners[br][bc] = player
                self.scores[player] += 1
                captured.append((br, bc))

        boxes_completed = len(captured)
        next_player = player if boxes_completed > 0 else (3 - player)
        self._history.append(
            _HistoryEntry(
                move=move,
                player=player,
                captured_boxes=tuple(captured),
                prev_current_player=prev_current_player,
            )
        )
        self.current_player = next_player
        return ApplyResult(boxes_completed=boxes_completed, next_player=next_player)

    def undo_move(self) -> None:
        if not self._history:
            raise ValueError("cannot undo: no moves in history")

        entry = self._history.pop()
        move = entry.move

        if move.orientation == "h":
            self.h_edges[move.row][move.col] = 0
        else:
            self.v_edges[move.row][move.col] = 0
        self.remaining_moves += 1

        for br, bc in entry.captured_boxes:
            self.box_owners[br][bc] = 0
            self.scores[entry.player] -= 1

        self.current_player = entry.prev_current_player

    def count_box_sides(self, box_row: int, box_col: int) -> int:
        self._validate_box_index(box_row, box_col)
        count = 0
        if self.h_edges[box_row][box_col] != 0:
            count += 1
        if self.h_edges[box_row + 1][box_col] != 0:
            count += 1
        if self.v_edges[box_row][box_col] != 0:
            count += 1
        if self.v_edges[box_row][box_col + 1] != 0:
            count += 1
        return count

    def is_box_complete(self, box_row: int, box_col: int) -> bool:
        return self.count_box_sides(box_row, box_col) == 4

    def boxes_completed_by(self, move: Move) -> int:
        """How many boxes this legal move would complete without mutating state."""
        if not self.is_legal_move(move):
            return 0

        count = 0
        for br, bc in self._adjacent_boxes(move):
            if self.box_owners[br][bc] != 0:
                continue
            if self._is_box_complete_after_move(br, bc, move):
                count += 1
        return count

    def clone(self) -> DotsAndBoxesState:
        clone = DotsAndBoxesState(self.rows, self.cols, self.current_player)
        clone.h_edges = [row[:] for row in self.h_edges]
        clone.v_edges = [row[:] for row in self.v_edges]
        clone.box_owners = [row[:] for row in self.box_owners]
        clone.scores = self.scores[:]
        clone.remaining_moves = self.remaining_moves
        clone._history = self._history[:]  # shallow copy is sufficient for immutable entries
        return clone

    def _adjacent_boxes(self, move: Move) -> Iterable[tuple[int, int]]:
        if move.orientation == "h":
            if move.row > 0:
                yield (move.row - 1, move.col)
            if move.row < self.rows:
                yield (move.row, move.col)
            return

        if move.col > 0:
            yield (move.row, move.col - 1)
        if move.col < self.cols:
            yield (move.row, move.col)

    def _is_box_complete_after_move(self, box_row: int, box_col: int, move: Move) -> bool:
        return (
            self._edge_filled_after_move("h", box_row, box_col, move)
            and self._edge_filled_after_move("h", box_row + 1, box_col, move)
            and self._edge_filled_after_move("v", box_row, box_col, move)
            and self._edge_filled_after_move("v", box_row, box_col + 1, move)
        )

    def _edge_filled_after_move(self, orientation: Orientation, row: int, col: int, move: Move) -> bool:
        if move.orientation == orientation and move.row == row and move.col == col:
            return True
        if orientation == "h":
            return self.h_edges[row][col] != 0
        return self.v_edges[row][col] != 0

    def _validate_box_index(self, box_row: int, box_col: int) -> None:
        if not (0 <= box_row < self.rows and 0 <= box_col < self.cols):
            raise ValueError(f"invalid box index ({box_row}, {box_col})")
