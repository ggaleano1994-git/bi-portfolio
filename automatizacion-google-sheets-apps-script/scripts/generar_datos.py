# -*- coding: utf-8 -*-
"""Genera la planilla de ejemplo del demo: ventas diarias de 4 sucursales de una cadena de cafeterías ficticia.

Salida: ../datos/Ventas_sucursales.xlsx, con una pestaña por sucursal (2 al 29 de noviembre de 2026, turnos mañana y tarde).
Ningún dato corresponde a una empresa real.

Cada sucursal carga a su manera, como pasa en la vida real; los problemas son a propósito:
  - Centro ........ sin problemas (formato de referencia)
  - Costanera ..... fechas escritas como texto ("02/11/2026")
  - Shopping ...... importes escritos como texto con coma decimal ("412.350,47") y una fila duplicada
  - Universidad ... encabezados en mayúsculas con otros nombres y un día sin cargar (18/11)
"""
import datetime as dt
import os
import random

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

random.seed(2026)
SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos", "Ventas_sucursales.xlsx")

DESDE, HASTA = dt.date(2026, 11, 2), dt.date(2026, 11, 29)
BASE = {"Centro": 430000, "Costanera": 390000, "Shopping": 520000, "Universidad": 270000}
# factor por día de la semana (lunes a domingo)
FACTOR = {"Centro": [1.0, 1.0, 1.0, 1.05, 1.1, 0.85, 0.7],
          "Costanera": [0.8, 0.8, 0.85, 0.9, 1.1, 1.35, 1.4],
          "Shopping": [0.85, 0.85, 0.9, 0.95, 1.1, 1.4, 1.3],
          "Universidad": [1.1, 1.15, 1.15, 1.1, 1.0, 0.45, 0.3]}
CRECIMIENTO_ULTIMA_SEMANA = {"Centro": 1.06, "Costanera": 1.12, "Shopping": 0.95, "Universidad": 1.02}
TICKET = {"Centro": 7200, "Costanera": 8400, "Shopping": 7900, "Universidad": 5600}
SPLIT = {"Mañana": 0.46, "Tarde": 0.54}
COMENTARIOS = ["Corte de luz 40 min", "Faltó un mozo", "Promo 2x1 en medialunas", "Lluvia toda la tarde", "Se rompió la cafetera 1 h"]
DIA_SIN_CARGAR = dt.date(2026, 11, 18)
DUPLICADA = (dt.date(2026, 11, 25), "Tarde")


def es_ar(n):
    """412350.47 -> '412.350,47'"""
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


wb = Workbook()
wb.remove(wb.active)
total_filas = 0
for suc, base in BASE.items():
    ws = wb.create_sheet(suc)
    enc = ["FECHA", "TURNO", "VENTAS ($)", "CANT. TICKETS", "COMENTARIOS"] if suc == "Universidad" else \
        ["Fecha", "Turno", "Ventas", "Tickets", "Comentarios"]
    ws.append(enc)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill("solid", fgColor="D9E1F2")
    d = DESDE
    while d <= HASTA:
        for turno, parte in SPLIT.items():
            crec = CRECIMIENTO_ULTIMA_SEMANA[suc] if d >= dt.date(2026, 11, 23) else 1.0
            ventas = round(base * FACTOR[suc][d.weekday()] * crec * parte * random.uniform(0.88, 1.12), 2)
            tickets = round(ventas / TICKET[suc] * random.uniform(0.95, 1.05))
            comentario = random.choice(COMENTARIOS) if random.random() < 0.06 else None
            if suc == "Universidad" and d == DIA_SIN_CARGAR:
                continue
            fila = [d, turno, ventas, tickets, comentario]
            if suc == "Costanera":
                fila[0] = d.strftime("%d/%m/%Y")
            if suc == "Shopping":
                fila[2] = es_ar(ventas)
            ws.append(fila)
            total_filas += 1
            if suc == "Shopping" and (d, turno) == DUPLICADA:
                ws.append(fila)  # alguien pegó la fila dos veces
                total_filas += 1
        d += dt.timedelta(days=1)
    for row in ws.iter_rows(min_row=2):
        if isinstance(row[0].value, dt.date):
            row[0].number_format = "dd/mm/yyyy"
        if isinstance(row[2].value, float):
            row[2].number_format = "#,##0.00"
    for col, w in zip("ABCDE", (12, 10, 14, 14, 28)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"

os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
wb.save(SALIDA)
print(f"Planilla: {os.path.normpath(SALIDA)} · {len(BASE)} sucursales · {total_filas} filas")
