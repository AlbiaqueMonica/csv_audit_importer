
from pathlib import Path
from tempfile import TemporaryDirectory

from config import build_database_path
from database import (
    connect_database,
    create_import_log_table,
    import_csv_to_table,
    close_database
)


with TemporaryDirectory() as temp_directory:

    folder = Path(temp_directory)

    # Crear base de datos temporal.
    database_path = build_database_path(
        str(folder),
        "TEST_DB"
    )

    connection = connect_database(database_path)

    try:

        create_import_log_table(connection)

        # Crear una tabla anterior con datos.
        connection.execute("""
            CREATE TABLE CES_CUSTOMERS (
                CUSTOMER_ID TEXT,
                CUSTOMER_NAME TEXT
            )
        """)

        connection.execute("""
            INSERT INTO CES_CUSTOMERS
            VALUES ('9999', 'DATO ANTERIOR')
        """)

        connection.commit()

        # ------------------------------------------
        # PRUEBA 1: IMPORTACIÓN CORRECTA
        # ------------------------------------------

        valid_csv = folder / "CES_CUSTOMERS_20261120103015.csv"

        valid_csv.write_text(
            "CUSTOMER_ID^CUSTOMER_NAME\n"
            "1001^JUAN PEREZ\n"
            "1002^ANA GOMEZ\n"
            "1003^LUIS LOPEZ\n",
            encoding="utf-8"
        )

        result = import_csv_to_table(
            connection,
            valid_csv,
            "CES_CUSTOMERS",
            "20261120103015"
        )

        print("\nPRUEBA 1 - IMPORTACIÓN CORRECTA")
        print(result)

        rows = connection.execute(
            "SELECT * FROM CES_CUSTOMERS ORDER BY CUSTOMER_ID"
        ).fetchall()

        for row in rows:
            print(tuple(row))

        # ------------------------------------------
        # PRUEBA 2: IMPORTACIÓN FALLIDA
        # ------------------------------------------

        invalid_csv = folder / "CES_CUSTOMERS_20261121103015.csv"

        invalid_csv.write_text(
            "CUSTOMER_ID^CUSTOMER_NAME\n"
            "2001^PEDRO\n"
            "2002\n",
            encoding="utf-8"
        )

        result = import_csv_to_table(
            connection,
            invalid_csv,
            "CES_CUSTOMERS",
            "20261121103015"
        )

        print("\nPRUEBA 2 - IMPORTACIÓN FALLIDA")
        print(result)

        rows = connection.execute(
            "SELECT * FROM CES_CUSTOMERS ORDER BY CUSTOMER_ID"
        ).fetchall()

        print("\nDATOS QUE SE CONSERVARON:")

        for row in rows:
            print(tuple(row))

        # ------------------------------------------
        # CONSULTAR HISTORIAL
        # ------------------------------------------

        print("\nHISTORIAL DE IMPORTACIONES:")

        logs = connection.execute("""
            SELECT FILE_NAME, TABLE_NAME, RECORD_COUNT,
                   STATUS, ERROR_MESSAGE
            FROM IMPORT_LOG
            ORDER BY ID
        """).fetchall()

        for log in logs:
            print(tuple(log))

    finally:
        close_database(connection)
