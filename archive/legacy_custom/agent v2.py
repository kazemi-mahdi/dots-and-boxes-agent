import asyncio
import copy
from websockets.asyncio.server import serve
import websockets
import json
from typing import List, Tuple, Optional, Dict
from dataclasses import dataclass
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class GameConfig:
    """Store game configuration to avoid global variables"""
    your_name: int = None
    opponent_name: int = None
    time_limit: float = None
    game_id: str = None
    grid: List[int] = None
    last_score: List[int] = None
    current_score: List[int] = None

    def __post_init__(self):
        self.last_score = [0, 0]
        self.current_score = [0, 0]

class GameState:
    def __init__(self, grid: List[int]):
        self.size = grid[0]  # Assuming square grid
        # Initialize game arrays
        self.h_lines = [[0] * self.size for _ in range(self.size + 1)]
        self.v_lines = [[0] * (self.size + 1) for _ in range(self.size)]
        self.boxes = [[0] * self.size for _ in range(self.size)]
        self.score = [0, 0]

    def copy(self) -> 'GameState':
        new_state = GameState([self.size])
        new_state.h_lines = copy.deepcopy(self.h_lines)
        new_state.v_lines = copy.deepcopy(self.v_lines)
        new_state.boxes = copy.deepcopy(self.boxes)
        new_state.score = copy.deepcopy(self.score)
        return new_state

    def evaluate(self, player: int) -> float:
        """
        Evaluation function considering:
        1. Current score difference
        2. Number of potential boxes
        3. Strategic positions
        """
        opponent = 1 if player == 2 else 2
        score_diff = self.score[player-1] - self.score[opponent-1]
        
        # Count almost completed boxes (3 lines filled)
        potential_boxes = self.count_potential_boxes()
        
        # Weight factors
        SCORE_WEIGHT = 1.0
        POTENTIAL_WEIGHT = 0.3
        
        return SCORE_WEIGHT * score_diff - POTENTIAL_WEIGHT * potential_boxes

    def count_potential_boxes(self) -> int:
        """Count boxes that are one line away from completion"""
        count = 0
        for i in range(self.size):
            for j in range(self.size):
                lines_count = self.count_lines_around_box(i, j)
                if lines_count == 3:  # Box that's one line away from completion
                    count += 1
        return count

    def count_lines_around_box(self, x: int, y: int) -> int:
        """Count how many lines are drawn around a box"""
        count = 0
        if self.h_lines[x][y] == 1: count += 1
        if self.h_lines[x+1][y] == 1: count += 1
        if self.v_lines[x][y] == 1: count += 1
        if self.v_lines[x][y+1] == 1: count += 1
        return count

def update_board(game_state: GameState, location: List[int], orientation: str, player: int) -> bool:
    """
    Update the game board with a move and return whether a box was completed
    """
    x, y = location
    completed_box = False
    
    try:
        if orientation == "h":
            if not (0 <= x <= game_state.size and 0 <= y < game_state.size):
                logger.error(f"Invalid h_lines coordinates: {x}, {y}")
                return False
            game_state.h_lines[x][y] = 1
            # Check boxes above and below
            if x > 0 and is_box_complete(game_state, x-1, y):
                game_state.boxes[x-1][y] = player
                game_state.score[player-1] += 1
                completed_box = True
            if x < game_state.size and is_box_complete(game_state, x, y):
                game_state.boxes[x][y] = player
                game_state.score[player-1] += 1
                completed_box = True
        else:  # vertical
            if not (0 <= x < game_state.size and 0 <= y <= game_state.size):
                logger.error(f"Invalid v_lines coordinates: {x}, {y}")
                return False
            game_state.v_lines[x][y] = 1
            # Check boxes left and right
            if y > 0 and is_box_complete(game_state, x, y-1):
                game_state.boxes[x][y-1] = player
                game_state.score[player-1] += 1
                completed_box = True
            if y < game_state.size and is_box_complete(game_state, x, y):
                game_state.boxes[x][y] = player
                game_state.score[player-1] += 1
                completed_box = True
    except IndexError as e:
        logger.error(f"Index error in update_board: {e}")
        return False
    
    return completed_box

def is_box_complete(game_state: GameState, x: int, y: int) -> bool:
    """Check if a box is completed"""
    return (game_state.h_lines[x][y] == 1 and
            game_state.h_lines[x+1][y] == 1 and
            game_state.v_lines[x][y] == 1 and
            game_state.v_lines[x][y+1] == 1)

def get_available_moves(game_state: GameState) -> List[Tuple[List[int], str]]:
    """Get all valid moves"""
    moves = []
    # Horizontal lines
    for i in range(game_state.size + 1):
        for j in range(game_state.size):
            if game_state.h_lines[i][j] == 0:
                moves.append(([i, j], "h"))
    # Vertical lines
    for i in range(game_state.size):
        for j in range(game_state.size + 1):
            if game_state.v_lines[i][j] == 0:
                moves.append(([i, j], "v"))
    return moves

def minimax(game_state: GameState, depth: int, alpha: float, beta: float,
           maximizing: bool, player: int) -> Tuple[float, Optional[Tuple[List[int], str]]]:
    """
    Minimax algorithm with alpha-beta pruning
    Returns (evaluation, best_move)
    """
    if depth == 0 or not get_available_moves(game_state):
        return game_state.evaluate(player), None

    available_moves = get_available_moves(game_state)
    best_move = None

    if maximizing:
        max_eval = float('-inf')
        for move in available_moves:
            new_state = game_state.copy()
            completed = update_board(new_state, move[0], move[1], player)
            # Continue maximizing if box completed
            eval_score, _ = minimax(new_state, depth-1, alpha, beta, completed, player)
            
            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move
            alpha = max(alpha, eval_score)
            if beta <= alpha:
                break
        return max_eval, best_move
    else:
        min_eval = float('inf')
        opponent = 1 if player == 2 else 2
        for move in available_moves:
            new_state = game_state.copy()
            completed = update_board(new_state, move[0], move[1], opponent)
            # Continue minimizing if box completed
            eval_score, _ = minimax(new_state, depth-1, alpha, beta, not completed, player)
            
            if eval_score < min_eval:
                min_eval = eval_score
                best_move = move
            beta = min(beta, eval_score)
            if beta <= alpha:
                break
        return min_eval, best_move

def find_best_move(game_state: GameState, player: int, time_limit: float) -> Tuple[List[int], str]:
    """Find the best move using iterative deepening"""
    depth = 1
    best_move = None
    start_time = asyncio.get_event_loop().time()
    
    try:
        while (asyncio.get_event_loop().time() - start_time) < (time_limit * 0.8):  # Use 80% of time limit
            _, move = minimax(game_state, depth, float('-inf'), float('inf'), True, player)
            if move is not None:
                best_move = move
            depth += 1
    except Exception as e:
        logger.error(f"Error in find_best_move: {e}")
    print(best_move)
    return best_move if best_move else get_available_moves(game_state)[0]

async def game_agent(websocket):
    """Main game agent logic"""
    game_config = GameConfig()
    game_state = None
    
    async for message in websocket:
        print(message)
        try:
            data = json.loads(message)
            
            if data["type"] == "start":
                game_config.your_name = data["player"]
                game_config.opponent_name = 1 if game_config.your_name == 2 else 2
                game_config.time_limit = data["timelimit"]
                game_config.game_id = data["game"]
                game_config.grid = data["grid"]
                
                logger.info(f"Game starting - Player: {game_config.your_name}, "
                          f"Grid: {game_config.grid}, Time: {game_config.time_limit}")
                
                game_state = GameState(game_config.grid)
                
                if game_config.your_name == 1:
                    move = find_best_move(game_state, game_config.your_name, game_config.time_limit)
                    response = {
                        "type": "action",
                        "location": move[0],
                        "orientation": move[1]
                    }
                    await websocket.send(json.dumps(response))

            elif data["type"] == "action":
                game_config.last_score = copy.deepcopy(game_config.current_score)
                game_config.current_score = data["score"]
                
                if data["player"] != game_config.your_name:
                    # Update board with opponent's move
                    update_board(game_state, data["location"], data["orientation"], 
                               game_config.opponent_name)
                    
                    # Make our move
                    move = find_best_move(game_state, game_config.your_name, game_config.time_limit)
                    response = {
                        "type": "action",
                        "location": move[0],
                        "orientation": move[1]
                    }
                    await websocket.send(json.dumps(response))

            elif data["type"] == "end":
                logger.info(f"Game ended. Winner: Player {data['winner']}")
                break

        except Exception as e:
            logger.error(f"Error processing message: {e}")
            break

async def main(host: str = "localhost", port: int = 8088):
    async with serve(game_agent, host, port) as server:
        await server.wait_closed()

if __name__ == "__main__":
    asyncio.run(main())