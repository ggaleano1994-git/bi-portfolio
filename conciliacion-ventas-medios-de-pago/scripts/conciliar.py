# -*- coding: utf-8 -*-
"""Concilia las órdenes del sistema contra Mercado Pago, Payway y el extracto bancario.

Uso:  python scripts/conciliar.py
Lee los CSV de ../datos y genera ../salida/Conciliacion_Octubre_2026.xlsx con:
  Resumen · Para revisar · Detalle de órdenes · Cobros sin orden · Acreditaciones Payway · Cómo funciona

Regla de signos: diferencia = venta del sistema − cobrado. Positiva = falta cobrar; negativa = se cobró de más.
"""
import datetime as dt
import json
import os
import unicodedata

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATOS = os.path.join(RAIZ, "datos")
SALIDA = os.path.join(RAIZ, "salida")
VENTANA_BANCO = 3  # días entre la orden y la transferencia

ACCIONES = {
    "Conciliada": "",
    "Conciliada por importe y fecha (sin código de autorización)": "Pedir al cajero que cargue el código de autorización.",
    "Conciliada por importe y fecha (pagó otra persona)": "Confirmar con el cliente quién hizo la transferencia.",
    "Sin cobro": "Pedir el comprobante al cliente o revisar si pagó por otro medio.",
    "Cobro duplicado": "Devolver al cliente el cobro de más.",
    "Devuelta en el medio de pago": "Anular la venta o emitir la nota de crédito en el sistema.",
    "Diferencia de importe": "Revisar descuentos aplicados o reclamar el saldo al cliente.",
    "Cobro de orden cancelada": "Devolver el dinero o reactivar la orden.",
    "Cobro sin orden": "Identificar la venta y cargarla en el sistema.",
    "Cancelada sin cobro": "",
}
OK = {"Conciliada", "Conciliada por importe y fecha (sin código de autorización)",
      "Conciliada por importe y fecha (pagó otra persona)", "Cancelada sin cobro"}


def normalizar(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return set(s.replace(",", " ").split())


# ------------------------------------------------------------------ lectura
ordenes = pd.read_csv(os.path.join(DATOS, "ordenes_sistema.csv"), dtype={"cod_autorizacion": str}, parse_dates=["fecha"])
ordenes["cod_autorizacion"] = ordenes["cod_autorizacion"].fillna("")
mp = pd.read_csv(os.path.join(DATOS, "mercadopago_operaciones.csv"), dtype={"id_operacion": str, "referencia_externa": str})
mp["referencia_externa"] = mp["referencia_externa"].fillna("")
pw = pd.read_csv(os.path.join(DATOS, "payway_liquidaciones.csv"), dtype={"cod_autorizacion": str, "nro_cupon": str},
                 parse_dates=["fecha_operacion", "fecha_pago"])
banco = pd.read_csv(os.path.join(DATOS, "extracto_banco.csv"), parse_dates=["fecha"])

filas = []  # una fila por orden
sin_orden = []  # cobros que no corresponden a ninguna orden


def clasificar(o, cobrado, n_cobros, ids, devuelta=False, alternativa=None):
    if o.estado == "Cancelada":
        res = "Cobro de orden cancelada" if cobrado else "Cancelada sin cobro"
        dif = -cobrado
    elif n_cobros == 0:
        res = "Devuelta en el medio de pago" if devuelta else "Sin cobro"
        dif = o.importe
    elif n_cobros > 1:
        res, dif = "Cobro duplicado", o.importe - cobrado
    elif abs(o.importe - cobrado) > 0.5:
        res, dif = "Diferencia de importe", o.importe - cobrado
    else:
        res, dif = alternativa or "Conciliada", 0.0
    filas.append({"Orden": o.orden_id, "Fecha": o.fecha.to_pydatetime(), "Cliente": o.cliente, "Medio de pago": o.medio_pago,
                  "Estado en el sistema": o.estado, "Venta del sistema": o.importe if o.estado == "Pagada" else 0.0,
                  "Cobrado (bruto)": cobrado, "Cobros": n_cobros, "Comprobante del cobro": ", ".join(ids),
                  "Resultado": res, "Diferencia": round(dif, 2), "Acción sugerida": ACCIONES[res]})


# ------------------------------------------------------------------ Mercado Pago: cruce por referencia externa
ids_ordenes = set(ordenes.orden_id)
aprobadas = mp[mp.estado == "approved"]
devueltas = set(mp.loc[mp.estado == "refunded", "referencia_externa"])
por_ref = aprobadas.groupby("referencia_externa")
for o in ordenes[ordenes.medio_pago == "Mercado Pago"].itertuples():
    g = por_ref.get_group(o.orden_id) if o.orden_id in por_ref.groups else aprobadas.iloc[0:0]
    clasificar(o, round(g.importe_bruto.sum(), 2), len(g), list(g.id_operacion), devuelta=o.orden_id in devueltas)
for c in aprobadas[~aprobadas.referencia_externa.isin(ids_ordenes)].itertuples():
    sin_orden.append({"Medio de pago": "Mercado Pago", "Fecha": pd.Timestamp(c.fecha_aprobacion).to_pydatetime(),
                      "Comprobante": f"Operación {c.id_operacion}", "Detalle": "Cobro por link de pago sin referencia",
                      "Importe": c.importe_bruto})

# ------------------------------------------------------------------ Payway: código de autorización y, si falta, importe + fecha
pw["usado"] = False
tarjetas = ordenes[ordenes.medio_pago == "Tarjeta (Payway)"]
pendientes = []
for o in tarjetas.itertuples():
    m = pw[(pw.cod_autorizacion == o.cod_autorizacion) & ~pw.usado] if o.cod_autorizacion else pw.iloc[0:0]
    if len(m):
        pw.loc[m.index[0], "usado"] = True
        c = m.iloc[0]
        clasificar(o, c.importe_bruto, 1, [f"Cupón {c.nro_cupon}"])
    else:
        pendientes.append(o)
for o in pendientes:
    m = pw[~pw.usado & (pw.importe_bruto == o.importe) & (pw.fecha_operacion == o.fecha.normalize())] if o.estado == "Pagada" else pw.iloc[0:0]
    if len(m):
        pw.loc[m.index[0], "usado"] = True
        c = m.iloc[0]
        clasificar(o, c.importe_bruto, 1, [f"Cupón {c.nro_cupon}"], alternativa="Conciliada por importe y fecha (sin código de autorización)")
    else:
        clasificar(o, 0.0, 0, [])
for c in pw[~pw.usado].itertuples():
    sin_orden.append({"Medio de pago": "Tarjeta (Payway)", "Fecha": c.fecha_operacion.to_pydatetime(),
                      "Comprobante": f"Cupón {c.nro_cupon} · aut. {c.cod_autorizacion}", "Detalle": f"{c.tarjeta}, {c.cuotas} cuota(s)",
                      "Importe": c.importe_bruto})

# ------------------------------------------------------------------ Banco: transferencias por importe, fecha y nombre
es_transf = banco.concepto.str.startswith("TRANSFERENCIA RECIBIDA - ") & ~banco.concepto.str.contains("MERCADO PAGO")
tr = banco[es_transf].copy()
tr["usado"] = False
tr["nombre"] = tr.concepto.str.replace("TRANSFERENCIA RECIBIDA - ", "", regex=False).map(normalizar)
transf = ordenes[ordenes.medio_pago == "Transferencia"]
resultado = {}


def candidatos(o, por_nombre, por_importe):
    d = (tr.fecha - o.fecha.normalize()).dt.days
    m = ~tr.usado & (d >= 0) & (d <= VENTANA_BANCO)
    if por_importe:
        m &= tr.importe == o.importe
    if por_nombre:
        m &= tr.nombre.map(lambda n: normalizar(o.cliente) <= n)
    return tr[m]


for paso, (por_nombre, por_importe, alt) in enumerate([(True, True, None), (False, True, "Conciliada por importe y fecha (pagó otra persona)"),
                                                       (True, False, None)]):
    for o in transf[transf.estado == "Pagada"].itertuples():
        if o.orden_id in resultado:
            continue
        m = candidatos(o, por_nombre, por_importe)
        if len(m):
            tr.loc[m.index[0], "usado"] = True
            resultado[o.orden_id] = (m.iloc[0], alt)
for o in transf.itertuples():
    if o.orden_id in resultado:
        c, alt = resultado[o.orden_id]
        clasificar(o, c.importe, 1, [f"Banco {c.fecha:%d/%m}"], alternativa=alt)
    else:
        clasificar(o, 0.0, 0, [])
for c in tr[~tr.usado].itertuples():
    sin_orden.append({"Medio de pago": "Transferencia", "Fecha": c.fecha.to_pydatetime(), "Comprobante": f"Banco {c.fecha:%d/%m}",
                      "Detalle": c.concepto, "Importe": c.importe})

det = pd.DataFrame(filas).sort_values(["Fecha"]).reset_index(drop=True)
so = pd.DataFrame(sin_orden).sort_values("Fecha").reset_index(drop=True)
so["Resultado"] = "Cobro sin orden"
so["Diferencia"] = -so["Importe"]
so["Acción sugerida"] = ACCIONES["Cobro sin orden"]

# ------------------------------------------------------------------ acreditaciones de Payway en el banco
esperado = pw.groupby("fecha_pago").importe_neto.sum().round(2)
acred = banco[banco.concepto.str.startswith("ACREDITACION PAYWAY")].groupby("fecha").importe.sum().round(2)
acr = []
for f, neto in esperado.items():
    real = acred.get(f, 0.0)
    if f.month == 11:
        estado = "Se acredita en noviembre"
    else:
        estado = "Conciliada" if abs(neto - real) < 0.01 else "Diferencia"
    acr.append({"Fecha de pago": f.to_pydatetime(), "Neto liquidado por Payway": neto, "Acreditado en el banco": real,
                "Diferencia": round(neto - real, 2), "Resultado": estado})
acr = pd.DataFrame(acr)

# ------------------------------------------------------------------ totales
medios = ["Mercado Pago", "Tarjeta (Payway)", "Transferencia"]
gastos = {"Mercado Pago": aprobadas[["comision_mp", "iva_comision", "retencion_iibb"]].sum().sum(),
          "Tarjeta (Payway)": pw[["arancel", "iva_arancel", "retenciones"]].sum().sum(), "Transferencia": 0.0}
por_medio = []
for m in medios:
    d, s = det[det["Medio de pago"] == m], so[so["Medio de pago"] == m]
    ventas = d["Venta del sistema"].sum()
    cobrado = d["Cobrado (bruto)"].sum() + s["Importe"].sum()
    por_medio.append({"Medio de pago": m, "Órdenes pagadas": int((d["Estado en el sistema"] == "Pagada").sum()),
                      "Venta del sistema": ventas, "Cobrado (bruto)": cobrado, "Diferencia": round(ventas - cobrado, 2),
                      "Comisiones, aranceles e impuestos": round(gastos[m], 2), "Neto a cobrar": round(cobrado - gastos[m], 2)})
pm = pd.DataFrame(por_medio)
tot = pm.drop(columns="Medio de pago").sum()

todo = pd.concat([det[["Resultado", "Diferencia"]], so[["Resultado", "Diferencia"]]])
orden_cat = ["Sin cobro", "Devuelta en el medio de pago", "Diferencia de importe", "Cobro duplicado", "Cobro de orden cancelada", "Cobro sin orden"]
cats = []
for c in orden_cat:
    x = todo[todo.Resultado == c]
    cats.append({"Diferencia encontrada": c, "Casos": len(x), "Importe": round(x.Diferencia.sum(), 2), "Qué hacer": ACCIONES[c]})
cats = pd.DataFrame(cats)
dif_total = round(tot["Venta del sistema"] - tot["Cobrado (bruto)"], 2)
explicada = round(cats.Importe.sum(), 2)
sin_explicar = round(dif_total - explicada, 2)
conc = det[det.Resultado.isin(OK - {"Cancelada sin cobro"})]
n_alt_aut = int((det.Resultado == "Conciliada por importe y fecha (sin código de autorización)").sum())
n_alt_pag = int((det.Resultado == "Conciliada por importe y fecha (pagó otra persona)").sum())
revisar = pd.concat([
    det[~det.Resultado.isin(OK)][["Orden", "Fecha", "Cliente", "Medio de pago", "Venta del sistema", "Cobrado (bruto)", "Resultado", "Diferencia", "Acción sugerida"]],
    so.rename(columns={"Comprobante": "Orden", "Detalle": "Cliente", "Importe": "Cobrado (bruto)"}).assign(**{"Venta del sistema": 0.0})[
        ["Orden", "Fecha", "Cliente", "Medio de pago", "Venta del sistema", "Cobrado (bruto)", "Resultado", "Diferencia", "Acción sugerida"]],
])
revisar["_o"] = revisar.Resultado.map({c: i for i, c in enumerate(orden_cat)})
revisar = revisar.sort_values(["_o", "Fecha"]).drop(columns="_o").reset_index(drop=True)

# ------------------------------------------------------------------ Excel
NAVY, CLARO, VERDE, ROJO = "1F3864", "DCE6F2", "E2EFDA", "FCE4D6"
PESOS, FECHA, FECHAHORA = '"$" #,##0.00;[Red]-"$" #,##0.00', "dd/mm/yyyy", "dd/mm/yyyy hh:mm"
fino = Side(style="thin", color="BFBFBF")
wb = Workbook()


def tabla(ws, df, fila, col=1, anchos=None, total=None):
    for j, h in enumerate(df.columns):
        c = ws.cell(fila, col + j, h)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=NAVY)
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for i, r in enumerate(df.itertuples(index=False), 1):
        for j, v in enumerate(r):
            c = ws.cell(fila + i, col + j, v)
            c.border = Border(bottom=fino)
            h = df.columns[j]
            if isinstance(v, float) or h in ("Importe", "Diferencia"):
                c.number_format = PESOS
            elif isinstance(v, (dt.datetime, pd.Timestamp)):
                c.number_format = FECHAHORA if h == "Fecha" and ws.title != "Acreditaciones Payway" and getattr(v, "hour", 0) else FECHA
            if h == "Resultado":
                c.fill = PatternFill("solid", fgColor=VERDE if v in OK or v == "Conciliada" else ROJO)
    if total is not None:
        f = fila + len(df) + 1
        for j, v in enumerate(total):
            c = ws.cell(f, col + j, v)
            c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor=CLARO)
            if isinstance(v, float):
                c.number_format = PESOS
    for j, w in enumerate(anchos or []):
        ws.column_dimensions[get_column_letter(col + j)].width = w
    return fila + len(df) + (2 if total is not None else 1)


# Resumen
ws = wb.active
ws.title = "Resumen"
ws.sheet_view.showGridLines = False
ws["A1"] = "Conciliación de ventas contra medios de pago · Octubre 2026"
ws["A1"].font = Font(bold=True, size=15, color=NAVY)
ws["A2"] = "Tienda online ficticia · datos de demostración generados con scripts/generar_datos.py"
ws["A2"].font = Font(italic=True, color="595959")
ws["A4"] = "1. Ventas del sistema contra lo cobrado, por medio de pago"
ws["A4"].font = Font(bold=True, size=12, color=NAVY)
f = tabla(ws, pm, 5, total=["Total"] + [int(tot["Órdenes pagadas"])] + [float(round(tot[c], 2)) for c in pm.columns[2:]])
ws.cell(f + 1, 1, "2. De dónde sale la diferencia").font = Font(bold=True, size=12, color=NAVY)
f = tabla(ws, cats, f + 2, total=["Total explicado", int(cats.Casos.sum()), float(explicada), ""])
for txt, v, fill in (("Diferencia total (venta del sistema − cobrado)", dif_total, CLARO), ("Explicada por las diferencias encontradas", explicada, CLARO),
                     ("Diferencia sin explicar", sin_explicar, VERDE if sin_explicar == 0 else ROJO)):
    f += 1
    ws.cell(f, 1, txt).font = Font(bold=True)
    c = ws.cell(f, 3, float(v))
    c.number_format, c.font, c.fill = PESOS, Font(bold=True), PatternFill("solid", fgColor=fill)
f += 2
ws.cell(f, 1, "3. Datos del cruce").font = Font(bold=True, size=12, color=NAVY)
for txt in (f"Órdenes analizadas: {len(det):,}".replace(",", "."),
            f"Conciliadas: {len(conc):,}".replace(",", ".") + f" ({len(conc) / (det['Estado en el sistema'] == 'Pagada').sum():.1%} de las órdenes pagadas)".replace(".", ","),
            f"Conciliadas por importe y fecha porque faltaba el código de autorización: {n_alt_aut}",
            f"Conciliadas por importe y fecha porque la transferencia la hizo otra persona: {n_alt_pag}",
            f"Acreditaciones de Payway: {int((acr.Resultado == 'Conciliada').sum())} días conciliados contra el banco; "
            f"{int((acr.Resultado == 'Se acredita en noviembre').sum())} fechas de pago caen en noviembre."):
    f += 1
    ws.cell(f, 1, "• " + txt)
for j, w in enumerate([44, 16, 20, 18, 18, 22, 18], 1):
    ws.column_dimensions[get_column_letter(j)].width = w
ws.row_dimensions[5].height = 32

for nombre, df, anchos in (("Para revisar", revisar, [26, 17, 40, 18, 18, 18, 30, 16, 52]),
                           ("Detalle de órdenes", det, [12, 17, 24, 18, 14, 18, 18, 8, 22, 50, 16, 52]),
                           ("Cobros sin orden", so, [18, 17, 28, 44, 16, 18, 16, 48]),
                           ("Acreditaciones Payway", acr, [16, 26, 24, 16, 26])):
    w = wb.create_sheet(nombre)
    tabla(w, df, 1, anchos=anchos)
    w.freeze_panes = "A2"
    w.auto_filter.ref = f"A1:{get_column_letter(len(df.columns))}{len(df) + 1}"

w = wb.create_sheet("Cómo funciona")
w.column_dimensions["A"].width = 120
pasos = [
    "Cómo funciona la conciliación",
    "",
    "Fuentes (carpeta datos/): órdenes del sistema de ventas, reporte de operaciones de Mercado Pago, liquidaciones de Payway y extracto bancario.",
    "",
    "1. Mercado Pago: cada operación aprobada se cruza con la orden por la referencia externa. Dos cobros para la misma orden = cobro duplicado; "
    "una operación devuelta = venta que hay que anular en el sistema.",
    "2. Payway: cada cupón se cruza por código de autorización. Si la orden no lo tiene cargado, se busca un cupón del mismo importe y del mismo día.",
    "3. Transferencias: se busca en el extracto un crédito del mismo importe, hasta 3 días después de la orden y a nombre del cliente. "
    "Si no aparece, se acepta el mismo importe y fecha aunque pague otra persona; y si coincide el nombre pero no el importe, queda como diferencia de importe.",
    "4. Lo que sobra en cada medio de pago son cobros sin orden. Los movimientos del banco que no son ventas (retiros de Mercado Pago, gastos, impuestos) no entran.",
    "5. Payway contra el banco: el neto liquidado por fecha de pago tiene que coincidir con la acreditación de ese día.",
    "",
    "Control final: venta del sistema − cobrado = suma de todas las diferencias encontradas. Si da cero, no queda ninguna diferencia sin explicar.",
    "Regla de signos: diferencia positiva = falta cobrar; negativa = se cobró de más.",
    "",
    "Para un mes nuevo: reemplazá los CSV de datos/ con los reportes reales (mismas columnas) y ejecutá python scripts/conciliar.py.",
]
for i, t in enumerate(pasos, 1):
    c = w.cell(i, 1, t)
    c.alignment = Alignment(wrap_text=True, vertical="top")
    if i == 1:
        c.font = Font(bold=True, size=14, color=NAVY)

os.makedirs(SALIDA, exist_ok=True)
xlsx = os.path.join(SALIDA, "Conciliacion_Octubre_2026.xlsx")
wb.save(xlsx)

# resumen en JSON para el README y la captura
res = {"ordenes": len(det), "pagadas": int((det["Estado en el sistema"] == "Pagada").sum()), "conciliadas": len(conc),
       "alt_aut": n_alt_aut, "alt_pag": n_alt_pag, "dif_total": dif_total, "explicada": explicada, "sin_explicar": sin_explicar,
       "por_medio": pm.to_dict("records"), "total": {k: float(v) for k, v in tot.items()},
       "categorias": cats.to_dict("records"), "acreditaciones": acr.Resultado.value_counts().to_dict()}
with open(os.path.join(SALIDA, "resumen.json"), "w", encoding="utf-8") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=1, default=float)
print(json.dumps({k: v for k, v in res.items() if k not in ("por_medio", "total")}, ensure_ascii=False, indent=1, default=float))
print("Excel:", os.path.normpath(xlsx))
