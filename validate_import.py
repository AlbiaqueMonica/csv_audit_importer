import csv
import sqlite3
from pathlib import Path
from itertools import zip_longest
from datetime import datetime

# --------------------------------------------------
# CONFIGURACION
# --------------------------------------------------

DATABASE_PATH = Path(r"C:\QA\CES\CES_AUDIT_NUEVA.db")
SOURCE_DIRECTORY = Path(r"C:\QA\extractor2-12")

REPORT_DIRECTORY = Path(__file__).parent / "reports"
REPORT_PATH = REPORT_DIRECTORY / "validation_report.txt"

CSV_ENCODING = "utf-8-sig"
CSV_DELIMITER = "^"

SENTINEL = object()


# --------------------------------------------------
# FUNCIONES AUXILIARES
# --------------------------------------------------


def quote_identifier(identifier):
    """Protege nombres de tablas y columnas para SQL."""
    return '"' + identifier.replace('"', '""') + '"'


def get_imported_files(connection):
    """
    Obtiene el último archivo importado correctamente
    para cada tabla, según IMPORT_LOG.
    """

    query = """
        SELECT TABLE_NAME, FILE_NAME, FILE_TIMESTAMP
        FROM IMPORT_LOG
        WHERE STATUS = 'OK'
        ORDER BY TABLE_NAME, FILE_TIMESTAMP DESC, ID DESC
    """

    cursor = connection.execute(query)

    imported_files = {}

    for table_name, file_name, timestamp in cursor:
        if table_name not in imported_files:
            imported_files[table_name] = {
                "file_name": file_name,
                "timestamp": timestamp,
            }

    return imported_files


def get_table_columns(connection, table_name):
    """Devuelve los nombres de columnas de una tabla SQLite."""

    query = f"PRAGMA table_info({quote_identifier(table_name)})"

    return [row[1] for row in connection.execute(query).fetchall()]


def table_exists(connection, table_name):
    """Comprueba si existe una tabla en SQLite."""

    query = """
        SELECT COUNT(*)
        FROM sqlite_master
        WHERE type = 'table'
          AND name = ?
    """

    return connection.execute(query, (table_name,)).fetchone()[0] > 0


# --------------------------------------------------
# VALIDACION DE UNA TABLA
# --------------------------------------------------


def validate_table(connection, table_name, file_name):

    result = {
        "table": table_name,
        "file": file_name,
        "status": "OK",
        "csv_count": 0,
        "db_count": 0,
        "row_differences": 0,
        "details": [],
    }

    file_path = SOURCE_DIRECTORY / file_name

    if not file_path.exists():
        result["status"] = "ERROR"
        result["details"].append(f"No se encontró el archivo: {file_path}")
        return result

    if not table_exists(connection, table_name):
        result["status"] = "ERROR"
        result["details"].append("La tabla no existe en SQLite.")
        return result

    # Obtener encabezados del CSV
    with open(file_path, "r", encoding=CSV_ENCODING, newline="") as csv_file:

        reader = csv.reader(csv_file, delimiter=CSV_DELIMITER)

        csv_header = next(reader, None)

        if csv_header is None:
            result["status"] = "ERROR"
            result["details"].append("El archivo CSV está vacío.")
            return result

        db_header = get_table_columns(connection, table_name)

        # Comparar estructura
        if csv_header != db_header:
            result["status"] = "ERROR"
            result["details"].append(
                "Los encabezados o el orden de columnas no coinciden."
            )
            result["details"].append(f"CSV: {csv_header}")
            result["details"].append(f"SQLite: {db_header}")

        # Contar registros SQLite
        db_count_query = f"SELECT COUNT(*) FROM {quote_identifier(table_name)}"

        result["db_count"] = connection.execute(db_count_query).fetchone()[0]

        # Si la estructura coincide, comparar contenido
        if csv_header == db_header:

            db_query = f"SELECT * FROM {quote_identifier(table_name)} " "ORDER BY rowid"

            db_cursor = connection.execute(db_query)

            for row_number, (csv_row, db_row) in enumerate(
                zip_longest(reader, db_cursor, fillvalue=SENTINEL), start=1
            ):

                if csv_row is not SENTINEL:
                    result["csv_count"] += 1

                if db_row is not SENTINEL:
                    result["db_count"] += 0
                    # El total de SQLite ya fue obtenido con COUNT(*)

                if csv_row is SENTINEL:
                    result["row_differences"] += 1

                    if len(result["details"]) < 10:
                        result["details"].append(
                            f"Fila {row_number}: registro adicional en SQLite."
                        )

                    continue

                if db_row is SENTINEL:
                    result["row_differences"] += 1

                    if len(result["details"]) < 10:
                        result["details"].append(
                            f"Fila {row_number}: registro faltante en SQLite."
                        )

                    continue

                if tuple(csv_row) != tuple(
                    "" if value is None else str(value) for value in db_row
                ):

                    result["row_differences"] += 1

                    if len(result["details"]) < 10:

                        differences = []

                        for column, csv_value, db_value in zip(
                            csv_header, csv_row, db_row
                        ):

                            sqlite_value = "" if db_value is None else str(db_value)

                            if csv_value != sqlite_value:
                                differences.append(
                                    f"{column}: CSV='{csv_value}' "
                                    f"SQLite='{sqlite_value}'"
                                )

                        result["details"].append(
                            f"Fila {row_number}: " + "; ".join(differences)
                        )

        else:
            # Si los encabezados no coinciden, contar igualmente el CSV.
            result["csv_count"] = sum(1 for _ in reader)

    # Comparar cantidades
    if result["csv_count"] != result["db_count"]:
        result["status"] = "ERROR"
        result["details"].append(
            f"Cantidad diferente: CSV={result['csv_count']} "
            f"SQLite={result['db_count']}"
        )

    if result["row_differences"] > 0:
        result["status"] = "ERROR"
        result["details"].append(f"Filas con diferencias: {result['row_differences']}")

    return result


# --------------------------------------------------
# PROCESO GENERAL
# --------------------------------------------------


def main():

    print("\nCES AUDIT - VALIDACION DE IMPORTACION")
    print("-------------------------------------")

    if not DATABASE_PATH.exists():
        print(f"ERROR: No existe la base: {DATABASE_PATH}")
        return

    if not SOURCE_DIRECTORY.exists():
        print(f"ERROR: No existe la carpeta: {SOURCE_DIRECTORY}")
        return

    connection = sqlite3.connect(f"file:{DATABASE_PATH.as_posix()}?mode=ro", uri=True)

    try:

        imported_files = get_imported_files(connection)

        results = []

        print(f"\nTablas encontradas en IMPORT_LOG: {len(imported_files)}")
        print("\nIniciando validacion...\n")

        for table_name, file_info in imported_files.items():

            result = validate_table(connection, table_name, file_info["file_name"])

            results.append(result)

            print(
                f"{table_name:<45} {result['status']:<6} "
                f"CSV: {result['csv_count']:<6} "
                f"SQLite: {result['db_count']}"
            )

        ok_count = sum(1 for result in results if result["status"] == "OK")

        error_count = len(results) - ok_count

        # Crear carpeta de reportes si no existe
        REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

        # Generar reporte
        report_lines = [
            "CES AUDIT - REPORTE DE VALIDACION",
            f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Base de datos: {DATABASE_PATH}",pyt
            f"Carpeta CSV: {SOURCE_DIRECTORY}",
            "",
            f"Tablas evaluadas: {len(results)}",
            f"Correctas: {ok_count}",
            f"Con errores: {error_count}",
            "",
            "=" * 80,
            "",
        ]

        for result in results:

            report_lines.append(f"Tabla: {result['table']}")

            report_lines.append(f"Archivo: {result['file']}")

            report_lines.append(f"Estado: {result['status']}")

            report_lines.append(f"Registros CSV: {result['csv_count']}")

            report_lines.append(f"Registros SQLite: {result['db_count']}")

            report_lines.append(f"Filas diferentes: {result['row_differences']}")

            if result["details"]:
                report_lines.append("Detalle:")

                for detail in result["details"]:
                    report_lines.append(f"  - {detail}")

            report_lines.append("-" * 80)

        REPORT_PATH.write_text("\n".join(report_lines), encoding="utf-8")

        print("\n-------------------------------------")
        print(f"Tablas evaluadas: {len(results)}")
        print(f"Correctas: {ok_count}")
        print(f"Con errores: {error_count}")
        print(f"\nReporte generado: {REPORT_PATH}")

    finally:
        connection.close()


if __name__ == "__main__":
    main()
