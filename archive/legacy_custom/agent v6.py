#!/usr/bin/env python3
# encoding: utf-8

import sys
import argparse
import logging
import asyncio
import websockets
import json
from collections import defaultdict
import random


logger = logging.getLogger(__name__)
games = {}
agentclass = None


class DotsAndBoxesAgent:
    def __init__(self, player, nb_rows, nb_cols, timelimit):
        """Create Dots and Boxes agent.

        :param player: Player number, 1 or 2
        :param nb_rows: Rows in grid
        :param nb_cols: Columns in grid
        :param timelimit: Maximum time allowed to send a next action.
        """
        self.players = {player}  # Initialize as a set for multiple players
        self.timelimit = timelimit
        self.ended = False
        self.nb_rows = nb_rows
        self.nb_cols = nb_cols
        rows = []
        for ri in range(nb_rows + 1):
            columns = []
            for ci in range(nb_cols + 1):
                columns.append({"v": 0, "h": 0})
            rows.append(columns)
        self.cells = rows
        self.position_memory = {}  # Store successful board positions
        self.move_history = []    # Track game moves
        self.pattern_scores = {}  # Store pattern evaluations
        self.chain_memory = {} 

    def add_player(self, player):
        """Use the same agent for multiple players."""
        self.players.add(player)

    def get_current_player(self):
        """Get the current player number."""
        return next(iter(self.players))  # Get first player from set

    def register_action(self, row, column, orientation, player):
        """Register action played in game.

        :param row:
        :param columns:
        :param orientation: "v" or "h"
        :param player: 1 or 2
        """
        self.cells[row][column][orientation] = player


    def store_position(self, board_state, move, score):
        """Store successful board positions and their corresponding moves"""
        # Convert board state to a hashable format
        state_key = self.board_to_key(board_state)
        if score > 0:  # Only store positive outcomes
            self.position_memory[state_key] = (move, score)
            
    def board_to_key(self, board_state=None):
        """Convert board state to a hashable key"""
        # If no board_state is provided, use self.cells
        cells_to_use = board_state if board_state is not None else self.cells
        
        key = []
        for row in cells_to_use:
            for cell in row:
                key.append((cell['v'], cell['h']))
        return tuple(key)
        
    def learn_from_game(self):
        """Analyze the game after it ends to learn patterns"""
        for i, (state, move, score) in enumerate(self.move_history):
            # Learn from successful sequences
            if score > 0:
                # Store the pattern that led to success
                pattern = self.extract_pattern(state, move)
                current_score = self.pattern_scores.get(pattern, 0)
                self.pattern_scores[pattern] = current_score + score
                
                # Learn successful chain formations
                if self.is_part_of_chain(*move):
                    chain_pattern = self.extract_chain_pattern(state, move)
                    self.chain_memory[chain_pattern] = self.chain_memory.get(chain_pattern, 0) + 1

    def extract_pattern(self, state, move):
        """Extract a local pattern around the move"""
        row, col, orientation = move
        pattern = []
        # Get 3x3 grid around the move
        for r in range(max(0, row-1), min(self.nb_rows, row+2)):
            for c in range(max(0, col-1), min(self.nb_cols, col+2)):
                if 0 <= r < len(self.cells) and 0 <= c < len(self.cells[0]):
                    pattern.append((self.cells[r][c]['v'], self.cells[r][c]['h']))
        return tuple(pattern)

    def count_boxes(self, row, col):
        """Count completed boxes after a move with improved validation"""
        if not (0 <= row < self.nb_rows + 1 and 0 <= col < self.nb_cols + 1):
            return 0
            
        boxes = 0
        
        # Check if vertical line
        if col < self.nb_cols:
            # Check box to the left
            if (col > 0 and row < self.nb_rows and  # Ensure indices are valid
                self.cells[row][col-1]["h"] != 0 and 
                self.cells[row+1][col-1]["h"] != 0 and 
                self.cells[row][col-1]["v"] != 0):
                boxes += 1
                
            # Check box to the right
            if (col < self.nb_cols - 1 and row < self.nb_rows and  # Ensure indices are valid
                self.cells[row][col]["h"] != 0 and 
                self.cells[row+1][col]["h"] != 0 and 
                self.cells[row][col+1]["v"] != 0):
                boxes += 1
        
        # Check if horizontal line
        if row < self.nb_rows:
            # Check box above
            if (row > 0 and col < self.nb_cols and  # Ensure indices are valid
                self.cells[row-1][col]["v"] != 0 and 
                self.cells[row-1][col+1]["v"] != 0 and 
                self.cells[row-1][col]["h"] != 0):
                boxes += 1
                
            # Check box below
            if (row < self.nb_rows - 1 and col < self.nb_cols and  # Ensure indices are valid
                self.cells[row][col]["v"] != 0 and 
                self.cells[row][col+1]["v"] != 0 and 
                self.cells[row+1][col]["h"] != 0):
                boxes += 1
        
        return boxes

    def get_available_moves(self):
        """Get all available moves on the board"""
        moves = []
        for ri in range(len(self.cells)):
            for ci in range(len(self.cells[ri])):
                if ri < (len(self.cells) - 1) and self.cells[ri][ci]["v"] == 0:
                    moves.append((ri, ci, "v"))
                if ci < (len(self.cells[ri]) - 1) and self.cells[ri][ci]["h"] == 0:
                    moves.append((ri, ci, "h"))
        return moves

    def make_move(self, row, col, orientation, player):
        """Make a move and return if it completes any boxes"""
        # Validate move parameters based on orientation
        if orientation == "h":
            if not (0 <= row < self.nb_rows + 1 and 0 <= col < self.nb_cols):
                return 0
        elif orientation == "v":
            if not (0 <= row < self.nb_rows and 0 <= col < self.nb_cols + 1):
                return 0
        else:
            return 0  # Invalid orientation
            
        # Check if cell is already taken
        if self.cells[row][col][orientation] != 0:
            return 0
            
        # Make the move
        self.cells[row][col][orientation] = player
        
        # Return number of boxes completed
        return self.count_boxes(row, col)
    def undo_move(self, row, col, orientation):
        """Undo a move"""
        self.cells[row][col][orientation] = 0

    def evaluate_board(self):
        """Improved board evaluation function"""
        score = 0
        
        # Track completed and almost completed boxes
        completed_boxes = 0
        almost_completed = 0
        
        # Count boxes and analyze positions
        for row in range(self.nb_rows):
            for col in range(self.nb_cols):
                edges_count = sum(1 for orientation in ["v", "h"] 
                                if self.cells[row][col][orientation] != 0)
                
                # Completed box analysis
                if self.is_box_completed(row, col):
                    if self.box_owner(row, col) == list(self.player)[0]:
                        score += 20  # Higher value for completed boxes
                        completed_boxes += 1
                    else:
                        score -= 20
                
                # Strategic position analysis
                elif edges_count == 3:  # Box about to be completed
                    score -= 15  # Penalize giving away boxes
                    almost_completed += 1
                elif edges_count == 2:
                    # Check if it's part of a chain
                    if self.is_part_of_chain(row, col):
                        chain_length = self.get_chain_length(row, col)
                        if chain_length % 2 == 0:
                            score -= 10  # Penalize entering even-length chains
                        else:
                            score += 10  # Reward entering odd-length chains
                
                # Control of center positions
                if self.is_center_position(row, col):
                    if edges_count > 0 and not self.is_box_completed(row, col):
                        score += 3  # Bonus for controlling center
        
        # Endgame considerations
        moves_left = len(self.get_available_moves())
        if moves_left < (self.nb_rows * self.nb_cols):  # Late game
            score += completed_boxes * 10  # Increase value of completed boxes
        
        return score

    def count_potential_opponent_boxes(self):
        """Count how many boxes the opponent could complete in their next move"""
        count = 0
        for row in range(self.nb_rows):
            for col in range(self.nb_cols):
                edges = sum(1 for orientation in ["v", "h"] 
                          if self.cells[row][col][orientation] != 0)
                if edges == 3:  # Box that could be completed
                    count += 1
        return count

    def is_box_completed(self, row, col):
        """Check if a box is completed with proper bounds checking"""
        if not (0 <= row < self.nb_rows and 0 <= col < self.nb_cols):
            return False
            
        # Ensure all required indices are valid
        if col + 1 >= self.nb_cols + 1 or row + 1 >= self.nb_rows + 1:
            return False
            
        return (self.cells[row][col]["v"] != 0 and 
                self.cells[row][col]["h"] != 0 and 
                self.cells[row][col + 1]["v"] != 0 and 
                self.cells[row + 1][col]["h"] != 0)
    def count_completed_sides(self, row, col):
        """Count how many sides of a box are completed"""
        if row >= self.nb_rows or col >= self.nb_cols:
            return 0
        
        count = 0
        # Check vertical lines
        if self.cells[row][col]['v'] != 0:
            count += 1
        if col + 1 < self.nb_cols and self.cells[row][col + 1]['v'] != 0:
            count += 1
        # Check horizontal lines
        if self.cells[row][col]['h'] != 0:
            count += 1
        if row + 1 < self.nb_rows and self.cells[row + 1][col]['h'] != 0:
            count += 1
        
        return count
    
    def box_owner(self, row, col):
        """Determine who owns a completed box"""
        if not self.is_box_completed(row, col):
            return 0
        # Count lines owned by each player
        lines = [
            self.cells[row][col]["v"],
            self.cells[row][col]["h"],
            self.cells[row][col + 1]["v"],
            self.cells[row + 1][col]["h"]
        ]
        player1_count = sum(1 for line in lines if line == list(self.player)[0])
        return list(self.player)[0] if player1_count >= 2 else 3 - list(self.player)[0]
    def is_part_of_chain(self, row, col):
        """Check if a box is part of a potential chain"""
        if row >= self.nb_rows or col >= self.nb_cols:
            return False
        
        # Check adjacent boxes
        adjacent_boxes = [
            (row-1, col), (row+1, col),
            (row, col-1), (row, col+1)
        ]
        
        chain_count = 0
        for adj_row, adj_col in adjacent_boxes:
            if (0 <= adj_row < self.nb_rows and 
                0 <= adj_col < self.nb_cols):
                edges = sum(1 for orientation in ["v", "h"] 
                        if self.cells[adj_row][adj_col][orientation] != 0)
                if edges == 2:
                    chain_count += 1
        
        return chain_count >= 1

    def is_center_position(self, row, col):
        """Determine if a position is in the center third of the board"""
        center_row_start = self.nb_rows // 3
        center_row_end = (self.nb_rows * 2) // 3
        center_col_start = self.nb_cols // 3
        center_col_end = (self.nb_cols * 2) // 3
        
        return (center_row_start <= row <= center_row_end and 
                center_col_start <= col <= center_col_end)
    def get_chain_length(self, row, col):
        """Get the length of a chain containing this position"""
        # Simple implementation - count connected boxes with 2 lines
        chain_length = 1
        checked = set()
        to_check = [(row, col)]
        
        while to_check:
            current_row, current_col = to_check.pop()
            if (current_row, current_col) in checked:
                continue
                
            checked.add((current_row, current_col))
            
            # If this box has exactly 2 lines, it's part of a chain
            if self.count_completed_sides(current_row, current_col) == 2:
                chain_length += 1
                
                # Add adjacent boxes to check
                for dr, dc in [(0,1), (0,-1), (1,0), (-1,0)]:
                    new_row, new_col = current_row + dr, current_col + dc
                    if (0 <= new_row < self.nb_rows and 
                        0 <= new_col < self.nb_cols and 
                        (new_row, new_col) not in checked):
                        to_check.append((new_row, new_col))
        
        return chain_length
    

    def detect_symmetry(self):
        """Detect symmetrical positions on the board."""
        symmetric_moves = []
        for move in self.get_available_moves():
            row, col, orientation = move
            symmetric_row = self.nb_rows - row - 1
            symmetric_col = self.nb_cols - col - 1
            symmetric_moves.append((symmetric_row, symmetric_col, orientation))
        return symmetric_moves

    def is_terminal_state(self):
        """Check if the game has reached a terminal state."""
        return len(self.get_available_moves()) == 0

    def get_dynamic_depth(self):
        """Adjust Minimax depth based on game phase."""
        total_moves = self.nb_rows * self.nb_cols * 2  # Total possible moves
        remaining_moves = len(self.get_available_moves())
        
        # Early Game: Shallow search
        if remaining_moves > total_moves * 0.6:
            return 3  # Low depth for quick broad searches
        
        # Mid Game: Balanced search
        elif remaining_moves > total_moves * 0.3:
            return 5  # Medium depth for good balance
        
        # End Game: Deep search
        else:
            return 7  # High depth for precise calculations



    def minimax(self, depth, alpha, beta, maximizing_player, current_player):
        """Enhanced Minimax with chain strategy and box completion."""
        if depth == 0 or self.is_terminal_state():
            return self.evaluate_board()

        available_moves = self.get_available_moves()
        if not available_moves:
            return 0

        if maximizing_player:
            max_eval = float('-inf')
            for move in available_moves:
                row, col, orientation = move
                boxes_completed = self.make_move(row, col, orientation, current_player)

                next_player = current_player if boxes_completed > 0 else (3 - current_player)
                maximizing_next = True if boxes_completed > 0 else False

                eval = self.minimax(depth - 1, alpha, beta, maximizing_next, next_player)
                self.undo_move(row, col, orientation)

                # Strategic evaluation adjustments
                if boxes_completed > 0:
                    eval += 15  # Reward immediate box completion
                elif self.is_part_of_chain(row, col):
                    chain_length = self.get_chain_length(row, col)
                    if chain_length % 2 == 0:
                        eval -= 10  # Penalize entering even-length chains
                    else:
                        eval += 10  # Reward entering odd-length chains
                
                max_eval = max(max_eval, eval)
                alpha = max(alpha, eval)
                if beta <= alpha:
                    break
            return max_eval

        else:
            min_eval = float('inf')
            for move in available_moves:
                row, col, orientation = move
                boxes_completed = self.make_move(row, col, orientation, current_player)

                next_player = current_player if boxes_completed > 0 else (3 - current_player)
                maximizing_next = False if boxes_completed > 0 else True

                eval = self.minimax(depth - 1, alpha, beta, maximizing_next, next_player)
                self.undo_move(row, col, orientation)

                # Strategic evaluation adjustments
                if boxes_completed > 0:
                    eval += 15  # Reward immediate box completion
                elif self.is_part_of_chain(row, col):
                    chain_length = self.get_chain_length(row, col)
                    if chain_length % 2 == 0:
                        eval += 10  # Opponent benefits from even-length chains
                    else:
                        eval -= 10  # Opponent disadvantaged by odd-length chains

                min_eval = min(min_eval, eval)
                beta = min(beta, eval)
                if beta <= alpha:
                    break
            return min_eval
    def opponent_next_best_move(self, depth):
        """Simulate the opponent's best move to counter it with chain rule considerations."""
        best_score = float('inf')  # Minimize opponent's advantage
        best_move = None
        opponent = 3 - self.get_current_player()  # Opponent's player number

        # Determine the chain preference for the opponent
        chain_preference = 0 if opponent == 1 else 1  # 0 for odd, 1 for even

        for move in self.get_available_moves():
            row, col, orientation = move
            boxes_completed = self.make_move(row, col, orientation, opponent)

            # If opponent completes a box, they play again
            next_player = opponent if boxes_completed > 0 else self.get_current_player()
            maximizing_next = False if boxes_completed > 0 else True

            score = self.minimax(depth - 1, float('-inf'), float('inf'), maximizing_next, next_player)
            self.undo_move(row, col, orientation)

            # Check chain length preference for the opponent
            if self.is_part_of_chain(row, col):
                chain_length = self.get_chain_length(row, col)
                if (chain_length % 2 == chain_preference):  # Check for even/odd preference
                    score -= 20  # Penalize for not following chain rule

            if score < best_score:
                best_score = score
                best_move = move

        return best_move, best_score

    def next_action(self):
        """Enhanced next_action with chain rule considerations"""
        available_moves = self.get_available_moves()
        if not available_moves:
            return None

        current_player = self.get_current_player()
        best_score = float('-inf')
        best_move = None

        # Determine the chain preference based on the current player
        chain_preference = 1 if current_player == 1 else 0  # 1 for even, 0 for odd

        # First, check for moves that complete boxes
        for move in available_moves:
            row, col, orientation = move
            boxes_completed = self.make_move(row, col, orientation, current_player)
            self.undo_move(row, col, orientation)

            if boxes_completed > 0:
                return move  # Immediately take any box-completing moves

        # Then, check for moves that prevent opponent from completing boxes
        for move in available_moves:
            row, col, orientation = move
            self.make_move(row, col, orientation, current_player)
            opponent_boxes_possible = self.count_potential_opponent_boxes()
            self.undo_move(row, col, orientation)

            if opponent_boxes_possible > 0:
                return move  # Block opponent from completing boxes

        # If no immediate threats, proceed with strategic play
        depth = self.get_dynamic_depth()

        for move in available_moves:
            row, col, orientation = move
            boxes_completed = self.make_move(row, col, orientation, current_player)

            # Calculate score considering both immediate and future consequences
            score = self.evaluate_move_with_memory(move, boxes_completed)

            # Check chain length preference
            if self.is_part_of_chain(row, col):
                chain_length = self.get_chain_length(row, col)
                if (chain_length % 2 == chain_preference):  # Check for even/odd preference
                    score += 20  # Reward for following chain rule

            self.undo_move(row, col, orientation)

            if score > best_score:
                best_score = score
                best_move = move

        return best_move
    
    def evaluate_move_with_memory(self, move, boxes_completed):
        """Evaluate a move considering stored patterns and experience"""
        base_score = 0
        
        # Unpack the move correctly
        row, col, orientation = move  # Ensure only three values are unpacked

        # Check if the move creates a known successful pattern
        pattern = self.extract_pattern(self.cells, move)
        if pattern in self.pattern_scores:
            base_score += self.pattern_scores[pattern] * 0.3  # Weight for pattern matching
            
        # Check chain formations
        if self.is_part_of_chain(row, col):  # Pass only row and col
            chain_pattern = self.extract_chain_pattern(self.cells, move)
            if chain_pattern in self.chain_memory:
                base_score += self.chain_memory[chain_pattern] * 0.2  # Weight for chain success
                
        # Add immediate rewards
        if boxes_completed > 0:
            base_score += 15 * boxes_completed

        # Use the correct player reference
        current_player = next(iter(self.players))  # Get the current player
        self.make_move(row, col, orientation, current_player)  # Use current player

        return base_score

    def extract_chain_pattern(self, state, move):
        """Extract pattern specific to chain formations"""
        row, col, orientation = move
        chain_cells = []
        # Get cells involved in potential chain
        for r in range(max(0, row-2), min(self.nb_rows, row+3)):
            for c in range(max(0, col-2), min(self.nb_cols, col+3)):
                if self.is_part_of_chain(r, c):
                    chain_cells.append((r-row, c-col))  # Store relative positions
        return tuple(chain_cells)

    def end_game(self):
        self.ended = True


## MAIN EVENT LOOP

async def handler(websocket):
    logger.info("Start listening")
    game = None
    try:
        async for msg in websocket:
            logger.info("< {}".format(msg))
            try:
                msg = json.loads(msg)
            except json.decoder.JSONDecodeError as err:
                logger.error(err)
                return False
            game = msg["game"]
            answer = None
            if msg["type"] == "start":
                # Initialize game
                if msg["game"] in games:
                    games[msg["game"]].add_player(msg["player"])
                else:
                    nb_rows, nb_cols = msg["grid"]
                    games[msg["game"]] = agentclass(msg["player"],
                                                    nb_rows,
                                                    nb_cols,
                                                    msg["timelimit"])
                if msg["player"] == 1:
                    # Start the game
                    nm = games[game].next_action()
                    print('nm = {}'.format(nm))
                    if nm is None:
                        # Game over
                        logger.info("Game over")
                        continue
                    r, c, o = nm
                    answer = {
                        'type': 'action',
                        'location': [r, c],
                        'orientation': o
                    }
                else:
                    # Wait for the opponent
                    answer = None

            elif msg["type"] == "action":
                # An action has been played
                r, c = msg["location"]
                o = msg["orientation"]
                games[game].register_action(r, c, o, msg["player"])
                if msg["nextplayer"] in games[game].players:
                    # Compute your move
                    nm = games[game].next_action()
                    if nm is None:
                        # Game over
                        logger.info("Game over")
                        continue
                    nr, nc, no = nm
                    answer = {
                        'type': 'action',
                        'location': [nr, nc],
                        'orientation': no
                    }
                else:
                    answer = None

            elif msg["type"] == "end":
                # End the game
                games[msg["game"]].end_game()
                answer = None
            else:
                logger.error("Unknown message type:\n{}".format(msg))

            if answer is not None:
                print(answer)
                await websocket.send(json.dumps(answer))
                logger.info("> {}".format(answer))
    except websockets.exceptions.ConnectionClosed as err:
        logger.info("Connection closed")
    logger.info("Exit handler")



async def start_server_async(port):
    async with websockets.serve(handler, 'localhost', port):
        print(f"Running on ws://127.0.0.1:{port}")
        await asyncio.Future()  # run forever

def start_server(port):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(start_server_async(port))
    except KeyboardInterrupt:
        print("\nServer stopped by user")
    finally:
        loop.close()


## COMMAND LINE INTERFACE

def main(argv=None):
    global agentclass
    parser = argparse.ArgumentParser(description='Start agent to play Dots and Boxes')
    parser.add_argument('--verbose', '-v', action='count', default=0, help='Verbose output')
    parser.add_argument('--quiet', '-q', action='count', default=0, help='Quiet output')
    parser.add_argument('--port', type=int, default=8088, help='Port to use for server (default: 8088)')
    args = parser.parse_args(argv)

    logger.setLevel(max(logging.INFO - 10 * (args.verbose - args.quiet), logging.DEBUG))
    logger.addHandler(logging.StreamHandler(sys.stdout))

    agentclass = DotsAndBoxesAgent
    start_server(args.port)


if __name__ == "__main__":
    sys.exit(main())

