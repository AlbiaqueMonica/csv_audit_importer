
"""
Módulo de registro de eventos y errores.
"""

import logging
from pathlib import Path

from config import LOG_DIRECTORY, LOG_FILE_NAME


def setup_logger() -> logging.Logger:
    """
    Configura el logger de la aplicación.

    Registra los eventos en:
    logs/importer.log
    """

    log_directory = Path(__file__).parent / LOG_DIRECTORY
    log_directory.mkdir(parents=True, exist_ok=True)

    log_path = log_directory / LOG_FILE_NAME

    logger = logging.getLogger("CES_AUDIT_IMPORTER")
    logger.setLevel(logging.INFO)

    # Evitar agregar handlers repetidos.
    if not logger.handlers:

        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        file_handler = logging.FileHandler(
            log_path,
            encoding="utf-8"
        )

        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
