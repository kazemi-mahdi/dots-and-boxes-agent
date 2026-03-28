from __future__ import annotations

from .engine import DotsAndBoxesState, Move
from .search import AlphaBetaSearch


class CompetitiveDotsAndBoxesAgent:
    """Game-playing core separated from websocket transport."""

    def __init__(self, player: int, nb_rows: int, nb_cols: int, timelimit: float):
        self.players = {player}
        self.timelimit = timelimit
        self.ended = False
        self.state = DotsAndBoxesState(rows=nb_rows, cols=nb_cols, starting_player=1)
        self.search = AlphaBetaSearch()

    def add_player(self, player: int) -> None:
        self.players.add(player)

    def register_action(self, row: int, col: int, orientation: str, player: int) -> None:
        self.state.apply_move(Move(row=row, col=col, orientation=orientation), player=player)

    def next_action(self) -> tuple[int, int, str] | None:
        if self.state.is_terminal():
            return None

        mover = self.state.current_player
        if mover not in self.players and len(self.players) == 1:
            # Defensive fallback when protocol messages arrive out of expected order.
            mover = next(iter(self.players))

        # Keep a tiny margin below timelimit for serialization/transport overhead.
        budget = max(0.0, self.timelimit - 0.01)
        move = self.search.choose_move(self.state, player=mover, time_limit_seconds=budget)
        if move is None:
            return None
        return move.row, move.col, move.orientation

    def end_game(self) -> None:
        self.ended = True
