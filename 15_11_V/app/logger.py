import logging
import os

LOG_LEVEL = int(os.getenv("LOG_LEVEL", 1))

def get_log_level():
    if LOG_LEVEL == 0:
        return logging.ERROR
    elif LOG_LEVEL == 1:
        return logging.INFO
    elif LOG_LEVEL == 2:
        return logging.DEBUG
    return logging.INFO

logging.basicConfig(
    level=get_log_level(),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)

logger = logging.getLogger("bot")