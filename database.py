
"""
Módulo de acceso y administración de SQLite.
"""
import csv
import uuid

from datetime import datetime

from config import (
    DEFAULT_COLUMN_TYPE,
    IMPORT_LOG_TABLE,
    STATUS_OK,
    STATUS_ERROR
)
import sqlite3
from pathlib import Path


# --------------------------------------------------
# CONEXIÓN A LA BASE DE DATOS
# --------------------------------------------------

def connect_database(database_path: Path) -> sqlite3.Connection:
    """
    Crea o abre una conexión con la base SQLite.

    Si el archivo no existe, SQLite lo crea.
    """

    database_path = Path(database_path)

    # Verificar que exista la carpeta destino.
    if not database_path.parent.exists():
        raise FileNotFoundError(
            f"La carpeta destino no existe: {database_path.parent}"
        )

    connection = sqlite3.connect(database_path)

    # Permite acceder a las columnas por nombre.
    connection.row_factory = sqlite3.Row

    # Habilita las claves foráneas.
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# --------------------------------------------------
# TABLA DE HISTORIAL DE IMPORTACIONES
# --------------------------------------------------

def create_import_log_table(connection: sqlite3.Connection) -> None:
    """
    Crea IMPORT_LOG si todavía no existe.
    Conserva el historial de ejecuciones anteriores.
    """

    sql = """
        CREATE TABLE IF NOT EXISTS IMPORT_LOG (
            ID INTEGER PRIMARY KEY AUTOINCREMENT,
            FILE_NAME TEXT NOT NULL,
            TABLE_NAME TEXT NOT NULL,
            FILE_TIMESTAMP TEXT,
            IMPORT_DATE TEXT NOT NULL,
            RECORD_COUNT INTEGER DEFAULT 0,
            STATUS TEXT NOT NULL,
            ERROR_MESSAGE TEXT
        )
    """

    connection.execute(sql)
    connection.commit()


# --------------------------------------------------
# CONSULTA DE TABLAS EXISTENTES
# --------------------------------------------------

def get_existing_tables(connection: sqlite3.Connection) -> list[str]:
    """
    Retorna los nombres de las tablas existentes
    en la base de datos, excluyendo las tablas internas.
    """

    sql = """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
          AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """

    cursor = connection.execute(sql)

    return [row["name"] for row in cursor.fetchall()]


# --------------------------------------------------
# CIERRE DE CONEXIÓN
# --------------------------------------------------

def close_database(connection: sqlite3.Connection) -> None:
    """
    Cierra la conexión con SQLite.
    """

    if connection:
        connection.close()


# --------------------------------------------------
# UTILIDAD PARA NOMBRES DE TABLAS Y COLUMNAS
# --------------------------------------------------

def quote_identifier(name: str) -> str:
    """
    Protege identificadores SQL de SQLite.
    Permite utilizar nombres de columnas con espacios
    o caracteres especiales sin concatenarlos sin protección.
    """

    return '"' + name.replace('"', '""') + '"'


# --------------------------------------------------
# REGISTRO DE RESULTADOS
# --------------------------------------------------

def register_import(
    connection,
    file_name,
    table_name,
    file_timestamp,
    record_count,
    status,
    error_message=None
):
    """
    Registra el resultado de una importación.
    """

    sql = f"""
        INSERT INTO {quote_identifier(IMPORT_LOG_TABLE)}
        (
            FILE_NAME,
            TABLE_NAME,
            FILE_TIMESTAMP,
            IMPORT_DATE,
            RECORD_COUNT,
            STATUS,
            ERROR_MESSAGE
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """

    connection.execute(
        sql,
        (
            file_name,
            table_name,
            file_timestamp,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            record_count,
            status,
            error_message
        )
    )


# --------------------------------------------------
# IMPORTACIÓN DE UN CSV A SQLITE
# --------------------------------------------------

def import_csv_to_table(
    connection,
    file_path,
    table_name,
    file_timestamp
):
    """
    Importa un archivo CSV a una tabla SQLite.

    Si la tabla existe, reemplaza su contenido.
    Si la importación falla, conserva la tabla anterior.

    Toda la operación de reemplazo es transaccional.
    """

    from pathlib import Path
    from importer import inspect_csv_file

    file_path = Path(file_path)
    record_count = 0

    # Evitar que un CSV reemplace la tabla de historial
    # o tablas internas de SQLite.
    if (
        not table_name
        or table_name.casefold() == IMPORT_LOG_TABLE.casefold()
        or table_name.lower().startswith("sqlite_")
    ):
        raise ValueError(
            f"Nombre de tabla reservado o inválido: {table_name}"
        )

    # Asegurar que exista IMPORT_LOG.
    create_import_log_table(connection)

    try:

        # 1. Validar el archivo antes de modificar la base.
        inspection = inspect_csv_file(file_path)

        headers = inspection["headers"]

        target_table = quote_identifier(table_name)

        # Nombre temporal único para evitar conflictos.
        staging_name = f"__stage_{uuid.uuid4().hex}"
        staging_table = quote_identifier(staging_name)

        # 2. Iniciar transacción.
        connection.execute("BEGIN IMMEDIATE")

        # 3. Crear tabla temporal con todas las columnas TEXT.
        columns_sql = ", ".join(
            f"{quote_identifier(column)} {DEFAULT_COLUMN_TYPE}"
            for column in headers
        )

        connection.execute(
            f"CREATE TABLE {staging_table} ({columns_sql})"
        )

        # 4. Leer CSV e insertar los registros.
        placeholders = ", ".join("?" for _ in headers)

        insert_sql = (
            f"INSERT INTO {staging_table} "
            f"VALUES ({placeholders})"
        )

        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline=""
        ) as csv_file:

            reader = csv.reader(
                csv_file,
                delimiter="^",
                strict=True
            )

            next(reader)  # Saltar encabezados.

            for row in reader:

                if not row:
                    continue

                if len(row) != len(headers):
                    raise ValueError(
                        f"Cantidad de campos incorrecta en línea "
                        f"{reader.line_num}."
                    )

                connection.execute(insert_sql, row)
                record_count += 1

        # 5. Reemplazar la tabla anterior.
        connection.execute(
            f"DROP TABLE IF EXISTS {target_table}"
        )

        connection.execute(
            f"ALTER TABLE {staging_table} "
            f"RENAME TO {quote_identifier(table_name)}"
        )

        # 6. Registrar el resultado dentro de la transacción.
        register_import(
            connection,
            file_path.name,
            table_name,
            file_timestamp,
            record_count,
            STATUS_OK
        )

        # 7. Confirmar toda la operación.
        connection.commit()

        return {
            "status": STATUS_OK,
            "table_name": table_name,
            "record_count": record_count,
            "message": "Importación realizada correctamente."
        }

    except Exception as error:

        # Deshacer cualquier modificación de la tabla.
        connection.rollback()

        error_message = str(error)

        # Registrar el error en una transacción independiente.
        register_import(
            connection,
            file_path.name,
            table_name,
            file_timestamp,
            0,
            STATUS_ERROR,
            error_message
        )

        connection.commit()

        return {
            "status": STATUS_ERROR,
            "table_name": table_name,
            "record_count": 0,
            "message": error_message
        }
