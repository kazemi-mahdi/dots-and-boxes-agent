from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import websockets

from .strategy import CompetitiveDotsAndBoxesAgent


logger = logging.getLogger(__name__)


class AgentProtocolServer:
    def __init__(self):
        self.games: dict[str, CompetitiveDotsAndBoxesAgent] = {}

    async def handler(self, websocket: websockets.WebSocketServerProtocol) -> None:
        game_id = None
        try:
            async for raw in websocket:
                logger.debug("< %s", raw)
                msg = json.loads(raw)
                game_id = msg["game"]
                answer = self._handle_message(msg)
                if answer is not None:
                    payload = json.dumps(answer)
                    await websocket.send(payload)
                    logger.debug("> %s", payload)
        except websockets.exceptions.ConnectionClosed:
            logger.info("Connection closed")
        except Exception:
            logger.exception("Unhandled protocol error")
            raise
        finally:
            logger.debug("Exit handler game=%s", game_id)

    def _handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        game_id = msg["game"]
        msg_type = msg["type"]

        if msg_type == "start":
            if game_id in self.games:
                self.games[game_id].add_player(msg["player"])
            else:
                nb_rows, nb_cols = msg["grid"]
                self.games[game_id] = CompetitiveDotsAndBoxesAgent(
                    player=msg["player"],
                    nb_rows=nb_rows,
                    nb_cols=nb_cols,
                    timelimit=msg["timelimit"],
                )

            if msg["player"] == 1:
                return self._make_action(self.games[game_id].next_action())
            return None

        if msg_type == "action":
            agent = self.games[game_id]
            row, col = msg["location"]
            agent.register_action(row, col, msg["orientation"], msg["player"])
            if msg["nextplayer"] in agent.players:
                return self._make_action(agent.next_action())
            return None

        if msg_type == "end":
            if game_id in self.games:
                self.games[game_id].end_game()
            return None

        logger.error("Unknown message type: %s", msg_type)
        return None

    @staticmethod
    def _make_action(action: tuple[int, int, str] | None) -> dict[str, Any] | None:
        if action is None:
            return None
        row, col, orientation = action
        return {
            "type": "action",
            "location": [row, col],
            "orientation": orientation,
        }


async def _run_server_async(port: int) -> None:
    server = AgentProtocolServer()
    async with websockets.serve(server.handler, "localhost", port):
        print(f"Running on ws://127.0.0.1:{port}")
        await asyncio.Future()  # Run forever.


def run_server(port: int) -> None:
    try:
        asyncio.run(_run_server_async(port))
    except KeyboardInterrupt:
        print("\nServer stopped by user.")

