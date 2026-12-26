import logging
import sys


def setup_logging(level: int = logging.INFO) -> None:
    """Configure console logging for a pipeline stage"""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        stream=sys.stdout,
    )