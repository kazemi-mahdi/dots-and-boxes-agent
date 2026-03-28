import asyncio
import copy
from websockets.asyncio.server import serve
import websockets
import json
from typing import List, Tuple, Optional

# GLOBAL VARIABLES
YOUR_NAME = None
OPPONENT_NAME = None
TIME_LIMIT = None
GAME = None
GRID = None
LAST_SCORE = [0, 0]
SCORE = [0, 0]

class GameState:
    def __init__(self, grid):
        # grid comes as [rows, cols], e.g., [5, 5]
        if isinstance(grid, list):
            self.size = grid[0]  # assuming square grid (rows = cols)
        else:
            self.size = grid
            
        # Initialize game board arrays
        self.h_lines = [[0] * self.size for _ in range(self.size + 1)]
        self.v_lines = [[0] * (self.size + 1) for _ in range(self.size)]
        self.boxes = [[0] * self.size for _ in range(self.size)]
        self.score = [0, 0]

    def copy(self):
        new_state = GameState(self.size)
        new_state.h_lines = copy.deepcopy(self.h_lines)
        new_state.v_lines = copy.deepcopy(self.v_lines)
        new_state.boxes = copy.deepcopy(self.boxes)
        new_state.score = copy.deepcopy(self.score)
        return new_state

async def echo(websocket):
    global YOUR_NAME, OPPONENT_NAME, TIME_LIMIT, GAME, GRID, LAST_SCORE, SCORE
    game_state = None
    
    async for message in websocket:
        input_data = jsonify(message)

        if input_data["type"] == "start":
            YOUR_NAME = input_data["player"]
            OPPONENT_NAME = 1 if YOUR_NAME == 2 else 2
            TIME_LIMIT = input_data["timelimit"]
            GAME = input_data["game"]
            GRID = input_data["grid"]  # This will be like [5, 5]
            
            # Debug information
            print(f"Game starting:")
            print(f"I am player: {YOUR_NAME}")
            print(f"Grid size: {GRID}")
            print(f"Time limit: {TIME_LIMIT}")
            
            game_state = GameState(GRID)

            if YOUR_NAME == 1:
                location, orientation = find_move()
                response = {
                    "type": "action",
                    "location": location,
                    "orientation": orientation
                }
                await websocket.send(json.dumps(response))


def jsonify(string) -> dict:
    return json.loads(string)

def updateboard(game_state: GameState, location: List[int], orientation: str) -> bool:
    x, y = location
    completed_box = False
    
    # Validate coordinates
    if orientation == "h":
        if not (0 <= x <= game_state.size and 0 <= y < game_state.size):
            print(f"Invalid h_lines coordinates: x={x}, y={y}, size={game_state.size}")
            return False
        game_state.h_lines[x][y] = 1
        # Check if boxes are completed above and below
        if x > 0 and is_box_complete(game_state, x-1, y):
            game_state.boxes[x-1][y] = YOUR_NAME
            game_state.score[YOUR_NAME-1] += 1
            completed_box = True
        if x < game_state.size and is_box_complete(game_state, x, y):
            game_state.boxes[x][y] = YOUR_NAME
            game_state.score[YOUR_NAME-1] += 1
            completed_box = True
    else:  # vertical
        if not (0 <= x < game_state.size and 0 <= y <= game_state.size):
            print(f"Invalid v_lines coordinates: x={x}, y={y}, size={game_state.size}")
            return False
        game_state.v_lines[x][y] = 1
        # Check if boxes are completed left and right
        if y > 0 and is_box_complete(game_state, x, y-1):
            game_state.boxes[x][y-1] = YOUR_NAME
            game_state.score[YOUR_NAME-1] += 1
            completed_box = True
        if y < game_state.size and is_box_complete(game_state, x, y):
            game_state.boxes[x][y] = YOUR_NAME
            game_state.score[YOUR_NAME-1] += 1
            completed_box = True
    
    return completed_box

def is_box_complete(game_state: GameState, x: int, y: int) -> bool:
    return (game_state.h_lines[x][y] == 1 and
            game_state.h_lines[x+1][y] == 1 and
            game_state.v_lines[x][y] == 1 and
            game_state.v_lines[x][y+1] == 1)

def get_available_moves(game_state: GameState) -> List[Tuple[List[int], str]]:
    moves = []
    # Check horizontal lines
    for i in range(game_state.size + 1):
        for j in range(game_state.size):
            if game_state.h_lines[i][j] == 0:
                moves.append(([i, j], "h"))
    # Check vertical lines
    for i in range(game_state.size):
        for j in range(game_state.size + 1):
            if game_state.v_lines[i][j] == 0:
                moves.append(([i, j], "v"))
    return moves

def minimax(game_state: GameState, depth: int, maximizing: bool, alpha: float, beta: float) -> Tuple[float, Optional[Tuple[List[int], str]]]:
    if depth == 0 or not get_available_moves(game_state):
        return game_state.score[YOUR_NAME-1] - game_state.score[OPPONENT_NAME-1], None

    available_moves = get_available_moves(game_state)
    best_move = None

    if maximizing:
        max_eval = float('-inf')
        for move in available_moves:
            new_state = game_state.copy()
            completed = updateboard(new_state, move[0], move[1])
            eval_score, _ = minimax(new_state, depth-1, completed, alpha, beta)
            
            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move
            alpha = max(alpha, eval_score)
            if beta <= alpha:
                break
        return max_eval, best_move
    else:
        min_eval = float('inf')
        for move in available_moves:
            new_state = game_state.copy()
            completed = updateboard(new_state, move[0], move[1])
            eval_score, _ = minimax(new_state, depth-1, not completed, alpha, beta)
            
            if eval_score < min_eval:
                min_eval = eval_score
                best_move = move
            beta = min(beta, eval_score)
            if beta <= alpha:
                break
        return min_eval, best_move

def find_move() -> Tuple[List[int], str]:
    game_state = GameState(GRID)
    _, best_move = minimax(game_state, 3, True, float('-inf'), float('inf'))
    return best_move

async def echo(websocket):
    global YOUR_NAME, OPPONENT_NAME, TIME_LIMIT, GAME, GRID, LAST_SCORE, SCORE
    game_state = None
    
    async for message in websocket:
        input_data = jsonify(message)

        if input_data["type"] == "start":
            YOUR_NAME = input_data["player"]
            OPPONENT_NAME = 1 if YOUR_NAME == 2 else 2
            TIME_LIMIT = input_data["timelimit"]
            GAME = input_data["game"]
            GRID = input_data["grid"]
            game_state = GameState(GRID)

            if YOUR_NAME == 1:
                location, orientation = find_move()
                response = {
                    "type": "action",
                    "location": location,
                    "orientation": orientation
                }
                await websocket.send(json.dumps(response))

        elif input_data["type"] == "action":
            LAST_SCORE = copy.deepcopy(SCORE)
            SCORE = input_data["score"]

            location = input_data["location"]
            orientation = input_data["orientation"]
            
            if input_data["player"] != YOUR_NAME:
                updateboard(game_state, location, orientation)
                location, orientation = find_move()
                response = {
                    "type": "action",
                    "location": location,
                    "orientation": orientation
                }
                await websocket.send(json.dumps(response))

        elif input_data["type"] == "end":
            print(f"Game ended. Winner: Player {input_data['winner']}")
            break

async def main(host="localhost", port=8088):
    async with serve(echo, host, port) as server:
        await server.wait_closed()

if __name__ == "__main__":
    asyncio.run(main())