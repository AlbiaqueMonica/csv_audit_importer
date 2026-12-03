# CSV_AUDIT_IMPORTER -- Importador masivo CSV a SQLite

## 1. Descripción

CES_AUDIT_IMPORTER es una herramienta de escritorio desarrollada en Python para
importar de manera masiva archivos CSV a una base de datos SQLite.

El objetivo es procesar entre 10 y 50 archivos CSV (o más), creando una
tabla independiente por cada archivo lógico. La herramienta permitirá
seleccionar gráficamente la carpeta de origen y la ubicación de la base
de datos, sin necesidad de modificar rutas dentro del código.

El nombre de la base de datos será configurable desde la interfaz gráfica. Por defecto se propondrá **`CES_AUDIT.db`**, pero podrá utilizarse otro nombre para otros proyectos. 

Esto permite reutilizar el importador en distintos proyectos, cambiando solamente los parámetros desde la pantalla.

## 2. Entorno de desarrollo

  Componente                   Configuración
  ---------------------------- -------------------------------
  Sistema operativo objetivo   Windows
  Lenguaje                     Python 3.13 o superior
  Editor                       Visual Studio Code
  Interfaz gráfica             Tkinter
  Motor de base de datos       SQLite
  Acceso a SQLite              Módulo estándar `sqlite3`
  Lectura de CSV               Módulo estándar `csv`
  Dependencias externas        Ninguna prevista inicialmente

Tkinter fue probado en el entorno de desarrollo y funciona
correctamente.

## 3. Estructura del proyecto

Ruta actual del proyecto:

``` text
C:\QA\CES_AUDIT_IMPORTER
```

Estructura prevista:

``` text
CES_AUDIT_IMPORTER/
│
├── main.py
├── config.py
├── importer.py
├── database.py
├── logger.py
├── README.md
│
└── logs/
```

Responsabilidades:

  Archivo         Responsabilidad
  --------------- ----------------------------------------------------
  `main.py`       Inicio de la aplicación e interfaz gráfica
  `config.py`     Parámetros y constantes de configuración
  `importer.py`   Detección, lectura y procesamiento de archivos CSV
  `database.py`   Creación y actualización de tablas SQLite
  `logger.py`     Registro de ejecuciones y errores
  `logs/`         Archivos de log de la aplicación

La base se ubicará en la ruta elegida por el usuario desde la interfaz. No es obligatorio guardarla dentro de la carpeta del proyecto.

## 4. Selección de carpetas desde la interfaz

La interfaz gráfica permitirá seleccionar:

1.  **Carpeta de origen:** ubicación de los archivos CSV.
2.  **Base de datos de destino:** ubicación donde se creará o abrirá la BD.

El nombre de la base de datos será por defecto `CES_AUDIT.db`pero el usuario
podrá cambiarlo desde la interfaz.Podrá escribir otro nombre, por ejemplo CUSTOMER_DATA o TEST_DB. El programa agregará automáticamente .db.

La pantalla incluirá un botón para iniciar la importación y un área de
resultados que muestre el estado de cada archivo procesado.

## 5. Especificaciones de los archivos CSV

  Propiedad                     Regla
  ----------------------------- -----------------------------
  Extensión                     `.csv`
  Separador de campos           `^`
  Codificación                  UTF-8
  Compatibilidad adicional      UTF-8 con BOM (`UTF-8-SIG`)
  Encabezados                   Primera fila
  Tipos de columnas en SQLite   `TEXT`

Los archivos originales no deben modificarse ni renombrarse para
realizar la importación.

### 5.1. Ejemplo de archivo

Nombre:

``` text
CES_CLIENTES_20261119093020.csv
```

Ejemplo de contenido:

``` text
CLI_ID^CUENTA_ID^CLI_NAME^UPDATE_DATE
000123^000456^Juan Pérez^2026-11-19
000124^000457^Ana Gómez^2026-11-19
```

La lectura debe respetar el delimitador `^`, la codificación indicada y
los encabezados de la primera fila.

## 6. Identificación de archivos y nombres de tablas

Todos los archivos siguen la convención de nombre:

``` text
<NOMBRE_LOGICO>_<TIMESTAMP>.csv
```

El timestamp aparece al final del nombre y tiene siempre exactamente 14
dígitos:

``` text
YYYYMMDDHHMMSS
```

Ejemplo:

``` text
CES_CLIENTES_20261119093020.csv
```

  Elemento        Valor
  --------------- ------------------
  Nombre lógico   `CES_CLIENTES`
  Timestamp       `20261119093020`
  Tabla SQLite    `CES_CLIENTES`

**El timestamp no formará parte del nombre de la tabla.**

De esta manera, las consultas SQL podrán reutilizarse entre ejecuciones
aunque cambie el timestamp de los archivos.

### 6.1. Varias versiones del mismo archivo

Si la carpeta contiene más de una versión de un mismo nombre lógico, el
importador seleccionará la que tenga el timestamp más reciente.

Ejemplo:

``` text
CES_CLIENTES_20261119093020.csv
CES_CLIENTES_20261120103015.csv
```

Ambos archivos corresponden a la tabla `CES_CLIENTES`. Se importará la
versión `20261120103015`.

Las versiones anteriores no generarán tablas adicionales.

## 7. Reglas de actualización de la base de datos

El proceso será de actualización completa (*Full Refresh*) por tabla.

  -----------------------------------------------------------------------
  Situación                           Comportamiento esperado
  ----------------------------------- -----------------------------------
  El CSV existe y la tabla no existe  Crear la tabla e importar los datos

  El CSV existe y la tabla ya existe  Reemplazar su contenido con la
                                      nueva versión

  La nueva versión contiene más       La tabla queda con los registros de
  registros                           la nueva versión

  La nueva versión contiene menos     Se reemplazan los anteriores por
  registros                           los nuevos

  El CSV no está presente en la       Conservar la tabla existente
  carpeta                             

  El archivo tiene un error de        Conservar la versión anterior de la
  lectura o importación               tabla y registrar el error

  Hay varias versiones del mismo      Seleccionar el timestamp más
  archivo                             reciente
  -----------------------------------------------------------------------

La importación de cada tabla deberá realizarse de forma transaccional.
Si falla la carga de una tabla, no deberá quedar una versión
parcialmente importada.

Un error en un archivo no deberá interrumpir el procesamiento de los
demás archivos.

### 7.1. Protección frente a versiones antiguas

El historial de importación permitirá identificar la última versión
importada correctamente para cada tabla.

El proceso no deberá permitir que una versión más antigua reemplace una
versión más reciente que ya se haya importado.

## 8. Tipos de datos: TEXT

Todas las columnas se crearán inicialmente con tipo `TEXT`,
independientemente del contenido.

Esta decisión busca preservar los valores originales y evitar
conversiones involuntarias.

Es especialmente importante para:

-   CUIT y números de documento.
-   Identificadores de clientes, cuentas y productos.
-   Códigos con ceros a la izquierda.
-   Códigos alfanuméricos.
-   Fechas y timestamps.
-   Importes y descuentos que puedan requerir tratamiento posterior.

SQLite permite realizar consultas, filtros, `JOIN`, `GROUP BY`,
`DISTINCT` y otras operaciones sobre columnas `TEXT`.

Cuando se necesiten cálculos numéricos, se podrán convertir los valores
explícitamente mediante `CAST`. Para comparar fechas como texto de forma
cronológica, se deberán utilizar formatos consistentes y ordenables, por
ejemplo `YYYY-MM-DD`.

## 9. Tabla de control IMPORT_LOG

Se creará una tabla llamada `IMPORT_LOG` dentro de la misma base
`CES_AUDIT.db`.

Esta tabla conservará el historial de las ejecuciones y no será
reemplazada durante las actualizaciones de las tablas de datos.

Campos previstos:

  Campo              Descripción
  ------------------ ---------------------------------------------
  `ID`               Identificador de la operación
  `FILE_NAME`        Nombre original del archivo CSV
  `TABLE_NAME`       Nombre de la tabla destino
  `FILE_TIMESTAMP`   Timestamp extraído del nombre del archivo
  `IMPORT_DATE`      Fecha y hora de ejecución de la importación
  `RECORD_COUNT`     Cantidad de registros importados
  `STATUS`           Resultado: `OK`, `ERROR` o `SKIPPED`
  `ERROR_MESSAGE`    Detalle del error, si corresponde

El historial permitirá conocer qué versión de cada archivo alimentó las
tablas y cuándo se realizó cada importación.

Ejemplo de consulta:

``` sql
SELECT *
FROM IMPORT_LOG
ORDER BY IMPORT_DATE DESC;
```

## 10. Validaciones y controles previstos

El importador deberá contemplar, como mínimo, los siguientes controles:

-   Verificar que la carpeta de origen exista y sea accesible.
-   Verificar que la base de datos pueda crearse o abrirse en la
    ubicación seleccionada.
-   Detectar archivos con extensión `.csv`.
-   Validar el formato del nombre y el timestamp de 14 dígitos.
-   Detectar nombres lógicos duplicados y seleccionar la versión más
    reciente.
-   Leer los archivos con UTF-8 y contemplar UTF-8 con BOM.
-   Validar la presencia de encabezados.
-   Detectar encabezados vacíos o duplicados.
-   Controlar inconsistencias en la cantidad de columnas de los
    registros.
-   Informar la cantidad de registros importados.
-   Registrar errores sin interrumpir los demás archivos.
-   Conservar la tabla anterior cuando una nueva importación falle.
-   Evitar que una versión más antigua reemplace una versión más
    reciente.

Si cambia la estructura de columnas de un archivo, la estructura de su
tabla SQLite deberá actualizarse para reflejar los nuevos encabezados,
sin afectar las demás tablas.

## 11. Consultas posteriores

Los nombres estables de las tablas permitirán reutilizar consultas SQL
entre distintas ejecuciones.

Ejemplo ilustrativo:

``` sql
SELECT
    A.ACCOUNT_ID,
    C.CUSTOMER_ID,
    C.CUSTOMER_NAME
FROM CES_ACC_DBT A
INNER JOIN CES_CRD_DBT C
    ON A.CUSTOMER_ID = C.CUSTOMER_ID;
```

El ejemplo supone que las columnas indicadas existen en los archivos
correspondientes.

La actualización de los datos no deberá cambiar los nombres lógicos de
las tablas.

## 12. Plan de desarrollo

El desarrollo se realizará por etapas, probando cada módulo antes de
continuar.

1.  **Configuración e interfaz gráfica:** selección de origen y destino.
2.  **Procesamiento de archivos:** detección de CSV, nombres lógicos,
    timestamps, codificación y encabezados.
3.  **Importación SQLite:** creación y actualización transaccional de
    tablas.
4.  **Control y trazabilidad:** tabla `IMPORT_LOG`, estadísticas y
    manejo de errores.
5.  **Pruebas y distribución:** pruebas funcionales, casos de error y
    preparación para ejecutar en Windows.

## 13. Casos de prueba iniciales

Se deberán preparar archivos de prueba para verificar:

-   Importación de un CSV válido.
-   Importación de varios CSV con estructuras diferentes.
-   Separador `^` y encabezados en primera fila.
-   Lectura de UTF-8 y UTF-8 con BOM.
-   Conservación de ceros a la izquierda.
-   Dos o más versiones del mismo archivo.
-   Reemplazo de una tabla con una versión más reciente.
-   Rechazo o salteo de una versión más antigua.
-   Archivo con encabezados vacíos o duplicados.
-   Registro con cantidad incorrecta de columnas.
-   Archivo vacío o sin encabezados.
-   Error de lectura o escritura.
-   CSV ausente en una ejecución posterior.
-   Cambio en la estructura de columnas.
-   Verificación del historial en `IMPORT_LOG`.
-   Confirmación de que un error no deja una tabla parcialmente
    actualizada.

## 14. Criterio general de diseño

La prioridad del proyecto es mantener una base de datos consistente, con
nombres de tablas estables, trazabilidad de las versiones importadas y
protección de los datos ante errores.

Los archivos CSV originales se consideran archivos de entrada: el
importador no deberá modificarlos, eliminarlos ni renombrarlos.

------------------------------------------------------------------------

**Proyecto:** CES_AUDIT -- Importador masivo CSV a SQLite\
**Ruta de desarrollo actual:** `C:\QA\CES_AUDIT_IMPORTER`\
**Base de datos:** `CES_AUDIT.db`\
**Estado:** especificación funcional inicial documentada; desarrollo
modular pendiente.
