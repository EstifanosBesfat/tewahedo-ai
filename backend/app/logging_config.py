"""One logging setup for the API. Level comes from TEWAHEDO_LOG_LEVEL."""

from __future__ import annotations

import logging
import os

LOGGER_NAME = "tewahedo"
_FORMAT = "%(asctime)s %(levelname)s %(name)s %(message)s"


def configure_logging() -> None:
    """Attach one stream handler to the ``tewahedo`` logger, once."""

    logger = logging.getLogger(LOGGER_NAME)
    level_name = os.environ.get("TEWAHEDO_LOG_LEVEL", "INFO").strip().upper()
    logger.setLevel(getattr(logging, level_name, logging.INFO))
    if not any(getattr(handler, "_tewahedo", False) for handler in logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter(_FORMAT))
        handler._tewahedo = True  # type: ignore[attr-defined]
        logger.addHandler(handler)
