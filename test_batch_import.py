
from pathlib import Path
from tempfile import TemporaryDirectory

from config import build_database_path, STATUS_OK
from database import (
    connect_database,
    create_import_log_table,
    register_import,
    close_database
)
from importer import process_csv_directory


with TemporaryDirectory() as temp_directory:

    folder = Path(temp_directory)
    csv_folder = folder / "CSV"
    csv_folder.mkdir()

    # Crear base de prueba.
    database_path = build_database_path(
        str(folder),
        "BATCH_TEST"
    )

    connection = connect_database(database_path)

    try:

        create_import_log_table(connection)

        # ------------------------------------------
        # PREPARAR HISTORIAL PREVIO
        # ------------------------------------------

        # Simular una importación exitosa anterior.
        register_import(
            connection,
            "CES_CUSTOMERS_20261202100000.csv",
            "CES_CUSTOMERS",
            "20261202100000",
            1,
            STATUS_OK
        )

        # Crear tabla con datos anteriores.
        connection.execute("""
            CREATE TABLE CES_CUSTOMERS (
                CUSTOMER_ID TEXT,
                CUSTOMER_NAME TEXT
            )
        """)

        connection.execute("""
            INSERT INTO CES_CUSTOMERS
            VALUES ('9999', 'DATO ORIGINAL')
        """)

        connection.commit()

        # ------------------------------------------
        # CREAR ARCHIVOS CSV DE PRUEBA
        # ------------------------------------------

        # 1. Versión antigua: debe ser SKIPPED.
        (csv_folder / "CES_CUSTOMERS_20261201100000.csv").write_text(
            "CUSTOMER_ID^CUSTOMER_NAME\n"
            "1001^JUAN\n",
            encoding="utf-8"
        )

        # 2. Archivo nuevo: debe importarse.
        (csv_folder / "CES_ORDERS_20261203100000.csv").write_text(
            "ORDER_ID^CUSTOMER_ID\n"
            "5001^1001\n"
            "5002^1002\n",
            encoding="utf-8"
        )

        # 3. Archivo con error: debe fallar.
        (csv_folder / "CES_PRODUCTS_20261203110000.csv").write_text(
            "PRODUCT_ID^DESCRIPTION\n"
            "P001^PRODUCTO A\n"
            "P002\n",
            encoding="utf-8"
        )

        # 4. Otro archivo nuevo: debe importarse
        # aunque el anterior haya fallado.
        (csv_folder / "CES_SERVICES_20261203120000.csv").write_text(
            "SERVICE_ID^DESCRIPTION\n"
            "S001^INTERNET\n",
            encoding="utf-8"
        )

        # 5. Nombre inválido.
        (csv_folder / "ARCHIVO_INVALIDO.csv").write_text(
            "ID^DESCRIPTION\n"
            "1^TEST\n",
            encoding="utf-8"
        )

        # ------------------------------------------
        # EJECUTAR PROCESAMIENTO MASIVO
        # ------------------------------------------

        summary = process_csv_directory(
            str(csv_folder),
            connection
        )

        print("\nRESULTADOS POR ARCHIVO:")

        for item in summary["results"]:
            print(
                item["file_name"],
                "->",
                item["status"],
                "-> Registros:",
                item["record_count"],
                "->",
                item["message"]
            )

        print("\nARCHIVOS RECHAZADOS:")

        for item in summary["rejected_files"]:
            print(item["file_name"], "->", item["reason"])

        print("\nRESUMEN GENERAL:")
        print("Seleccionados:", summary["selected_count"])
        print("Rechazados:", summary["rejected_count"])
        print("OK:", summary["ok_count"])
        print("ERROR:", summary["error_count"])
        print("SKIPPED:", summary["skipped_count"])

        # ------------------------------------------
        # VERIFICAR QUE EL SKIPPED NO MODIFICÓ DATOS
        # ------------------------------------------

        rows = connection.execute(
            "SELECT * FROM CES_CUSTOMERS"
        ).fetchall()

        print("\nDATOS DE CES_CUSTOMERS:")

        for row in rows:
            print(tuple(row))

    finally:
        close_database(connection)

    print("\nPrueba finalizada.")
