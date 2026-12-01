# Conciliación de ventas contra medios de pago (demo)

## Contexto

En cualquier comercio que vende por varios canales, la pregunta de fin de mes es la misma: **¿cobramos todo lo que vendimos?** Las ventas están en el sistema, pero la plata entra por Mercado Pago, por las tarjetas (Payway) y por transferencias al banco, cada una con su propio reporte, sus comisiones y sus tiempos de acreditación. Cruzarlo a mano en Excel lleva días y las diferencias chicas quedan sin explicar.

Este proyecto automatiza ese cruce: toma los cuatro reportes, concilia orden por orden y entrega un Excel con **cada diferencia clasificada y con la acción a tomar**, hasta que no queda ninguna diferencia sin explicar.

> **Basado en un caso real:** en un trabajo para una plataforma de venta de entradas concilié un mes completo (11.405 órdenes) contra el sistema y los medios de pago hasta llegar a diferencia cero. Este demo reproduce la metodología con **datos ficticios** generados por `scripts/generar_datos.py`: una tienda online de indumentaria inventada. Ningún dato corresponde a una empresa real.

## Fuentes de datos (carpeta `datos/`)

| Archivo | Contenido | Cómo se cruza |
|---|---|---|
| `ordenes_sistema.csv` | 2.400 órdenes de octubre: cliente, medio de pago, importe, estado y código de autorización | Base de la conciliación |
| `mercadopago_operaciones.csv` | Operaciones aprobadas y devueltas, con comisión, IVA y retención | Por **referencia externa** (número de orden) |
| `payway_liquidaciones.csv` | Cupones de tarjeta con arancel, cuotas y fecha de pago | Por **código de autorización**; si falta, por importe y fecha |
| `extracto_banco.csv` | Movimientos de la cuenta: transferencias, acreditaciones de Payway, gastos e impuestos | Por **importe, fecha (hasta 3 días) y nombre** del cliente |

Los datos traen a propósito los problemas de todos los meses: cobros que no llegaron, cobros duplicados, ventas devueltas que siguen como pagadas, diferencias de importe, cobros sin orden en el sistema, órdenes cargadas sin código de autorización y transferencias hechas por otra persona.

## Proceso

1. **Mercado Pago:** cada operación aprobada se cruza con su orden. Dos cobros para la misma orden son un cobro duplicado; una operación devuelta es una venta que hay que anular en el sistema.
2. **Payway:** cruce por código de autorización. Si el cajero no lo cargó, se busca un cupón del mismo importe y del mismo día, y queda marcado para completar el dato.
3. **Transferencias:** se busca un crédito del mismo importe, hasta 3 días después de la orden y a nombre del cliente. Si no aparece, se acepta el mismo importe y fecha aunque haya pagado otra persona (marcado para confirmar), y si coincide el nombre pero no el importe, queda como diferencia de importe.
4. **Cobros sin orden:** lo que sobra en cada medio de pago. Los movimientos del banco que no son ventas (retiros de Mercado Pago, gastos, impuestos) se excluyen.
5. **Payway contra el banco:** el neto liquidado por cada fecha de pago se compara con la acreditación de ese día.
6. **Control final:** venta del sistema − cobrado = suma de todas las diferencias encontradas. La diferencia sin explicar tiene que dar **$ 0**.

## Resultados (datos ficticios, octubre de 2026)

| Indicador | Valor |
|---|---|
| Órdenes analizadas | 2.400 (2.333 pagadas) |
| Conciliadas | 97,1 % de las órdenes pagadas |
| Conciliadas por cruce alternativo | 40 sin código de autorización · 6 transferencias de otra persona |
| Diferencias para revisar | 83, cada una con su acción sugerida |
| Acreditaciones de Payway | 20 días conciliados contra el banco; 2 fechas de pago caen en noviembre |
| **Diferencia sin explicar** | **$ 0** |

Lo que encontró el cruce: 31 ventas sin cobro, 11 cobros duplicados para devolver, 9 ventas devueltas que seguían como pagadas, 16 diferencias de importe, 4 cobros de órdenes canceladas y 12 cobros sin orden en el sistema.

![Resumen de la conciliación](./Capturas/Resumen.png)

## El Excel de salida (`salida/Conciliacion_Octubre_2026.xlsx`)

| Hoja | Para qué sirve |
|---|---|
| **Resumen** | Ventas contra cobrado por medio de pago, diferencias por tipo y control de diferencia sin explicar |
| **Para revisar** | La lista de trabajo: solo los casos con diferencia, ordenados por tipo y con la acción sugerida |
| **Detalle de órdenes** | Las 2.400 órdenes con su cobro, comprobante y resultado |
| **Cobros sin orden** | Lo que entró y no tiene venta en el sistema |
| **Acreditaciones Payway** | Neto liquidado contra lo acreditado en el banco, por fecha de pago |
| **Cómo funciona** | Las reglas del cruce, para quien tenga que usarlo |

## Cómo usarlo

```bash
pip install pandas openpyxl
python scripts/generar_datos.py   # opcional: vuelve a generar los datos ficticios
python scripts/conciliar.py       # genera salida/Conciliacion_Octubre_2026.xlsx
```

Para un mes real, se reemplazan los CSV de `datos/` por los reportes exportados de cada plataforma con las mismas columnas (o se agrega un paso que las renombre).

## Stack técnico

`Python (pandas, openpyxl), desarrollado con IA (Claude Code)` · `Excel` · `Conciliación de medios de pago` · `Mercado Pago` · `Payway` · `Control de calidad de datos`
