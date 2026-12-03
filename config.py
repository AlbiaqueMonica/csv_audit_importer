
"""
Configuración general de CES_AUDIT_IMPORTER.

Este módulo centraliza los parámetros utilizados
por los distintos componentes de la aplicación.
"""

import re
from pathlib import Path


# --------------------------------------------------
# CONFIGURACIÓN GENERAL
# --------------------------------------------------

APP_NAME = "CES_AUDIT_IMPORTER"
APP_VERSION = "1.0.0"


# --------------------------------------------------
# CONFIGURACIÓN DE ARCHIVOS CSV
# --------------------------------------------------

CSV_DELIMITER = "^"

# utf-8-sig permite leer archivos UTF-8
# tanto con BOM como sin BOM.
CSV_ENCODING = "utf-8-sig"

CSV_HAS_HEADER = True


# --------------------------------------------------
# CONFIGURACIÓN DE LA BASE DE DATOS
# --------------------------------------------------

DEFAULT_DB_NAME = "CES_AUDIT"
DB_EXTENSION = ".db"

# Todas las columnas importadas serán TEXT.
DEFAULT_COLUMN_TYPE = "TEXT"

IMPORT_LOG_TABLE = "IMPORT_LOG"


# --------------------------------------------------
# CONFIGURACIÓN DE ARCHIVOS DE ENTRADA
# --------------------------------------------------

# El nombre del archivo debe terminar con
# un guion bajo y un timestamp de 14 dígitos.
#
# Ejemplo:
# CES_CRD_DBT_20261119093020.csv

FILE_NAME_PATTERN = re.compile(
    r"^(?P<table_name>.+)_(?P<timestamp>\d{14})$"
)

TIMESTAMP_FORMAT = "%Y%m%d%H%M%S"


# --------------------------------------------------
# CONFIGURACIÓN DE LOGS
# --------------------------------------------------

LOG_DIRECTORY = "logs"
LOG_FILE_NAME = "importer.log"


# --------------------------------------------------
# ESTADOS DE IMPORTACIÓN
# --------------------------------------------------

STATUS_OK = "OK"
STATUS_ERROR = "ERROR"
STATUS_SKIPPED = "SKIPPED"


# --------------------------------------------------
# FUNCIONES DE CONFIGURACIÓN
# --------------------------------------------------

def normalize_database_name(database_name: str) -> str:
    """
    Valida y normaliza el nombre de la base de datos.

    - Elimina espacios al principio y al final.
    - Agrega la extensión .db si no está presente.
    - Rechaza rutas y caracteres no permitidos.

    Retorna el nombre final del archivo.
    """

    if not database_name or not database_name.strip():
        raise ValueError("El nombre de la base de datos no puede estar vacío.")

    name = database_name.strip()

    # No permitir rutas ni separadores de directorio.
    if "/" in name or "\\" in name:
        raise ValueError("Ingresá solamente el nombre de la base de datos, sin rutas.")

    # Agregar extensión si no fue especificada.
    if not name.lower().endswith(DB_EXTENSION):
        name += DB_EXTENSION

    # Validar nombre del archivo.
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.db", name, re.IGNORECASE):
        raise ValueError(
            "Nombre inválido. Usá letras, números, guion o guion bajo."
        )

    return name


def build_database_path(destination_directory: str, database_name: str) -> Path:
    """
    Construye la ruta completa de la base SQLite
    a partir de la carpeta destino y el nombre ingresado.
    """

    if not destination_directory:
        raise ValueError("Debés seleccionar una carpeta de destino.")

    db_filename = normalize_database_name(database_name)

    return Path(destination_directory) / db_filename
