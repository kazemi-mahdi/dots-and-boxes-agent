from dotsandboxes_ai.engine import Move
from dotsandboxes_ai.strategy import CompetitiveDotsAndBoxesAgent


def test_strategy_next_action_is_legal_from_initial_state():
    agent = CompetitiveDotsAndBoxesAgent(player=1, nb_rows=2, nb_cols=2, timelimit=0.05)
    action = agent.next_action()
    assert action is not None
    row, col, orientation = action
    assert agent.state.is_legal_move(Move(row, col, orientation))


def test_strategy_register_action_updates_state():
    agent = CompetitiveDotsAndBoxesAgent(player=2, nb_rows=1, nb_cols=1, timelimit=0.05)
    agent.register_action(0, 0, "h", 1)
    assert agent.state.h_edges[0][0] == 1
