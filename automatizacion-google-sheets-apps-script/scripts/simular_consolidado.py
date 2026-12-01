# -*- coding: utf-8 -*-
"""Simula en Python lo que hace Codigo.gs, con las MISMAS reglas, para validar la lógica sin una cuenta de Google.

Uso:  python scripts/simular_consolidado.py
Lee ../datos/Ventas_sucursales.xlsx y genera:
  - ../salida/Resultado_simulado.xlsx (hojas Consolidado, Alertas y Resumen, como las deja el script)
  - ../salida/resultado.json (números clave y el HTML del mail, para comparar con el script real)
  - ../salida/hojas_origen.json (valores crudos de las hojas, para scripts/probar_codigo_gs.js)

Cada función tiene su equivalente en Codigo.gs con el mismo nombre (sin el guion bajo final).
"""
import datetime as dt
import json
import os
import re
import unicodedata

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
FUENTES = ["Centro", "Costanera", "Shopping", "Universidad"]
DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"]
AZUL = "#1F3864"
MAX_ALERTAS_MAIL = 10


# ------------------------------------------------------------------ auxiliares (mismas reglas que Codigo.gs)
def sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def mapear_columnas(enc):
    col = {"fecha": -1, "turno": -1, "ventas": -1, "tickets": -1}
    for i, e in enumerate(enc):
        t = sin_tildes(str(e or "")).lower()
        if col["fecha"] < 0 and "fecha" in t:
            col["fecha"] = i
        elif col["turno"] < 0 and "turno" in t:
            col["turno"] = i
        elif col["tickets"] < 0 and "ticket" in t:
            col["tickets"] = i
        elif col["ventas"] < 0 and ("venta" in t or "importe" in t or "total" in t):
            col["ventas"] = i
    return col


def fecha_valida(a, m, d):
    try:
        return dt.date(a, m, d).isoformat(), True
    except ValueError:
        return None, False


def leer_fecha(v):
    if isinstance(v, (dt.datetime, dt.date)):
        return (v.date() if isinstance(v, dt.datetime) else v).isoformat(), False
    s = str("" if v is None else v).strip()
    m = re.match(r"^(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2}|\d{4})$", s)
    if m:
        return fecha_valida(int("20" + m[3] if len(m[3]) == 2 else m[3]), int(m[2]), int(m[1]))
    m = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m:
        return fecha_valida(int(m[1]), int(m[2]), int(m[3]))
    return None, False


def leer_numero(v):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v), False
    s = re.sub(r"[$\s]", "", str("" if v is None else v))
    if s == "":
        return None, False
    if "," in s:
        s = s.replace(".", "").replace(",", ".", 1)
    elif re.match(r"^-?\d{1,3}(\.\d{3})+$", s):
        s = s.replace(".", "")
    try:
        return float(s), True
    except ValueError:
        return None, False


def normalizar_turno(v):
    t = sin_tildes(str(v or "")).strip().lower()
    if t.startswith("man"):
        return "Mañana"
    if t.startswith("tar"):
        return "Tarde"
    if t.startswith("noc"):
        return "Noche"
    return str(v or "").strip() or "Único"


def sumar_dias(clave, n):
    return (dt.date.fromisoformat(clave) + dt.timedelta(days=n)).isoformat()


def corta(clave):
    return clave[8:10] + "/" + clave[5:7]


def dia_largo(clave):
    return DIAS[(dt.date.fromisoformat(clave).weekday() + 1) % 7] + " " + corta(clave)


def pesos(n):
    r = f"{round(abs(n)):,}".replace(",", ".")
    return ("-$ " if n < 0 else "$ ") + r


def porcentaje(v):
    if v is None:
        return "s/d"
    return ("+" if v > 0 else "") + f"{v * 100:.1f}".replace(".", ",") + " %"


def color_variacion(v):
    if v is None:
        return "#666666"
    return "#548235" if v >= 0 else "#C00000"


# ------------------------------------------------------------------ proceso
def consolidar(libro):
    filas, alertas, vistos, corregidas = [], [], {}, 0
    for suc in FUENTES:
        if suc not in libro.sheetnames:
            alertas.append({"tipo": "Hoja no encontrada", "sucursal": suc, "fecha": "", "detalle": f'No existe la hoja "{suc}"'})
            continue
        valores = [list(r) for r in libro[suc].iter_rows(values_only=True)]
        if len(valores) < 2:
            continue
        col = mapear_columnas(valores[0])
        if col["fecha"] < 0 or col["ventas"] < 0:
            alertas.append({"tipo": "Encabezados", "sucursal": suc, "fecha": "", "detalle": "No se encontraron las columnas de fecha o de ventas"})
            continue
        for i, r in enumerate(valores[1:], start=1):
            if all(v in ("", None) for v in r):
                continue
            fila_hoja = i + 1
            fecha, f_corr = leer_fecha(r[col["fecha"]])
            ventas, v_corr = leer_numero(r[col["ventas"]])
            tickets, t_corr = leer_numero(r[col["tickets"]]) if col["tickets"] >= 0 else (None, False)
            turno = normalizar_turno(r[col["turno"]]) if col["turno"] >= 0 else "Único"
            if not fecha or ventas is None:
                alertas.append({"tipo": "Dato inválido", "sucursal": suc, "fecha": fecha or "", "detalle": f"Fila {fila_hoja}: revisar la fecha o el importe"})
                continue
            clave = f"{suc}|{fecha}|{turno}"
            if clave in vistos:
                alertas.append({"tipo": "Duplicado", "sucursal": suc, "fecha": fecha,
                                "detalle": f"La fila {fila_hoja} repite el turno {turno} de la fila {vistos[clave]}; no se suma"})
                continue
            vistos[clave] = fila_hoja
            corr = [t for t, c in (("fecha escrita como texto", f_corr), ("importe escrito como texto", v_corr),
                                   ("tickets escritos como texto", t_corr)) if c]
            corregidas += bool(corr)
            filas.append({"sucursal": suc, "fecha": fecha, "turno": turno, "ventas": ventas, "tickets": tickets or 0,
                          "correccion": ", ".join(corr)})
    fechas = sorted(x["fecha"] for x in filas)
    desde, hasta = fechas[0], fechas[-1]
    for suc in FUENTES:
        con_datos = {x["fecha"] for x in filas if x["sucursal"] == suc}
        d = desde
        while d <= hasta:
            if d not in con_datos:
                alertas.append({"tipo": "Día sin cargar", "sucursal": suc, "fecha": d, "detalle": "No hay ventas cargadas ese día"})
            d = sumar_dias(d, 1)
    filas.sort(key=lambda a: (a["fecha"], FUENTES.index(a["sucursal"]), a["turno"]))
    return {"filas": filas, "alertas": alertas, "corregidas": corregidas, "desde": desde, "hasta": hasta}


def resumir(res):
    hasta = res["hasta"]
    sem_desde, ant_hasta, ant_desde = sumar_dias(hasta, -6), sumar_dias(hasta, -7), sumar_dias(hasta, -13)

    def sumar(suc, d1, d2, campo):
        return sum(x[campo] for x in res["filas"] if (not suc or x["sucursal"] == suc) and d1 <= x["fecha"] <= d2)

    sucursales = []
    for suc in FUENTES:
        semana, anterior = sumar(suc, sem_desde, hasta, "ventas"), sumar(suc, ant_desde, ant_hasta, "ventas")
        tickets = sumar(suc, sem_desde, hasta, "tickets")
        sucursales.append({"sucursal": suc, "semana": semana, "anterior": anterior,
                           "variacion": semana / anterior - 1 if anterior else None, "tickets": tickets,
                           "ticketPromedio": semana / tickets if tickets else None, "ayer": sumar(suc, hasta, hasta, "ventas")})
    total = {"sucursal": "Total"}
    for k in ("semana", "anterior", "tickets", "ayer"):
        total[k] = sum(s[k] for s in sucursales)
    total["variacion"] = total["semana"] / total["anterior"] - 1 if total["anterior"] else None
    total["ticketPromedio"] = total["semana"] / total["tickets"] if total["tickets"] else None
    por_dia, d = [], sem_desde
    while d <= hasta:
        por_dia.append({"fecha": d, "valores": [sumar(s, d, d, "ventas") for s in FUENTES], "total": sumar(None, d, d, "ventas")})
        d = sumar_dias(d, 1)
    mismo = sumar(None, ant_hasta, ant_hasta, "ventas")
    return {"semDesde": sem_desde, "hasta": hasta, "antDesde": ant_desde, "antHasta": ant_hasta, "sucursales": sucursales,
            "total": total, "porDia": por_dia, "ayer": total["ayer"], "mismoDiaAnterior": mismo,
            "variacionAyer": total["ayer"] / mismo - 1 if mismo else None}


def armar_mail(res, url):
    r = res["resumen"]
    td = "padding:6px 10px;border-bottom:1px solid #e3e3e3;"
    num = td + "text-align:right;white-space:nowrap;"
    filas = ""
    for s in r["sucursales"] + [r["total"]]:
        neg = "font-weight:bold;background:#DCE6F2;" if s["sucursal"] == "Total" else ""
        filas += (f'<tr><td style="{td}{neg}">{s["sucursal"]}</td><td style="{num}{neg}">{pesos(s["ayer"])}</td>'
                  f'<td style="{num}{neg}">{pesos(s["semana"])}</td>'
                  f'<td style="{num}{neg}color:{color_variacion(s["variacion"])}">{porcentaje(s["variacion"])}</td></tr>')
    alertas = "".join(f'<li>{a["tipo"]} · {a["sucursal"]}{" · " + corta(a["fecha"]) if a["fecha"] else ""}: {a["detalle"]}</li>'
                      for a in res["alertas"][:MAX_ALERTAS_MAIL])
    resto = f'<li>… y {len(res["alertas"]) - MAX_ALERTAS_MAIL} más en la planilla.</li>' if len(res["alertas"]) > MAX_ALERTAS_MAIL else ""
    html = (f'<div style="font-family:Arial,Helvetica,sans-serif;color:#1a1a1a;max-width:620px">'
            f'<h2 style="color:{AZUL};margin:0 0 4px">Ventas del {dia_largo(r["hasta"])}</h2>'
            f'<p style="margin:0 0 14px;color:#666">Resumen automático de las {len(FUENTES)} sucursales</p>'
            f'<p style="font-size:28px;font-weight:bold;color:{AZUL};margin:0">{pesos(r["ayer"])}</p>'
            f'<p style="margin:2px 0 18px;color:{color_variacion(r["variacionAyer"])}">{porcentaje(r["variacionAyer"])}'
            f' contra el {dia_largo(r["antHasta"])}</p>'
            f'<table style="border-collapse:collapse;width:100%;font-size:14px">'
            f'<tr style="background:{AZUL};color:#fff"><th style="{td}text-align:left">Sucursal</th>'
            f'<th style="{num}">{corta(r["hasta"])}</th><th style="{num}">Últimos 7 días</th>'
            f'<th style="{num}">vs. semana anterior</th></tr>{filas}</table>'
            + (f'<p style="margin:18px 0 4px;font-weight:bold;color:#C00000">Para revisar ({len(res["alertas"])})</p>'
               f'<ul style="margin:0;padding-left:20px;font-size:14px">{alertas}{resto}</ul>' if alertas else
               '<p style="margin:18px 0 0;color:#548235">Sin alertas: todas las sucursales cargaron bien.</p>')
            + f'<p style="margin:20px 0 0;font-size:13px;color:#666">Detalle completo: <a href="{url}">abrir la planilla</a></p>'
            '</div>')
    return {"asunto": f'Ventas del {dia_largo(r["hasta"])}: {pesos(r["ayer"])}', "html": html}


# ------------------------------------------------------------------ ejecución
if __name__ == "__main__":
    libro = load_workbook(os.path.join(RAIZ, "datos", "Ventas_sucursales.xlsx"))
    res = consolidar(libro)
    res["resumen"] = resumir(res)
    mail = armar_mail(res, "https://docs.google.com/spreadsheets/d/ID-DE-TU-PLANILLA")

    # Excel con las hojas que deja el script
    wb = Workbook()
    azul, blanco = PatternFill("solid", fgColor="1F3864"), Font(bold=True, color="FFFFFF")

    def hoja(nombre, enc, filas, formatos):
        ws = wb.create_sheet(nombre)
        ws.append(enc)
        for c in ws[1]:
            c.fill, c.font = azul, blanco
        for f in filas:
            ws.append(f)
        for col, fmt in formatos.items():
            for c in ws[col][1:]:
                c.number_format = fmt
        ws.freeze_panes = "A2"
        return ws

    wb.remove(wb.active)
    hoja("Consolidado", ["Sucursal", "Fecha", "Turno", "Ventas", "Tickets", "Ticket promedio", "Corrección aplicada"],
         [[x["sucursal"], dt.date.fromisoformat(x["fecha"]), x["turno"], x["ventas"], x["tickets"],
           x["ventas"] / x["tickets"] if x["tickets"] else None, x["correccion"]] for x in res["filas"]],
         {"B": "dd/mm/yyyy", "D": '"$"#,##0.00', "F": '"$"#,##0'})
    hoja("Alertas", ["Tipo", "Sucursal", "Fecha", "Detalle"],
         [[a["tipo"], a["sucursal"], dt.date.fromisoformat(a["fecha"]) if a["fecha"] else None, a["detalle"]] for a in res["alertas"]],
         {"C": "dd/mm/yyyy"})
    r = res["resumen"]
    hoja("Resumen", ["Sucursal", "Ventas última semana", "Semana anterior", "Variación", "Tickets", "Ticket promedio"],
         [[s["sucursal"], s["semana"], s["anterior"], s["variacion"], s["tickets"], s["ticketPromedio"]] for s in r["sucursales"] + [r["total"]]],
         {"B": '"$"#,##0', "C": '"$"#,##0', "D": "+0.0%;-0.0%;0.0%", "F": '"$"#,##0'})
    os.makedirs(os.path.join(RAIZ, "salida"), exist_ok=True)
    wb.save(os.path.join(RAIZ, "salida", "Resultado_simulado.xlsx"))

    # valores crudos de las hojas de origen, para que scripts/probar_codigo_gs.js corra el Codigo.gs real con Node
    crudos = {ws.title: [[{"d": v.date().isoformat()} if isinstance(v, dt.datetime) else ("" if v is None else v) for v in r]
                         for r in ws.iter_rows(values_only=True)] for ws in libro}
    with open(os.path.join(RAIZ, "salida", "hojas_origen.json"), "w", encoding="utf-8") as fh:
        json.dump(crudos, fh, ensure_ascii=False)

    salida = {"renglones": len(res["filas"]), "corregidas": res["corregidas"], "desde": res["desde"], "hasta": res["hasta"],
              "alertas": res["alertas"], "resumen": r, "mail": mail}
    with open(os.path.join(RAIZ, "salida", "resultado.json"), "w", encoding="utf-8") as fh:
        json.dump(salida, fh, ensure_ascii=False, indent=1)
    print(f'Renglones consolidados: {len(res["filas"])} · con formato corregido: {res["corregidas"]} · alertas: {len(res["alertas"])}')
    for a in res["alertas"]:
        print("  ", a["tipo"], a["sucursal"], a["fecha"], a["detalle"])
    print("Última semana:", pesos(r["total"]["semana"]), "· anterior:", pesos(r["total"]["anterior"]), "·", porcentaje(r["total"]["variacion"]))
    for s in r["sucursales"]:
        print("  ", s["sucursal"], pesos(s["semana"]), porcentaje(s["variacion"]), "ticket", pesos(s["ticketPromedio"]))
    print("Mail:", mail["asunto"])
