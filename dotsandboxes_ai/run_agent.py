from __future__ import annotations

import argparse
import logging
import sys

from .protocol import run_server


logger = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start Dots and Boxes agent server")
    parser.add_argument("--verbose", "-v", action="count", default=0, help="Verbose output")
    parser.add_argument("--quiet", "-q", action="count", default=0, help="Quiet output")
    parser.add_argument("port", metavar="PORT", type=int, help="Port to use for websocket server")
    args = parser.parse_args(argv)

    logger.setLevel(max(logging.INFO - 10 * (args.verbose - args.quiet), logging.DEBUG))
    logger.addHandler(logging.StreamHandler(sys.stdout))

    run_server(args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
