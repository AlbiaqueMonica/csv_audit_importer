
"""
Módulo de detección y selección de archivos CSV.
"""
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

