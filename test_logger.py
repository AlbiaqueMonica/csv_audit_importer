
from logger import setup_logger

logger = setup_logger()

logger.info("Aplicación iniciada.")
logger.info("Prueba de importación correcta.")
logger.warning("Prueba de advertencia.")
logger.error("Prueba de error.")

print("Prueba de logger finalizada.")
print("Revisar carpeta logs/importer.log")
