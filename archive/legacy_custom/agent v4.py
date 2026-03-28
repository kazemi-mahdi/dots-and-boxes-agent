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
    """Example Dots and Boxes agent implementation base class.
    It returns a random next move.

    A DotsAndBoxesAgent object should implement the following methods:
    - __init__
    - add_player
    - register_action
    - next_action
    - end_game

    This class does not necessarily use the best data structures for the
    approach you want to use.
    """
    def __init__(self, player, nb_rows, nb_cols, timelimit):
        """Create Dots and Boxes agent.

        :param player: Player number, 1 or 2
        :param nb_rows: Rows in grid
        :param nb_cols: Columns in grid
        :param timelimit: Maximum time allowed to send a next action.
        """
        self.player = {player}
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

    def add_player(self, player):
        """Use the same agent for multiple players."""
        self.player.add(player)

    def register_action(self, row, column, orientation, player):
        """Register action played in game.

        :param row:
        :param columns:
        :param orientation: "v" or "h"
        :param player: 1 or 2
        """
        self.cells[row][column][orientation] = player

    def count_boxes(self, row, col):
        """Count completed boxes after a move"""
        boxes = 0
        # Check if move completes any boxes and return the count
        if row < self.nb_rows and col < self.nb_cols:
            if self.cells[row][col]["v"] != 0 and self.cells[row][col]["h"] != 0 and \
               self.cells[row + 1][col]["h"] != 0 and self.cells[row][col + 1]["v"] != 0:
                boxes += 1
                
        if row < self.nb_rows and col > 0:
            if self.cells[row][col]["v"] != 0 and self.cells[row][col-1]["h"] != 0 and \
               self.cells[row + 1][col-1]["h"] != 0 and self.cells[row][col-1]["v"] != 0:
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
        self.cells[row][col][orientation] = player
        return self.count_boxes(row, col)

    def undo_move(self, row, col, orientation):
        """Undo a move"""
        self.cells[row][col][orientation] = 0

    



    def evaluate_board(self):
        """Enhanced evaluation function to consider chains, sacrifices, and symmetry."""
        score = 0
        chain_lengths = []
        total_chains = 0

        # Analyze the board for chains
        for row in range(self.nb_rows):
            for col in range(self.nb_cols):
                # Check if the box is part of a chain
                if self.cells[row][col]["v"] == 0 and self.cells[row][col]["h"] == 0:
                    continue
                chain_length = self.get_chain_length(row, col)
                if chain_length > 1:
                    chain_lengths.append(chain_length)
                    total_chains += 1

        # Scoring based on chain analysis
        for length in chain_lengths:
            if length % 2 == 0:
                score += 5  # Neutral chains
            else:
                score += 10  # Advantageous chains

        # Symmetry considerations
        symmetric_moves = self.detect_symmetry()
        score += len(symmetric_moves) * 2

        # Base score from captured boxes
        for row in range(self.nb_rows):
            for col in range(self.nb_cols):
                if self.cells[row][col]["v"] != 0 and self.cells[row][col]["h"] != 0 and \
                self.cells[row + 1][col]["h"] != 0 and self.cells[row][col + 1]["v"] != 0:
                    if self.cells[row][col]["v"] == list(self.player)[0]:
                        score += 15  # Increased weight for captured boxes
                    else:
                        score -= 15

        return score

    def get_chain_length(self, row, col):
        """Calculate the length of a chain starting from a box."""
        visited = set()
        length = 0

        def dfs(r, c):
            nonlocal length
            if (r, c) in visited or r >= self.nb_rows or c >= self.nb_cols:
                return
            visited.add((r, c))
            length += 1
            # Explore connected boxes in the chain
            if r < self.nb_rows and self.cells[r][c]["v"] == 0:
                dfs(r + 1, c)
            if c < self.nb_cols and self.cells[r][c]["h"] == 0:
                dfs(r, c + 1)

        dfs(row, col)
        return length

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

    # Replace the existing minimax method with this updated version
    def minimax(self, depth, alpha, beta, maximizing_player, current_player):
        """Updated Minimax with enhanced evaluation."""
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

                min_eval = min(min_eval, eval)
                beta = min(beta, eval)
                if beta <= alpha:
                    break
            return min_eval



    def next_action(self):
        """Return the next action using minimax algorithm"""
        logger.info("Computing next move (grid={}x{}, player={})"\
                .format(self.nb_rows, self.nb_cols, self.player))
        
        available_moves = self.get_available_moves()
        if not available_moves:
            return None

        current_player = list(self.player)[0]
        best_score = float('-inf')
        best_move = None
        alpha = float('-inf')
        beta = float('inf')
        
        # Adjust depth based on the game state (fewer moves = can search deeper)
        depth = 5  # You can adjust this value based on performance needs
        
        for move in available_moves:
            row, col, orientation = move
            boxes_completed = self.make_move(row, col, orientation, current_player)
            
            # If boxes were completed, current player gets another turn
            next_player = current_player if boxes_completed > 0 else (3 - current_player)
            maximizing_next = True if boxes_completed > 0 else False
            
            score = self.minimax(depth - 1, alpha, beta, maximizing_next, next_player)
            self.undo_move(row, col, orientation)
            
            if score > best_score:
                best_score = score
                best_move = move
            
            alpha = max(alpha, score)

        return best_move
    def end_game(self):
        self.ended = True


## MAIN EVENT LOOP

async def handler(websocket):
    logger.info("Start listening")
    game = None
    # msg = await websocket.recv()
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
                if msg["nextplayer"] in games[game].player:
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

