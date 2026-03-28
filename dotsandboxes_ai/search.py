from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Callable, Optional

from .engine import DotsAndBoxesState, Move
from .evaluator import evaluate_state


class SearchTimeout(Exception):
    pass


@dataclass(slots=True)
class SearchStats:
    depth_reached: int = 0
    nodes_searched: int = 0


class AlphaBetaSearch:
    """Iterative-deepening alpha-beta with hard deadline checks."""

    def __init__(
        self,
        evaluator: Callable[[DotsAndBoxesState, int], float] = evaluate_state,
        max_depth: int = 60,
    ):
        self.evaluator = evaluator
        self.max_depth = max_depth
        self._deadline = 0.0
        self._root_player = 1
        self.stats = SearchStats()

    def choose_move(
        self,
        state: DotsAndBoxesState,
        player: int,
        time_limit_seconds: float,
    ) -> Optional[Move]:
        legal = state.legal_moves()
        if not legal:
            return None

        self._root_player = player
        self._deadline = perf_counter() + max(0.0, time_limit_seconds)
        self.stats = SearchStats()

        fallback = self._order_moves(state, legal)[0]
        best_move = fallback

        depth = 1
        while depth <= self.max_depth:
            if perf_counter() >= self._deadline:
                break
            try:
                score, move = self._alphabeta(state, depth, float("-inf"), float("inf"))
            except SearchTimeout:
                break
            if move is not None:
                best_move = move
            self.stats.depth_reached = depth
            depth += 1

        return best_move

    def _alphabeta(
        self,
        state: DotsAndBoxesState,
        depth: int,
        alpha: float,
        beta: float,
    ) -> tuple[float, Optional[Move]]:
        self._check_timeout()
        self.stats.nodes_searched += 1

        if depth == 0 or state.is_terminal():
            return self.evaluator(state, self._root_player), None

        legal = state.legal_moves()
        if not legal:
            return self.evaluator(state, self._root_player), None

        maximizing = state.current_player == self._root_player
        ordered_moves = self._order_moves(state, legal)
        best_move: Optional[Move] = None

        if maximizing:
            best_value = float("-inf")
            for move in ordered_moves:
                self._check_timeout()
                state.apply_move(move)
                try:
                    value, _ = self._alphabeta(state, depth - 1, alpha, beta)
                finally:
                    state.undo_move()

                if value > best_value:
                    best_value = value
                    best_move = move
                alpha = max(alpha, best_value)
                if alpha >= beta:
                    break
            return best_value, best_move

        best_value = float("inf")
        for move in ordered_moves:
            self._check_timeout()
            state.apply_move(move)
            try:
                value, _ = self._alphabeta(state, depth - 1, alpha, beta)
            finally:
                state.undo_move()

            if value < best_value:
                best_value = value
                best_move = move
            beta = min(beta, best_value)
            if alpha >= beta:
                break
        return best_value, best_move

    def _order_moves(self, state: DotsAndBoxesState, moves: list[Move]) -> list[Move]:
        # Strong deterministic default: prefer immediate captures first.
        return sorted(
            moves,
            key=lambda m: (
                -state.boxes_completed_by(m),
                m.row,
                m.col,
                m.orientation,
            ),
        )

    def _check_timeout(self) -> None:
        if perf_counter() >= self._deadline:
            raise SearchTimeout
