
from config import (
    DEFAULT_DB_NAME,
    normalize_database_name,
    build_database_path,
    FILE_NAME_PATTERN
)

print("Base por defecto:", normalize_database_name(DEFAULT_DB_NAME))

print("Nombre personalizado:", normalize_database_name("CRM_AUDIT"))

print(
    "Ruta completa:",
    build_database_path(r"C:\QA\DATABASES", "CUSTOMER_DATA")
)

# Prueba de identificación del archivo CSV
filename = "CES_CRD_DBT_20261119093020"

match = FILE_NAME_PATTERN.match(filename)

if match:
    print("Tabla:", match.group("table_name"))
    print("Timestamp:", match.group("timestamp"))
else:
    print("Nombre de archivo inválido.")
