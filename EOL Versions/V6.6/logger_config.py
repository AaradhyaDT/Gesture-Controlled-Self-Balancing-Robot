# logger_config.py — V6.5 (unchanged in V6.6)

import logging
from logging.handlers import RotatingFileHandler

LOG_FILE = "gesture.log"


def get_logger():
    logger = logging.getLogger("GESTURE_CTRL")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        "%(asctime)s.%(msecs)03d | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    ch = logging.StreamHandler()
    ch.setFormatter(formatter)

    fh = RotatingFileHandler(LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3)
    fh.setFormatter(formatter)

    logger.addHandler(ch)
    logger.addHandler(fh)

    return logger
