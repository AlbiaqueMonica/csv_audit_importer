# CES_AUDIT_IMPORTER — Importador masivo CSV a SQLite

## 1. Descripción

**CES_AUDIT_IMPORTER** es una herramienta de escritorio desarrollada en Python para importar de manera masiva archivos CSV a una base de datos SQLite.

El objetivo es procesar múltiples archivos CSV (10 a 50 o más), creando una tabla independiente por cada archivo lógico. La herramienta permite seleccionar gráficamente la carpeta de origen y la ubicación de la base de datos, sin modificar rutas dentro del código.

El nombre de la base de datos es configurable desde la interfaz gráfica. Por defecto se propone `CES_AUDIT`; el programa agrega automáticamente la extensión `.db`. Se pueden utilizar otros nombres para reutilizar el importador en distintos proyectos.

## 2. Entorno de desarrollo

| Componente | Configuración |
|---|---|
| Sistema operativo objetivo | Windows |
| Lenguaje | Python 3.13 o superior |
| Editor | Visual Studio Code |
| Interfaz gráfica | Tkinter |
| Motor de base de datos | SQLite |
| Acceso a SQLite | Módulo estándar `sqlite3` |
| Lectura de CSV | Módulo estándar `csv` |
| Dependencias externas | No requiere dependencias externas |

## 3. Estructura del proyecto

Ruta del proyecto:

```text
C:\QA\CES_AUDIT_IMPORTER
```

Estructura:

```text
CES_AUDIT_IMPORTER/
│
├── main.py
├── config.py
├── importer.py
├── database.py
├── logger.py
├── validate_import.py
├── README.md
│
├── logs/
└── reports/
```

Responsabilidades principales:

| Archivo / carpeta | Responsabilidad |
|---|---|
| `main.py` | Inicio de la aplicación e interfaz gráfica |
| `config.py` | Parámetros y constantes de configuración |
| `importer.py` | Detección y procesamiento de archivos CSV |
| `database.py` | Conexión SQLite, creación y actualización de tablas e historial |
| `logger.py` | Configuración del registro de ejecuciones |
| `validate_import.py` | Comparación de los CSV originales con los datos almacenados en SQLite |
| `logs/` | Archivos de log de la aplicación |
| `reports/` | Reportes de validación |

La base de datos se guarda en la ubicación elegida por el usuario desde la interfaz. No es obligatorio guardarla dentro de la carpeta del proyecto.

## 4. Interfaz gráfica

La interfaz permite seleccionar:

1. **Carpeta de origen:** ubicación de los archivos CSV que se desean procesar.
2. **Carpeta de destino:** ubicación donde se creará o abrirá la base SQLite.
3. **Nombre de la base de datos:** campo editable, con `CES_AUDIT` como valor predeterminado. La extensión `.db` se agrega automáticamente.

La pantalla incluye un botón para iniciar la importación, una barra de progreso y una grilla de resultados con el archivo, la tabla, la cantidad de registros y el estado del procesamiento.

El procesamiento se ejecuta en un hilo de trabajo para evitar que la interfaz quede bloqueada durante la importación.

## 5. Especificaciones de los archivos CSV

| Propiedad | Regla |
|---|---|
| Extensión | `.csv` |
| Separador de campos | `^` |
| Codificación | UTF-8 |
| Compatibilidad adicional | UTF-8 con BOM (`utf-8-sig`) |
| Encabezados | Primera fila |
| Tipos de columnas en SQLite | `TEXT` |

Los archivos originales se consideran archivos de entrada: el importador no debe modificarlos, eliminarlos ni renombrarlos.

### 5.1. Ejemplo de archivo

Nombre:

```text
CES_CLIENTES_20261119093020.csv
```

Contenido ilustrativo:

```text
CLI_ID^CUENTA_ID^CLI_NAME^UPDATE_DATE
000123^000456^Juan Pérez^2026-11-19
000124^000457^Ana Gómez^2026-11-19
```

La lectura respeta el delimitador `^`, la codificación indicada y los encabezados de la primera fila.

## 6. Identificación de archivos y nombres de tablas

Los archivos deben seguir esta convención:

```text
<NOMBRE_LOGICO>_<TIMESTAMP>.csv
```

El timestamp aparece al final del nombre y tiene exactamente 14 dígitos, con formato:

```text
YYYYMMDDHHMMSS
```

Ejemplo:

```text
CES_CLIENTES_20261119093020.csv
```

| Elemento | Valor |
|---|---|
| Nombre lógico | `CES_CLIENTES` |
| Timestamp | `20261119093020` |
| Tabla SQLite | `CES_CLIENTES` |

**El timestamp no forma parte del nombre de la tabla.** Esto permite reutilizar las consultas SQL entre ejecuciones aunque cambie el timestamp de los archivos.

### 6.1. Varias versiones del mismo archivo

Si la carpeta contiene más de una versión de un mismo nombre lógico, el importador selecciona la que tenga el timestamp más reciente.

Ejemplo:

```text
CES_CLIENTES_20261119093020.csv
CES_CLIENTES_20261120103015.csv
```

Ambos archivos corresponden a la tabla `CES_CLIENTES`. Se procesa la versión `20261120103015`; las versiones anteriores no generan tablas adicionales.

Los archivos cuyo nombre o timestamp no cumplen el formato esperado se rechazan y se informan en el resultado del procesamiento.

## 7. Reglas de actualización de la base de datos

El proceso realiza una actualización completa (*Full Refresh*) por tabla.

| Situación | Comportamiento |
|---|---|
| El CSV existe y la tabla no existe | Crear la tabla e importar los datos |
| El CSV existe y la tabla ya existe, con una versión más reciente | Reemplazar su contenido con los datos de la nueva versión |
| La nueva versión contiene más o menos registros | Reemplazar los registros anteriores por los de la nueva versión |
| El CSV no está presente en la carpeta | Conservar la tabla existente |
| El archivo tiene un error de lectura o importación | Conservar la versión anterior de la tabla y registrar el error |
| Hay varias versiones del mismo archivo | Seleccionar la versión con timestamp más reciente |
| La versión ya fue importada o es anterior a la última versión exitosa | No reemplazar la tabla; registrar `SKIPPED` |

La importación de cada tabla es transaccional. Si falla la carga, no deben quedar datos parcialmente importados ni perderse los datos de la versión anterior.

Un error en un archivo no debe interrumpir el procesamiento de los demás archivos.

### 7.1. Protección frente a versiones iguales o antiguas

El historial de importación permite identificar la última versión importada correctamente para cada tabla.

El proceso no permite que un archivo con timestamp igual o anterior al de la última importación exitosa reemplace la tabla. Estos casos se registran con estado `SKIPPED`.

Una importación registrada como `ERROR` no impide volver a intentar el mismo timestamp una vez corregido el archivo, porque el control de versiones toma como referencia la última importación exitosa.

### 7.2. Archivos CSV con encabezados y sin registros

Una extracción puede generar archivos CSV que contengan únicamente los encabezados, sin registros de datos.

Este escenario se considera válido y no un error de importación.

**Comportamiento actual:**

- El archivo se procesa normalmente.
- Se actualiza la estructura de la tabla, si corresponde.
- Se reemplaza el contenido anterior.
- La tabla queda con cero registros.
- El historial registra la importación con estado `OK` y cantidad de registros `0`.

**Mejora futura pendiente:**

Incorporar un estado `WARNING` para identificar las importaciones que finalizan correctamente, pero no contienen registros. El objetivo es diferenciar una extracción sin resultados de una importación con datos.

### 7.3. Archivos completamente vacíos (0 bytes) o sin encabezados

Un archivo completamente vacío, sin encabezados, no es una extracción válida para importar.

**Comportamiento actual:**

- El archivo se rechaza y se registra con estado `ERROR`.
- Se informa el motivo en `ERROR_MESSAGE`.
- La tabla existente no se reemplaza.
- Se conservan los datos de la última importación exitosa.

## 8. Tipos de datos: TEXT

Todas las columnas se crean con tipo `TEXT`, independientemente del contenido.

Esta decisión preserva los valores originales y evita conversiones involuntarias. Es especialmente importante para:

- CUIT y números de documento.
- Identificadores de clientes, cuentas y productos.
- Códigos con ceros a la izquierda.
- Códigos alfanuméricos.
- Fechas y timestamps.
- Importes y descuentos que puedan requerir tratamiento posterior.

SQLite permite realizar consultas, filtros, `JOIN`, `GROUP BY`, `DISTINCT` y otras operaciones sobre columnas `TEXT`.

Cuando se necesiten cálculos numéricos, los valores podrán convertirse explícitamente mediante `CAST`.

## 9. Tabla de control IMPORT_LOG

Se crea una tabla llamada `IMPORT_LOG` dentro de la misma base SQLite. Esta tabla conserva el historial de las ejecuciones y no se reemplaza durante las actualizaciones de las tablas de datos.

| Campo | Descripción |
|---|---|
| `ID` | Identificador de la operación |
| `FILE_NAME` | Nombre original del archivo CSV |
| `TABLE_NAME` | Nombre de la tabla destino |
| `FILE_TIMESTAMP` | Timestamp extraído del nombre del archivo |
| `IMPORT_DATE` | Fecha y hora de ejecución de la importación |
| `RECORD_COUNT` | Cantidad de registros importados; en errores o archivos omitidos puede ser `0` |
| `STATUS` | Resultado: `OK`, `ERROR` o `SKIPPED` |
| `ERROR_MESSAGE` | Detalle del error, si corresponde |

El historial permite conocer qué versión de cada archivo alimentó las tablas, cuándo se realizó la importación y qué archivos fueron rechazados o salteados.

Consulta de ejemplo:

```sql
SELECT *
FROM IMPORT_LOG
ORDER BY IMPORT_DATE DESC;
```

## 10. Logs de ejecución

El proyecto registra información de las ejecuciones en la carpeta `logs/`, en el archivo `importer.log`.

El log permite consultar eventos como:

- Inicio del proceso y carpeta de origen.
- Archivos seleccionados y rechazados.
- Archivos omitidos (`SKIPPED`).
- Importaciones exitosas (`OK`).
- Errores de lectura o importación (`ERROR`).
- Resumen final del procesamiento.

## 11. Validación de la importación

El módulo `validate_import.py` permite comparar los archivos CSV originales con los datos almacenados en SQLite.

La validación contempla:

- Encabezados y orden de las columnas.
- Cantidad de registros.
- Valores de los registros, fila por fila.
- Equivalencia entre campos vacíos del CSV y valores `NULL` de SQLite.

El módulo utiliza el historial `IMPORT_LOG` para identificar el archivo correspondiente a la última importación exitosa de cada tabla.

El reporte se genera en la carpeta `reports/`, con el nombre `validation_report.txt`.

La validación es independiente del proceso de importación y no modifica la base de datos.

## 12. Consultas posteriores

Los nombres estables de las tablas permiten reutilizar consultas SQL entre distintas ejecuciones.

Ejemplo ilustrativo:

```sql
SELECT
    A.ACCOUNT_ID,
    C.CUSTOMER_ID,
    C.CUSTOMER_NAME
FROM CES_DT A
INNER JOIN CES_CD C
    ON A.CUSTOMER_ID = C.CUSTOMER_ID;
```

El ejemplo supone que las columnas indicadas existen en los archivos correspondientes.

## 13. Pruebas realizadas

Durante las pruebas funcionales se verificaron los siguientes escenarios:

- Importación de múltiples archivos CSV.
- Importación inicial y creación de tablas.
- Reejecución del mismo archivo: registro `SKIPPED` sin duplicar datos.
- Archivo con timestamp anterior: registro `SKIPPED` y conservación de la tabla.
- Selección de la versión más reciente cuando existen varios archivos del mismo nombre lógico.
- Actualización de la tabla mediante *Full Refresh*.
- Cambio en la estructura de columnas.
- Archivo con cantidad incorrecta de campos: registro `ERROR` y conservación de los datos anteriores.
- Reintento exitoso de un archivo previamente registrado como `ERROR`, luego de corregirlo.
- Rechazo de nombres de archivo o timestamps inválidos.
- Carpeta sin archivos CSV.
- CSV con encabezados y sin registros: importación `OK` y tabla con cero registros.
- CSV completamente vacío (0 bytes): registro `ERROR` y conservación de los datos anteriores.
- Registro de ejecuciones en `IMPORT_LOG` y en el archivo de log.
- Comparación de los CSV originales con SQLite mediante `validate_import.py`.

### 13.1. Resultado de la validación de una extracción real

En una prueba de validación de una extracción real se compararon 33 tablas y 8.273 registros.

| Resultado | Cantidad |
|---|---:|
| Tablas evaluadas | 33 |
| Tablas correctas | 33 |
| Tablas con diferencias | 0 |

La comparación confirmó coincidencia de encabezados, cantidades y contenido fila por fila.

## 14. Mejoras futuras

- Incorporar el estado `WARNING` para archivos con encabezados pero sin registros.
- Mejorar el mensaje de la interfaz cuando la carpeta seleccionada no contiene archivos CSV.

Estas mejoras no forman parte del comportamiento implementado actualmente.

## 15. Criterio general de diseño

La prioridad del proyecto es mantener una base de datos consistente, con nombres de tablas estables, trazabilidad de las versiones importadas y protección de los datos ante errores.

Los archivos CSV originales se consideran archivos de entrada: el importador no debe modificarlos, eliminarlos ni renombrarlos.

---

**Proyecto:** CES_AUDIT_IMPORTER — Importador masivo CSV a SQLite  
**Ruta de desarrollo:** `C:\QA\CES_AUDIT_IMPORTER`  
**Base de datos predeterminada:** `CES_AUDIT.db` (nombre configurable)  
**Estado:** aplicación implementada y pruebas funcionales principales completadas.
