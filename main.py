#!/usr/bin/env python3
"""PomoCat — Pomodoro Timer Desktop App with Cats.

A floating desktop overlay that shows cute cats with transparent backgrounds
and a Pomodoro timer in the bottom-right corner.
"""

import logging
import sys
from pathlib import Path

# Ensure src is on the path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.app import PomoCatApp


def setup_logging():
    """Configure logging."""
    log_dir = Path(__file__).resolve().parent / "logs"
    log_dir.mkdir(exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / "pomocat.log", encoding="utf-8"),
        ],
    )


def main():
    """Entry point."""
    setup_logging()
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info("PomoCat starting...")

    config_path = Path(__file__).resolve().parent / "config" / "settings.json"
    app = PomoCatApp(config_path=config_path)

    try:
        exit_code = app.run()
        logger.info("PomoCat exited with code %d", exit_code)
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("PomoCat interrupted by user")
        app.quit()
        sys.exit(0)
    except Exception as e:
        logger.critical("Unhandled exception: %s", e, exc_info=True)
        app.quit()
        sys.exit(1)


if __name__ == "__main__":
    main()
