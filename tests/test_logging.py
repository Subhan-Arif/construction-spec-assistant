import logging

from logging_config import configure_logging, get_logger


def test_logger_returns_correct_name():
    logger = get_logger("construction_assistant")

    assert logger.name == "construction_assistant"


def test_logging_configuration_sets_info_level():
    configure_logging()

    logger = get_logger("construction_assistant")

    assert logger.getEffectiveLevel() == logging.INFO