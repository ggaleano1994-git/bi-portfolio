# Automatización de Google Sheets con Apps Script: ventas de sucursales (demo)

## Contexto

Una cadena chica con varios locales suele trabajar así: cada sucursal carga sus ventas del día en su propia planilla y alguien de administración, todas las mañanas, copia y pega todo en una planilla general, corrige los formatos, arma el resumen y lo manda por mail o WhatsApp. Es una hora por día de trabajo manual y los errores (un día que nadie cargó, una fila pegada dos veces) aparecen recién a fin de mes.

Este proyecto lo resuelve **dentro de Google Sheets**, sin instalar nada: un script de Apps Script consolida las hojas de todas las sucursales, corrige los formatos, avisa de los problemas, arma el resumen semanal y **manda un mail automático todas las mañanas**. También agrega un menú **Automatización** para correrlo a mano.

> **Basado en trabajo real:** automaticé con Apps Script e IA la consolidación de planillas de Drive de dos clientes. Este demo reproduce la idea con **datos ficticios** generados por `scripts/generar_datos.py`: una cadena de cafeterías inventada con 4 sucursales. Ningún dato corresponde a una empresa real.

## Fuentes de datos (carpeta `datos/`)

`Ventas_sucursales.xlsx` tiene una pestaña por sucursal con las ventas del 2 al 29 de noviembre de 2026, por turno (mañana y tarde). Cada sucursal carga a su manera, como pasa en la vida real:

| Pestaña | Cómo carga | Problema |
|---|---|---|
| Centro | Fecha, turno, ventas y tickets | Ninguno (formato de referencia) |
| Costanera | Igual que Centro | Fechas escritas como texto ("02/11/2026") |
| Shopping | Igual que Centro | Importes escritos como texto con coma decimal ("412.350,47") y una fila pegada dos veces |
| Universidad | Encabezados en mayúsculas y con otros nombres ("VENTAS ($)", "CANT. TICKETS") | Un día sin cargar (18/11) |

Cada pestaña puede estar en el mismo archivo o en otra planilla de Drive (se configura con el ID de la planilla).

## Proceso (`Codigo.gs`)

1. **Lectura:** busca las columnas por nombre (fecha, turno, ventas, tickets), así no importa en qué orden ni cómo las haya escrito cada sucursal.
2. **Normalización:** convierte fechas escritas como texto e importes como "412.350,47" o "$ 412350,47", e ignora renglones vacíos. Cada renglón corregido queda marcado en la columna *Corrección aplicada*.
3. **Controles:** descarta los duplicados (misma sucursal, fecha y turno) y detecta los días sin cargar de cada sucursal. Todo va a la hoja **Alertas**.
4. **Salida:** escribe la hoja **Consolidado** (un renglón por sucursal, día y turno, con el ticket promedio) y la hoja **Resumen** (última semana contra la anterior por sucursal y ventas por día).
5. **Mail diario:** un disparador de tiempo corre todo a las 8 y manda un mail HTML con las ventas del día anterior, la comparación contra el mismo día de la semana anterior, la semana por sucursal y las alertas.
6. **Menú Automatización:** consolidar a mano, enviar el mail en el momento, configurar destinatarios y activar o desactivar el envío diario.

Los destinatarios se guardan en las propiedades del script, no en el código. Un bloqueo (`LockService`) evita que dos ejecuciones se pisen.

## Resultados (datos ficticios, noviembre de 2026)

| Indicador | Valor |
|---|---|
| Renglones consolidados | 222, desde 4 hojas con formatos distintos |
| Renglones con formato corregido | 112 (fechas e importes escritos como texto) |
| Alertas | 2: una fila duplicada en Shopping (25/11) y un día sin cargar en Universidad (18/11) |
| Ventas de la última semana | $ 11.483.044, +4,1 % contra la anterior |
| Ventas del domingo 29/11 | $ 1.661.035, +4,2 % contra el domingo anterior |

Un detalle que muestra por qué importan las alertas: Universidad aparece con **+22 %**, pero es porque el 18/11 no se cargó y la semana anterior quedó incompleta. El mail lo avisa en el mismo envío.

![Resumen en Google Sheets](./Capturas/Resumen_en_Google_Sheets.png)

![Mail diario](./Capturas/Mail_diario.png)

> Las capturas se generaron a partir de la simulación en Python (ver abajo), con el mismo formato que deja el script en la planilla y en el mail.

## Cómo se validó

Apps Script solo corre dentro de Google, así que la lógica se validó de dos formas:

- `scripts/simular_consolidado.py` aplica **las mismas reglas** que `Codigo.gs` en Python (cada función tiene su equivalente con el mismo nombre) y deja el resultado en `salida/Resultado_simulado.xlsx` y `salida/resultado.json`.
- `scripts/probar_codigo_gs.js` corre **el `Codigo.gs` real** con Node, simulando los servicios de Google (SpreadsheetApp, MailApp, PropertiesService, LockService), y compara todo contra la simulación: renglones, correcciones, alertas, resumen y hasta el HTML del mail dan exactamente igual.

```bash
pip install openpyxl
python scripts/generar_datos.py        # opcional: vuelve a generar la planilla de ejemplo
python scripts/simular_consolidado.py
node scripts/probar_codigo_gs.js       # 8 controles OK
```

## Cómo instalarlo en tu Google Sheet

1. Subí `datos/Ventas_sucursales.xlsx` a Google Drive y abrilo con **Hojas de cálculo de Google** (o usá tu propia planilla con una pestaña por sucursal).
2. Verificá la zona horaria: **Archivo > Configuración > Zona horaria** en *(GMT-03:00) Buenos Aires*.
3. Abrí **Extensiones > Apps Script**, borrá el contenido de `Código.gs` y pegá el de `Codigo.gs`.
4. En **Configuración del proyecto** (ícono de engranaje), tildá *Mostrar el archivo de manifiesto "appsscript.json"* y reemplazá su contenido por el de `appsscript.json`.
5. Si tus sucursales tienen otros nombres o están en otros archivos, editá el bloque `CONFIG` al principio del código (nombre de la hoja e ID de la planilla).
6. Guardá, volvé a la planilla y recargala: aparece el menú **Automatización**.
7. **Automatización > Consolidar y actualizar el resumen.** La primera vez Google pide autorizar el script (leer y editar planillas, mandar mails y programar el disparador).
8. **Automatización > Configurar destinatarios del mail** y después **Activar el envío diario**.

## Stack técnico

`Google Apps Script (JavaScript V8), desarrollado con IA (Claude Code)` · `Google Sheets` · `Disparadores de tiempo` · `MailApp (mail HTML)` · `PropertiesService` · `LockService` · `Python (openpyxl) y Node para validar la lógica`
