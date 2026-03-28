import random

import pytest

from dotsandboxes_ai.engine import DotsAndBoxesState, Move


def test_initial_legal_move_count():
    state = DotsAndBoxesState(rows=2, cols=3, starting_player=1)
    # Total edges = (rows + 1) * cols + rows * (cols + 1)
    assert state.remaining_moves == (3 * 3) + (2 * 4)
    assert len(state.legal_moves()) == state.remaining_moves
    assert state.scores == [0, 0, 0]
    assert state.current_player == 1


def test_simple_move_switches_player_when_no_box_completed():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    result = state.apply_move(Move(0, 0, "h"))

    assert result.boxes_completed == 0
    assert state.scores == [0, 0, 0]
    assert state.current_player == 2
    assert state.remaining_moves == 3


def test_completing_box_keeps_turn_and_updates_score():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)

    # Prepare a 3-sided box; final move should complete it.
    state.apply_move(Move(0, 0, "h"))  # p1
    state.apply_move(Move(0, 0, "v"))  # p2
    state.apply_move(Move(0, 1, "v"))  # p1

    assert state.current_player == 2
    result = state.apply_move(Move(1, 0, "h"))  # p2 closes box

    assert result.boxes_completed == 1
    assert state.scores == [0, 0, 1]
    assert state.box_owners[0][0] == 2
    assert state.current_player == 2  # extra turn


def test_single_move_can_complete_two_boxes():
    state = DotsAndBoxesState(rows=1, cols=2, starting_player=1)

    # Build both boxes so the center vertical edge closes both.
    for move in [
        Move(0, 0, "h"),
        Move(1, 0, "h"),
        Move(0, 0, "v"),
        Move(0, 1, "h"),
        Move(1, 1, "h"),
        Move(0, 2, "v"),
    ]:
        state.apply_move(move)

    # Ensure center edge is still open and p1 to move after 6 alternating moves.
    assert state.is_legal_move(Move(0, 1, "v"))
    assert state.current_player == 1
    result = state.apply_move(Move(0, 1, "v"))

    assert result.boxes_completed == 2
    assert state.scores[1] == 2
    assert state.current_player == 1
    assert state.box_owners[0][0] == 1
    assert state.box_owners[0][1] == 1


def test_illegal_move_raises():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    state.apply_move(Move(0, 0, "h"))

    with pytest.raises(ValueError):
        state.apply_move(Move(0, 0, "h"))

    with pytest.raises(ValueError):
        state.apply_move(Move(-1, 0, "h"))

    with pytest.raises(ValueError):
        state.apply_move(Move(0, 0, "x"))


def test_undo_restores_previous_state():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    move = Move(0, 0, "h")
    state.apply_move(move)

    state.undo_move()

    assert state.current_player == 1
    assert state.scores == [0, 0, 0]
    assert state.remaining_moves == 4
    assert state.is_legal_move(move)


def test_undo_reverts_completed_box_and_score():
    state = DotsAndBoxesState(rows=1, cols=1, starting_player=1)
    state.apply_move(Move(0, 0, "h"))
    state.apply_move(Move(0, 0, "v"))
    state.apply_move(Move(0, 1, "v"))
    state.apply_move(Move(1, 0, "h"))  # closes box for p2

    assert state.scores == [0, 0, 1]
    assert state.box_owners[0][0] == 2

    state.undo_move()

    assert state.scores == [0, 0, 0]
    assert state.box_owners[0][0] == 0
    assert state.current_player == 2
    assert state.is_legal_move(Move(1, 0, "h"))


def test_terminal_state_and_score_sum_invariant():
    state = DotsAndBoxesState(rows=2, cols=2, starting_player=1)
    while not state.is_terminal():
        state.apply_move(state.legal_moves()[0])

    assert state.remaining_moves == 0
    assert state.scores[1] + state.scores[2] == 4


def test_apply_undo_random_sequences():
    random.seed(7)
    state = DotsAndBoxesState(rows=2, cols=2, starting_player=1)

    history = []
    for _ in range(20):
        legal = state.legal_moves()
        if not legal:
            break
        move = random.choice(legal)
        state.apply_move(move)
        history.append(move)

    # Undo all moves and verify full reset.
    for _ in range(len(history)):
        state.undo_move()

    assert state.current_player == 1
    assert state.scores == [0, 0, 0]
    assert state.remaining_moves == 12
    assert len(state.legal_moves()) == 12
