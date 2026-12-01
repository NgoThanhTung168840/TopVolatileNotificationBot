"""Application entry point for the bootstrap phase."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from app.config import Settings, load_settings
from app.exceptions import ConfigurationError


def run(settings: Settings) -> None:
    """Execute the bootstrap lifecycle without external network side effects.

    Later phases replace this bootstrap hook with the asynchronous REST, WebSocket,
    scheduling, and notification runtime.
    """
    del settings


def main(argv: Sequence[str] | None = None) -> int:
    """Validate configuration and execute the asynchronous application lifecycle."""
    del argv
    try:
        settings = load_settings()
    except ConfigurationError as error:
        print(str(error), file=sys.stderr)
        return 2

    run(settings)
    return 0


def entrypoint() -> None:
    """Console script wrapper."""
    raise SystemExit(main())


if __name__ == "__main__":
    entrypoint()
