from __future__ import annotations

from .engine import DotsAndBoxesState


def evaluate_state(state: DotsAndBoxesState, player: int) -> float:
    """Simple, robust evaluation centered on score difference.

    The heavy weight on actual score keeps evaluation grounded in correctness.
    A tiny tactical term rewards/penalizes immediate capture opportunities
    (3-sided unclaimed boxes) based on who is to move.
    """
    opponent = 3 - player
    score_diff = state.scores[player] - state.scores[opponent]

    immediate_boxes = 0
    for r in range(state.rows):
        for c in range(state.cols):
            if state.box_owners[r][c] != 0:
                continue
            if state.count_box_sides(r, c) == 3:
                immediate_boxes += 1

    tactical = immediate_boxes if state.current_player == player else -immediate_boxes
    return float(score_diff * 100.0 + tactical)
