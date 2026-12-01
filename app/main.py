"""Application entry point."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Callable, Coroutine, Sequence
from typing import Any

from app.config import Settings, load_settings
from app.exceptions import ApplicationError, ConfigurationError
from app.live import run_live

Runner = Callable[[Settings], Coroutine[Any, Any, None]]


def run(settings: Settings, runner: Runner = run_live) -> None:
    """Run the asynchronous application until graceful shutdown."""
    asyncio.run(runner(settings))


def main(argv: Sequence[str] | None = None) -> int:
    """Validate configuration and execute the asynchronous application lifecycle."""
    del argv
    try:
        settings = load_settings()
    except ConfigurationError as error:
        print(str(error), file=sys.stderr)
        return 2

    try:
        run(settings)
    except (ApplicationError, OSError, RuntimeError) as error:
        print(f"Runtime failed: {type(error).__name__}", file=sys.stderr)
        return 1
    return 0


def entrypoint() -> None:
    """Console script wrapper."""
    raise SystemExit(main())


if __name__ == "__main__":
    entrypoint()
