# Transactions Summary ETL

## Descripción

Pipeline ETL batch desarrollado en Python para procesar transacciones con tarjeta desde un archivo JSONL y generar un resumen diario de transacciones aprobadas por BIN en formato Parquet.

## Tecnologías

- Python 3.14.7
- Pandas: manipulación, transformación y agregación de datos.
- PyArrow: lectura y escritura de archivos Parquet.
- Pytest: pruebas automatizadas.

Las dependencias se encuentran definidas en `requirements.txt`.

## Estructura del proyecto

```text
transactions-summary-etl/
├── inputs/
│   ├── .gitkeep
│   └── transactions_50k.jsonl       # Archivo de entrada local
├── outputs/
│   ├── .gitkeep
│   └── transactions_summary.parquet
├── src/
│   ├── __init__.py
│   └── main.py
├── tests/
│   └── test_pipeline.py
├── .gitignore
├── .python-version
├── requirements.txt
└── README.md
```

## Instalación y ejecución

### 1. Clonar el repositorio

```bash
git clone URL_DEL_REPOSITORIO
cd transactions-summary-etl
```


### 2. Preparar los datos de entrada

Descomprimir el archivo original suministrado con la prueba técnica y ubicarlo en la siguiente ruta:

```text
inputs/transactions_50k.jsonl
```

El archivo de entrada no está incluido en el repositorio por motivos de seguridad y confidencialidad.

### 3. Crear el entorno virtual

Desde la raíz del proyecto, verificar la versión de Python y crear el entorno virtual:

```bash
python --version
python -m venv .venv
```

### 4. Activar el entorno virtual

Windows (PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
```

Linux/macOS:

```bash
source .venv/bin/activate
```

Si la política de ejecución de PowerShell impide la activación, se puede utilizar directamente el intérprete del entorno virtual (`.\.venv\Scripts\python.exe`) en lugar de `python` en los comandos siguientes.

### 5. Instalar las dependencias

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
```

### 6. Ejecutar el pipeline

```bash
python -m src.main
```

El resultado se genera en `outputs/transactions_summary.parquet`. Cada ejecución exitosa reemplaza el archivo anterior.

El pipeline admite rutas de entrada y salida parametrizadas:

```bash
python -m src.main --input inputs/transactions_50k.jsonl --output outputs/transactions_summary.parquet
```

### 7. Ejecutar las pruebas automatizadas

```bash
python -m pytest -v
```

Las pruebas utilizan datos sintéticos y directorios temporales, por lo que no requieren el archivo de entrada original.

## Arquitectura ETL

- **Extract:** lectura del JSONL, extracción de los campos requeridos, validación de registros y detección de identificadores duplicados.
- **Transform:** filtrado de transacciones aprobadas, agrupación por BIN y fecha, conteo de transacciones y sumatoria de montos. Validación de cantidades y montos entre los datos aprobados y el resultado agregado.
- **Load:** escritura en formato Parquet con esquema explícito, compresión Snappy y reemplazo atómico del archivo de salida.

## Esquema de salida

| Columna | Tipo | Descripción |
|---|---|---|
| `bin` | string | BIN de la tarjeta |
| `transaction_date` | date32 | Fecha de creación de la transacción |
| `approved_transactions_count` | int64 | Cantidad de transacciones aprobadas |
| `total_approved_amount_in_cents` | int64 | Monto total aprobado en centavos |

La combinación de BIN y fecha constituye la llave única del resultado.

## Idempotencia

El pipeline está diseñado para generar el mismo resultado lógico al procesar varias veces un mismo archivo de entrada, sin duplicar registros ni acumular montos.

La estrategia implementada consiste en:

- Transformaciones deterministas y ordenamiento por BIN y fecha.
- Esquema de salida explícito y nombre de archivo fijo por defecto.
- Escritura en un archivo temporal dentro del directorio de destino.
- Reemplazo atómico mediante `os.replace`, evitando escrituras por append.
- Eliminación del archivo temporal al finalizar o ante errores controlados.

La prueba de idempotencia ejecuta el pipeline dos veces sobre la misma entrada y verifica la igualdad lógica de los resultados y la existencia de un único archivo Parquet de salida. Se asumen ejecuciones secuenciales; no se requiere igualdad binaria entre distintas versiones de las librerías.

## Supuestos y decisiones técnicas

- Se utiliza `created_at` como fecha de la transacción, sin conversión de zona horaria debido a que el origen no especifica una.
- Se consideran únicamente transacciones con estado `APPROVED`. El resultado contiene las combinaciones de BIN y fecha con al menos una aprobación.
- El BIN se conserva como texto de seis dígitos para preservar posibles ceros iniciales.
- Los montos se mantienen como enteros en centavos para evitar errores de precisión. No se asume una moneda específica.
- Los registros inválidos o con identificadores duplicados detienen el procesamiento.
- Se utiliza Pandas porque el volumen de 50.000 registros es manejable en un solo equipo y no requiere procesamiento distribuido.
- Se utiliza Parquet por su almacenamiento columnar, compresión y compatibilidad con herramientas analíticas.

## Resultados de ejecución

El pipeline se ejecutó exitosamente en Windows de 64 bits con Python 3.14.7 y el archivo original de transacciones.

| Indicador | Resultado |
|---|---:|
| Transacciones de entrada | 50.000 |
| Transacciones aprobadas | 42.427 |
| Filas agregadas | 21.529 |
| Monto total aprobado (centavos) | 1.965.579.524.955 |

## Pruebas automatizadas

| Prueba | Validación | Resultado |
|---|---|---|
| `test_aggregation` | Agregación de transacciones aprobadas | PASSED |
| `test_duplicate` | Detección de identificadores duplicados | PASSED |
| `test_idempotency` | Consistencia del resultado entre ejecuciones | PASSED |

Resultado de ejecución con Pytest 9.2.0:

```text
3 passed in 2.03s
```

## Seguridad y confidencialidad

El archivo original `transactions_50k.jsonl` se excluye del repositorio público debido a la presencia de información potencialmente sensible de titulares y transacciones. El archivo `.gitignore` excluye los archivos JSONL y ZIP de `inputs/`.

El archivo `outputs/transactions_summary.parquet` se incluye como entregable, de acuerdo con el enunciado de la prueba técnica. Contiene únicamente información agregada por BIN y fecha, sin nombres de titulares ni identificadores individuales de transacciones. Puede regenerarse localmente a partir del archivo de entrada original.
