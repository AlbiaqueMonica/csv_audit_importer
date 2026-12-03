
from pathlib import Path
from tempfile import TemporaryDirectory

from importer import discover_csv_files


with TemporaryDirectory() as temp_directory:

    folder = Path(temp_directory)

    # Crear archivos de prueba.
    test_files = [
        "CES_CRD_DBT_20261119093020.csv",
        "CES_CRD_DBT_20261120103015.csv",
        "CES_CUST_20261120120000.csv",
        "CES_CUST_20261121100000.csv",
        "ARCHIVO_SIN_TIMESTAMP.csv",
        "CES_TEST_20261340120000.csv"
    ]

    for filename in test_files:
        (folder / filename).touch()

    # Ejecutar detección.
    selected, rejected = discover_csv_files(temp_directory)

    print("\nARCHIVOS SELECCIONADOS:")

    for item in selected:
        print(
            f"{item['file_name']} "
            f"-> Tabla: {item['table_name']} "
            f"-> Timestamp: {item['timestamp']}"
        )

    print("\nARCHIVOS RECHAZADOS:")

    for item in rejected:
        print(f"{item['file_name']} -> {item['reason']}")

    print("\nCantidad seleccionados:", len(selected))
    print("Cantidad rechazados:", len(rejected))
