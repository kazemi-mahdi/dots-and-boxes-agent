from dotsandboxes_ai.engine import DotsAndBoxesState, Move
from dotsandboxes_ai.search import AlphaBetaSearch


def test_search_returns_legal_move():
    state = DotsAndBoxesState(rows=2, cols=2, starting_player=1)
    search = AlphaBetaSearch(max_depth=4)

    move = search.choose_move(state, player=1, time_limit_seconds=0.05)
    assert move is not None
    assert state.is_legal_move(move)


def test_search_prefers_immediate_capture():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    state.apply_move(Move(0, 0, "h"), player=1)
    state.apply_move(Move(0, 0, "v"), player=2)
    state.apply_move(Move(0, 1, "v"), player=1)
    state.current_player = 2

    search = AlphaBetaSearch(max_depth=3)
    move = search.choose_move(state, player=2, time_limit_seconds=0.05)
    assert move == Move(1, 0, "h")


def test_search_respects_zero_time_budget_with_fallback():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    search = AlphaBetaSearch(max_depth=5)

    move = search.choose_move(state, player=1, time_limit_seconds=0.0)
    assert move is not None
    assert state.is_legal_move(move)
