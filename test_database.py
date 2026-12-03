
from config import build_database_path, DEFAULT_DB_NAME
from database import (
    connect_database,
    create_import_log_table,
    get_existing_tables,
    close_database
)

# Carpeta temporal para la prueba.
destination = r"C:\QA\CES_AUDIT_IMPORTER"

# Construir la ruta de la base.
database_path = build_database_path(
    destination,
    DEFAULT_DB_NAME
)

connection = None

try:
    # Abrir o crear la base.
    connection = connect_database(database_path)

    print("Conexión establecida correctamente.")

    # Crear tabla de historial.
    create_import_log_table(connection)

    print("Tabla IMPORT_LOG verificada.")

    # Consultar tablas existentes.
    tables = get_existing_tables(connection)

    print("\nTablas existentes:")

    for table in tables:
        print(f"- {table}")

finally:
    if connection:
        close_database(connection)
        print("\nConexión cerrada.")

print("\nPrueba finalizada.")
