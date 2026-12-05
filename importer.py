
"""
Módulo de detección y selección de archivos CSV.
"""
from logger import setup_logger

from database import (
    create_import_log_table,
    import_csv_to_table,
    register_import
)

from config import STATUS_OK, STATUS_ERROR, STATUS_SKIPPED

import csv
from pathlib import Path
from datetime import datetime

from config import (
    FILE_NAME_PATTERN,
    TIMESTAMP_FORMAT
)


# --------------------------------------------------
# DETECCIÓN DE ARCHIVOS CSV
# --------------------------------------------------

def discover_csv_files(source_directory: str) -> tuple[list[dict], list[dict]]:
    """
    Busca archivos CSV en la carpeta indicada.

    Retorna:
    - Lista de archivos válidos, uno por nombre lógico,
      seleccionando el timestamp más reciente.
    - Lista de archivos rechazados y sus motivos.
    """

    source_path = Path(source_directory)

    if not source_path.exists():
        raise FileNotFoundError(
            f"La carpeta de origen no existe: {source_path}"
        )

    if not source_path.is_dir():
        raise NotADirectoryError(
            f"La ruta indicada no es una carpeta: {source_path}"
        )

    latest_files = {}
    rejected_files = []

    csv_files = list(source_path.glob("*.csv"))

    for file_path in csv_files:

        # Obtener nombre sin extensión.
        filename = file_path.stem

        # Validar estructura del nombre.
        match = FILE_NAME_PATTERN.fullmatch(filename)

        if not match:
            rejected_files.append({
                "file_name": file_path.name,
                "reason": "Nombre de archivo inválido."
            })
            continue

        table_name = match.group("table_name")
        timestamp = match.group("timestamp")

        # Validar que el timestamp sea una fecha real.
        try:
            datetime.strptime(timestamp, TIMESTAMP_FORMAT)

        except ValueError:
            rejected_files.append({
                "file_name": file_path.name,
                "reason": "Timestamp inválido."
            })
            continue

        file_info = {
            "file_path": file_path,
            "file_name": file_path.name,
            "table_name": table_name,
            "timestamp": timestamp
        }

        # Conservar solamente la versión más reciente.
        current = latest_files.get(table_name)

        if current is None or timestamp > current["timestamp"]:
            latest_files[table_name] = file_info

    selected_files = sorted(
        latest_files.values(),
        key=lambda item: item["table_name"]
    )

    return selected_files, rejected_files


# --------------------------------------------------
# LECTURA Y VALIDACIÓN DEL CONTENIDO CSV
# --------------------------------------------------

def inspect_csv_file(file_path: Path) -> dict:
    """
    Lee y valida la estructura de un archivo CSV.

    Verifica:
    - Encoding UTF-8.
    - Existencia de encabezados.
    - Encabezados vacíos o duplicados.
    - Cantidad de campos por registro.

    Retorna los encabezados y la cantidad de registros.
    No modifica el archivo original.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"No se encontró el archivo: {file_path}"
        )

    try:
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

            # Leer encabezados.
            headers = next(reader, None)

            if not headers:
                raise ValueError("El archivo está vacío o no tiene encabezados.")

            # Validar encabezados vacíos.
            for index, header in enumerate(headers, start=1):
                if not header.strip():
                    raise ValueError(
                        f"El encabezado de la columna {index} está vacío."
                    )

            # Validar encabezados duplicados.
            normalized_headers = [
                header.strip().casefold()
                for header in headers
            ]

            if len(normalized_headers) != len(set(normalized_headers)):
                raise ValueError("El archivo contiene encabezados duplicados.")

            record_count = 0

            # Validar registros.
            for row in reader:

                # Ignorar líneas completamente vacías.
                if not row:
                    continue

                if len(row) != len(headers):
                    raise ValueError(
                        f"Cantidad de campos incorrecta en la línea "
                        f"{reader.line_num}. "
                        f"Esperados: {len(headers)}. "
                        f"Encontrados: {len(row)}."
                    )

                record_count += 1

            return {
                "file_name": file_path.name,
                "headers": headers,
                "column_count": len(headers),
                "record_count": record_count,
                "valid": True
            }

    except UnicodeDecodeError as error:
        raise ValueError(
            "El archivo no tiene una codificación UTF-8 válida."
        ) from error

    except csv.Error as error:
        raise ValueError(
            f"Error en la estructura CSV: {error}"
        ) from error

# --------------------------------------------------
# PROCESAMIENTO MASIVO DE ARCHIVOS CSV
# --------------------------------------------------

def process_csv_directory(source_directory, connection):
    """
    Procesa todos los CSV válidos de una carpeta.

    - Selecciona la versión más reciente de cada tabla.
    - Evita importar versiones iguales o anteriores
      a la última importación exitosa.
    - Continúa aunque algún archivo falle.
    - Retorna un resumen de resultados.
    """

    logger = setup_logger()

    logger.info("========================================")
    logger.info("Inicio del procesamiento masivo.")
    logger.info(f"Carpeta origen: {source_directory}")

    # Asegurar que exista la tabla de historial.
    create_import_log_table(connection)

    # Detectar archivos y seleccionar la versión más reciente.
    selected_files, rejected_files = discover_csv_files(
        source_directory
    )

    logger.info(f"Archivos seleccionados: {len(selected_files)}")
    logger.warning(f"Archivos rechazados: {len(rejected_files)}")

    for rejected in rejected_files:
        logger.warning(
            f"Archivo rechazado: {rejected['file_name']} - "
            f"{rejected['reason']}"
        )

    results = []

    # Procesar cada archivo seleccionado.
    for file_info in selected_files:

        table_name = file_info["table_name"]
        file_name = file_info["file_name"]
        file_path = file_info["file_path"]
        timestamp = file_info["timestamp"]

        # Consultar la última importación exitosa
        # de esta tabla.
        query = """
            SELECT MAX(FILE_TIMESTAMP)
            FROM IMPORT_LOG
            WHERE TABLE_NAME = ?
              AND STATUS = ?
        """

        row = connection.execute(
            query,
            (table_name, STATUS_OK)
        ).fetchone()

        last_timestamp = row[0] if row else None

        # Si ya existe una versión igual o más reciente,
        # no importar el archivo.
        if last_timestamp and timestamp <= last_timestamp:

            message = (
                f"Versión omitida. Último timestamp exitoso: "
                f"{last_timestamp}"
            )

            register_import(
                connection,
                file_name,
                table_name,
                timestamp,
                0,
                STATUS_SKIPPED,
                message
            )

            connection.commit()

            results.append({
                "file_name": file_name,
                "table_name": table_name,
                "timestamp": timestamp,
                "status": STATUS_SKIPPED,
                "record_count": 0,
                "message": message
            })

            logger.warning(
                f"Archivo omitido: {file_name}. {message}"
            )

            continue

               
        # Importar archivo.
        try:
            result = import_csv_to_table(
                connection,
                file_path,
                table_name,
                timestamp
            )

            results.append({
                "file_name": file_name,
                "table_name": table_name,
                "timestamp": timestamp,
                "status": result["status"],
                "record_count": result["record_count"],
                "message": result["message"]
            })

            # Registrar resultado en el log.
            if result["status"] == STATUS_OK:
                logger.info(
                    f"Importación OK: {file_name} | "
                    f"Tabla: {table_name} | "
                    f"Registros: {result['record_count']}"
                )
            else:
                logger.error(
                    f"Importación ERROR: {file_name} | "
                    f"Motivo: {result['message']}"
                )

        except Exception as error:


            # Protección adicional para que un error
            # inesperado no detenga los demás archivos.
            connection.rollback()

            error_message = str(error)

            logger.exception(
                f"Error inesperado procesando {file_name}: {error_message}"
            )

            register_import(
                connection,
                file_name,
                table_name,
                timestamp,
                0,
                STATUS_ERROR,
                error_message
            )

            connection.commit()

            results.append({
                "file_name": file_name,
                "table_name": table_name,
                "timestamp": timestamp,
                "status": STATUS_ERROR,
                "record_count": 0,
                "message": error_message
            })

    # Preparar resumen.
    summary = {
        "selected_count": len(selected_files),
        "rejected_count": len(rejected_files),
        "ok_count": sum(
            item["status"] == STATUS_OK for item in results
        ),
        "error_count": sum(
            item["status"] == STATUS_ERROR for item in results
        ),
        "skipped_count": sum(
            item["status"] == STATUS_SKIPPED for item in results
        ),
        "results": results,
        "rejected_files": rejected_files
    }

    logger.info(
        f"Fin del procesamiento. "
        f"OK: {summary['ok_count']} | "
        f"ERROR: {summary['error_count']} | "
        f"SKIPPED: {summary['skipped_count']} | "
        f"RECHAZADOS: {summary['rejected_count']}"
    )

    logger.info("========================================")

    return summary



