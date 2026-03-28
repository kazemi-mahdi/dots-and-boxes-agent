# Dots and Boxes AI Agent (Course Project)

## Project Overview

This repository contains a Dots and Boxes playing agent developed for an **Artificial Intelligence** university course project.

The codebase combines:

1. inherited match/UI infrastructure from the KU Leuven template,
2. a clean custom agent core (`dotsandboxes_ai/`),
3. archived historical experiments (`archive/legacy_custom/`).

## Course Context

- Course: Artificial Intelligence
- Instructor: **Dr. Farnaz Mahan**
- Project type: university coursework

## Project Goal

Build a correct and testable Dots and Boxes agent with:

1. a reliable game engine,
2. search-based move selection,
3. clean separation between strategy and websocket protocol.

## Game Rules (Short)

1. Players draw one edge per move.
2. Completing a box gives that player 1 point.
3. A player who completes a box gets an extra turn.
4. The game ends when all boxes are claimed.
5. Higher score wins.

## Repository Layout

```text
dotsandboxes_ai/           # active custom implementation
  engine.py                # authoritative game state and rules
  evaluator.py             # lightweight evaluation function
  search.py                # alpha-beta with iterative deepening
  strategy.py              # agent policy layer
  protocol.py              # websocket protocol bridge
  run_agent.py             # CLI entrypoint

tests/                     # engine/search/strategy tests

archive/legacy_custom/     # historical custom agents (v1..v6), reference only

static/                    # inherited frontend/vendor assets from template
```

## Ownership in This Repo

- Custom work: `dotsandboxes_ai/`, tests, cleanup, and archived experimental agents.
- Inherited from template: launcher scripts, competition harness, websocket/browser infrastructure, and `static/`.
- Historical only: `archive/legacy_custom/` (kept for reference, not active path).

## Setup

Install runtime dependency:

```bash
pip install -r requirements.txt
```

For tests, ensure `pytest` is available in your environment.

## Run the Agent

```bash
python dotsandboxesagent.py 8089
```

## Run Tests

```bash
python -m pytest -q -p no:cacheprovider tests
```

## Play Matches

Start two agents:

```bash
python dotsandboxesagent.py 8089
python dotsandboxesagent.py 8090
```

Run local competition:

```bash
python dotsandboxescompete.py ws://localhost:8089 ws://localhost:8090
```

Run browser server:

```bash
python dotsandboxesserver.py 8080
```

Then open `http://127.0.0.1:8080`.

## Notes for Readers

- Active code path: `dotsandboxes_ai/`
- Historical files in `archive/legacy_custom/` are preserved for reference and are not the recommended implementation.
- This repository intentionally avoids exaggerated performance claims.
- No benchmark or tournament-win claims are made in this repo.

## Acknowledgments

This project is adapted from the KU Leuven Dots and Boxes template:

- https://github.com/wannesm/dotsandboxes

Template/harness/static components originate from that base; custom AI logic and cleanup in this repository are course-project work built on top of it.
