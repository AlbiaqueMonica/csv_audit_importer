
from pathlib import Path
from tempfile import TemporaryDirectory

from importer import inspect_csv_file


with TemporaryDirectory() as temp_directory:

    folder = Path(temp_directory)

    # Caso 1: CSV correcto.
    valid_file = folder / "CES_CUSTOMERS_20261120103015.csv"

    valid_file.write_text(
        "CUSTOMER_ID^CUSTOMER_NAME^DOCUMENT_NUMBER\n"
        "1001^JUAN PEREZ^00123456\n"
        "1002^ANA GOMEZ^00987654\n"
        "1003^LUIS LOPEZ^00001234\n",
        encoding="utf-8"
    )

    # Caso 2: Encabezados duplicados.
    duplicate_file = folder / "DUPLICATE.csv"

    duplicate_file.write_text(
        "CUSTOMER_ID^customer_id^NAME\n"
        "1001^1001^JUAN\n",
        encoding="utf-8"
    )

    # Caso 3: Cantidad de campos incorrecta.
    invalid_row_file = folder / "INVALID_ROW.csv"

    invalid_row_file.write_text(
        "ID^NAME^DOCUMENT\n"
        "1001^JUAN^12345\n"
        "1002^ANA\n",
        encoding="utf-8"
    )

    # Ejecutar pruebas.
    test_files = [
        valid_file,
        duplicate_file,
        invalid_row_file
    ]

    for file_path in test_files:

        print(f"\nArchivo: {file_path.name}")

        try:
            result = inspect_csv_file(file_path)

            print("Estado: OK")
            print("Columnas:", result["headers"])
            print("Cantidad de columnas:", result["column_count"])
            print("Cantidad de registros:", result["record_count"])

        except ValueError as error:
            print("Estado: ERROR")
            print("Motivo:", error)
