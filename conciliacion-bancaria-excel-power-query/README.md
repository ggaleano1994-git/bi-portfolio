# Conciliación bancaria multi-cuenta en Excel con Power Query (demo)

## Contexto

Todos los meses, administración tiene que demostrar que el saldo de cada banco en el sistema contable coincide con el extracto. Con varias cuentas, cada banco con su formato y cientos de movimientos, se hace a mano tildando renglones y las diferencias chicas quedan "a revisar" para siempre.

Este libro de Excel lo resuelve **sin salir de Excel**: Power Query lee los extractos tal como los entrega cada banco y el mayor del ERP, las fórmulas cruzan los movimientos uno a uno y la hoja **Conciliación** arma el formato clásico (saldo según banco ajustado contra saldo según libros ajustado) con cada partida pendiente clasificada.

> **Basado en experiencia real:** como tesorero concilié 21 cuentas bancarias en simultáneo (7 cuentas en 3 empresas), con control diario en Excel y cierre mensual contra el extracto, y hoy hago la conciliación integral del ERP de una distribuidora. Este demo usa **datos ficticios** generados por `scripts/generar_datos.py`: una distribuidora y tres bancos inventados.

## Fuentes de datos (carpeta `datos/`)

| Archivo | Formato, como lo entrega cada banco |
|---|---|
| `extractos/Banco_Norte_2026-10.csv` | CSV separado por punto y coma, fechas dd/mm/aaaa, importes con coma decimal, débito y crédito en columnas separadas |
| `extractos/Banco_Litoral_2026-10.xlsx` | Excel con 4 renglones de título antes de la tabla, fechas escritas como texto e importe con signo |
| `extractos/Banco_Federal_2026-10.xlsx` | Excel con débitos y créditos separados y un renglón de totales al final |
| `mayor/Mayor_bancos_2026-10.xlsx` | Mayor de bancos del ERP: las tres cuentas juntas, con Debe y Haber |
| `maestros/Cuentas.xlsx` | Cuenta contable de cada banco y saldo inicial (septiembre quedó conciliado) |

## Proceso

### 1. Normalización con Power Query
Una consulta por fuente lleva todo al mismo formato: **cuenta, fecha, concepto, referencia e importe con signo**. Saltea los renglones de título, descarta totales, convierte fechas y números escritos como texto (configuración es-AR) y une débito y crédito en un solo importe. Los archivos originales no se modifican.

### 2. Cruce uno a uno con fórmulas
Cada movimiento recibe una **clave = cuenta + importe + número de aparición de ese importe en el mes**. Así, si hay dos pagos de $ 500.000, el primero del banco se cruza con el primero del mayor y el segundo con el segundo: nunca dos movimientos contra el mismo asiento. Las fórmulas usan `COINCIDIR`, `INDICE`, `CONTAR.SI.CONJUNTO` y `SUMAR.SI.CONJUNTO` sobre tablas, para que funcione en cualquier versión de Excel.

### 3. Clasificación de lo que queda sin par
| Del lado del mayor | Del lado del banco |
|---|---|
| Cheque emitido no cobrado | Gasto o impuesto bancario sin registrar (comisiones, IVA, impuesto a los débitos y créditos, débitos automáticos) |
| Depósito en tránsito (últimos días del mes) | Interés sin registrar |
| En libros, no en el banco: revisar | En el banco, no en libros: revisar |

### 4. Hoja Conciliación
El formato que pide cualquier contador: saldo según extracto más depósitos en tránsito menos cheques no cobrados, contra saldo según libros menos gastos sin registrar más intereses. **La diferencia sin explicar tiene que dar cero.**

## Resultados (datos ficticios, octubre de 2026)

| Indicador | Banco Norte | Banco Litoral | Banco Federal | Total |
|---|---|---|---|---|
| Movimientos del extracto | 126 | 91 | 59 | 276 |
| Conciliados contra el mayor | 102 | 67 | 39 | 208 |
| Cheques emitidos no cobrados | 10 | 7 | 7 | 24 |
| Depósitos en tránsito | 4 | 2 | 2 | 8 |
| Gastos, impuestos e intereses para registrar | 23 | 24 | 20 | 67 |
| Partidas para revisar | 2 | 0 | 0 | 2 |
| **Diferencia sin explicar** | **$ 0** | **$ 0** | **$ 0** | **$ 0** |

Las 2 partidas para revisar del Banco Norte son un **error de tipeo** en el mayor: un pago de $ 1.532.000 registrado como $ 1.523.000. El cruce lo deja a la vista de los dos lados para corregir el asiento.

![Hoja de conciliación](./Capturas/Conciliacion.png)

## Cómo usarlo

1. Descargá el repositorio completo (**Code > Download ZIP**) y mantené la carpeta `datos/` junto al archivo de Excel.
2. Abrí `Conciliacion_Bancaria_Octubre_2026.xlsx`.
3. La primera vez, indicá dónde quedó la carpeta: **Datos > Consultas y conexiones**, clic derecho en cada consulta > **Editar** > **Editor avanzado**, y cambiá la línea `Ruta = "..."` por la ruta de tu carpeta `datos\`.
4. Tocá **Datos > Actualizar todo**.

Para un mes nuevo se reemplazan los archivos de `datos/`, se cambia la fecha de cierre y se actualiza. La hoja **Cómo funciona** del libro repite estos pasos.

## Stack técnico

`Excel` · `Power Query (M)` · `Tablas estructuradas` · `COINCIDIR / INDICE / CONTAR.SI.CONJUNTO / SUMAR.SI.CONJUNTO` · `Conciliación bancaria` · `Python (generación de datos de prueba)`
