# Tablero de KPIs en Excel con Power Query — Fábrica de pastas (demo)

## Contexto

Un caso muy común en pymes: la información está repartida en muchas planillas de Excel, cada una con su formato, y armar el reporte del mes lleva horas de copiar, pegar y corregir a mano. Este proyecto muestra cómo resolverlo **dentro de Excel**: unificar todas las planillas en una estructura automatizada que se actualiza con un solo clic y un tablero de control con los KPIs clave.

> **Datos ficticios:** los datos se generaron con un script (`scripts/generar_datos.py`) e imitan la operación de una fábrica de pastas frescas, tapas de empanadas y pascualinas. No corresponden a ninguna empresa real, por eso esta vez sí se publican completos.

## Fuentes de datos (carpeta `datos/`)

Seis planillas mensuales de ventas, cada una con un problema de formato distinto, más un catálogo y la producción diaria:

| Archivo | Contenido | Problema de formato |
|---|---|---|
| `ventas/Ventas_2026-05.xlsx` | Ventas de mayo | Ninguno (formato de referencia) |
| `ventas/Ventas_2026-06.xlsx` | Ventas de junio | Encabezados y textos en mayúsculas, columnas con otros nombres |
| `ventas/Ventas_2026-07.xlsx` | Ventas de julio | Fechas escritas como texto, códigos en minúscula, espacios de más |
| `ventas/Ventas_2026-08.xlsx` | Ventas de agosto | Sin columna de precio y con renglones vacíos |
| `ventas/Ventas_2026-09.xlsx` | Ventas de septiembre | Números escritos como texto con coma decimal |
| `ventas/Ventas_2026-10.xlsx` | Ventas de octubre | Una columna extra que no se usa |
| `maestros/Productos.xlsx` | Catálogo: línea, peso, precio de lista y costo | — |
| `produccion/Produccion_2026.xlsx` | Kg producidos y merma por día y línea | — |

## Proceso

### 1. Unificación con Power Query
La consulta **Ventas** lee todas las planillas de la carpeta, incluidas las que se agreguen más adelante, y pasa cada una por una función de normalización:
- lleva los distintos nombres de columna a uno estándar (por ejemplo, "RAZÓN SOCIAL", "Razon social" y "cliente" pasan a **Cliente**);
- corrige mayúsculas y espacios;
- convierte a fecha y a número los valores escritos como texto, con configuración regional es-AR;
- descarta renglones vacíos.

Las consultas **Productos** y **Produccion** cargan el catálogo y la producción. Ningún archivo original se modifica.

### 2. Cruce con el catálogo (fórmulas)
Columnas calculadas en la tabla de ventas con `INDICE` y `COINCIDIR` traen producto, línea, kg, costo y margen de cada renglón. Si una planilla no trae precio, se usa el de lista. Se eligieron estas funciones para que el libro funcione en cualquier versión de Excel.

### 3. Tablero de control
- **4 tarjetas de KPI:** ventas netas, kg vendidos, margen bruto y merma de producción (con `IMPORTARDATOSDINAMICOS`).
- **3 segmentadores** (mes, canal y línea) conectados a todas las tablas dinámicas de ventas.
- **6 gráficos dinámicos:** ventas por mes, por línea y por canal, top 10 clientes, y merma por línea y por mes.

### 4. Actualización con un clic
Se copia la planilla del mes nuevo en `datos/ventas` y **Datos > Actualizar todo** recalcula consultas, fórmulas, tablas dinámicas y gráficos.

## Resultados (datos ficticios, mayo a octubre de 2026)

| KPI | Valor |
|---|---|
| Renglones de venta unificados | 3.913, desde 6 planillas con formatos distintos |
| Ventas netas | $ 805.037.417 |
| Kg vendidos | 150.063 kg |
| Margen bruto | 43,7 % |
| Merma de producción | 3,9 % |

Lo que el tablero deja ver de un vistazo:
- Las **pastas frescas** explican el 60 % de las ventas y el canal **mayorista**, el 53 %.
- La merma más alta está en **pastas frescas (4,9 %)**, con un **pico en julio**: es la línea donde conviene revisar el proceso primero.

## Cómo usarlo

1. Descargá el repositorio completo (**Code > Download ZIP**) y mantené la carpeta `datos/` junto al archivo de Excel.
2. Abrí `Tablero_KPIs_Fabrica_Pastas.xlsx`.
3. La primera vez, indicá dónde quedó la carpeta: **Datos > Consultas y conexiones**, clic derecho en *Ventas*, *Productos* y *Produccion* > **Editar** > **Editor avanzado**, y cambiá la línea `Ruta = "..."` por la ruta de tu carpeta `datos\`.
4. Tocá **Datos > Actualizar todo**.

La hoja **Cómo funciona** del libro repite estos pasos.

## Stack técnico

`Excel` · `Power Query (M)` · `Tablas y gráficos dinámicos` · `Segmentadores` · `INDICE/COINCIDIR` · `IMPORTARDATOSDINAMICOS` · `Python (generación de datos de prueba)`

## Captura

![Tablero de control](./Capturas-Tablero-Excel/Tablero.png)
