# -*- coding: utf-8 -*-
"""Datos ficticios de una fábrica de pastas: 6 planillas mensuales de ventas con formatos distintos,
catálogo de productos y producción diaria por línea. Uso: python generar_datos.py <carpeta_destino>"""
import datetime as dt
import os
import random
import sys

from openpyxl import Workbook
from openpyxl.styles import Font

random.seed(1984)
DEST = sys.argv[1]
DATOS = os.path.join(DEST, "datos")
for sub in ("ventas", "maestros", "produccion"):
    os.makedirs(os.path.join(DATOS, sub), exist_ok=True)

# Código, Producto, Línea, Kg por unidad, Precio lista, Costo unitario (pesos, valores ficticios)
PRODUCTOS = [
    ("PF-001", "Tallarines al huevo 500 g", "Pastas frescas", 0.50, 3200, 1650),
    ("PF-002", "Ñoquis de papa 1 kg", "Pastas frescas", 1.00, 4800, 2300),
    ("PF-003", "Ravioles de ricota 500 g", "Pastas frescas", 0.50, 4500, 2350),
    ("PF-004", "Sorrentinos de jamón y queso 500 g", "Pastas frescas", 0.50, 5600, 2950),
    ("PF-005", "Capelettinis de pollo 500 g", "Pastas frescas", 0.50, 5200, 2700),
    ("PF-006", "Fideos spinaci 500 g", "Pastas frescas", 0.50, 3400, 1750),
    ("TE-001", "Tapas de empanadas criollas x12", "Tapas de empanadas", 0.48, 1900, 880),
    ("TE-002", "Tapas de empanadas de hojaldre x12", "Tapas de empanadas", 0.48, 2100, 990),
    ("TE-003", "Tapas para copetín x24", "Tapas de empanadas", 0.40, 2300, 1050),
    ("TE-004", "Tapas para horno x12", "Tapas de empanadas", 0.50, 2000, 930),
    ("TE-005", "Tapas integrales x12", "Tapas de empanadas", 0.48, 2400, 1150),
    ("PA-001", "Tapas de pascualina criolla x2", "Pascualinas", 0.40, 1800, 820),
    ("PA-002", "Tapas de pascualina de hojaldre x2", "Pascualinas", 0.40, 2000, 940),
    ("PA-003", "Tapas para tarta integral x2", "Pascualinas", 0.40, 2200, 1060),
]
CLIENTES = {
    "Mayorista": ["Distribuidora Norte", "Mayorista Central", "Distribuidora del Oeste", "Logística Sur Alimentos"],
    "Supermercados": ["Supermercado El Sol", "Supermercado La Estrella", "Autoservicio San Martín", "Supermercado Plaza",
                      "Hiper Familia", "Autoservicio Las Flores"],
    "Almacenes": ["Almacén Don Pedro", "Almacén La Esquina", "Almacén Doña Rosa", "Almacén El Progreso",
                  "Despensa Mi Barrio", "Almacén San Cayetano", "Despensa Los Álamos", "Almacén El Trébol",
                  "Despensa La Unión", "Almacén Santa Rita"],
    "Rotiserías": ["Rotisería La Nonna", "Rotisería El Buen Sabor", "Casa de Comidas Lo de Juan", "Rotisería Don Carlos",
                   "Rotisería La Familia", "Casa de Empanadas El Horno"],
}
CANAL = {  # pedidos por cliente y mes, rango de unidades por renglón, descuento sobre lista
    "Mayorista": (8, (60, 300), 0.12),
    "Supermercados": (6, (20, 120), 0.06),
    "Almacenes": (4, (5, 36), 0.00),
    "Rotiserías": (6, (12, 80), 0.03),
}
MESES = [(2026, 5), (2026, 6), (2026, 7), (2026, 8), (2026, 9), (2026, 10)]
ESTACION = {5: 1.00, 6: 1.12, 7: 1.18, 8: 1.08, 9: 0.98, 10: 1.03}  # más pasta en invierno


def dias_habiles(anio, mes):
    d = dt.date(anio, mes, 1)
    while d.month == mes:
        if d.weekday() < 6:  # lunes a sábado
            yield d
        d += dt.timedelta(days=1)


def renglones_mes(anio, mes):
    dias = list(dias_habiles(anio, mes))
    ajuste_precio = 1 - 0.025 * (10 - mes)  # lista de octubre; meses anteriores, más baratos
    filas = []
    for canal, clientes in CLIENTES.items():
        pedidos, (umin, umax), desc = CANAL[canal]
        for cliente in clientes:
            for _ in range(pedidos):
                fecha = random.choice(dias)
                pool = PRODUCTOS if canal != "Rotiserías" else [p for p in PRODUCTOS if p[2] != "Pastas frescas"] + PRODUCTOS[:2]
                for prod in random.sample(pool, random.randint(3, 6)):
                    factor = ESTACION[mes] if prod[2] == "Pastas frescas" else 1.0
                    cant = max(1, round(random.randint(umin, umax) * factor))
                    precio = round(prod[4] * ajuste_precio * (1 - desc), 1)
                    filas.append((fecha, cliente, canal, prod[0], cant, precio))
    filas.sort(key=lambda f: f[0])
    return filas


def guardar(nombre, hoja, encabezado, filas, fecha_como_texto=False):
    wb = Workbook()
    ws = wb.active
    ws.title = hoja
    ws.append(encabezado)
    for c in ws[1]:
        c.font = Font(bold=True)
    for f in filas:
        ws.append(list(f))
    if not fecha_como_texto:
        for (celda,) in ws.iter_rows(min_row=2, max_col=1):
            if isinstance(celda.value, dt.date):
                celda.number_format = "dd/mm/yyyy"
    for col, ancho in zip("ABCDEFG", (12, 30, 16, 14, 10, 14, 16)):
        ws.column_dimensions[col].width = ancho
    wb.save(nombre)


# Cada mes llega con un formato distinto, como pasa con las planillas reales.
for anio, mes in MESES:
    filas = renglones_mes(anio, mes)
    archivo = os.path.join(DATOS, "ventas", f"Ventas_{anio}-{mes:02d}.xlsx")
    if mes == 5:  # formato prolijo
        guardar(archivo, "Ventas", ["Fecha", "Cliente", "Canal", "Código", "Cantidad", "Precio unitario"], filas)
    elif mes == 6:  # todo en mayúsculas
        filas = [(f, c.upper(), ca.upper(), p, q, pr) for f, c, ca, p, q, pr in filas]
        guardar(archivo, "VENTAS JUNIO", ["FECHA", "RAZÓN SOCIAL", "CANAL", "COD. PRODUCTO", "CANT.", "PRECIO"], filas)
    elif mes == 7:  # fechas como texto, códigos en minúscula, espacios de más
        filas = [(f.strftime("%d/%m/%Y"), " " + c + " ", ca + " ", p.lower(), q, pr) for f, c, ca, p, q, pr in filas]
        guardar(archivo, "Hoja1", ["fecha venta", "cliente", "canal de venta", "codigo", "unidades", "precio unit."],
                filas, fecha_como_texto=True)
    elif mes == 8:  # sin columna de precio y con renglones vacíos
        sin_precio = []
        for i, (f, c, ca, p, q, pr) in enumerate(filas):
            sin_precio.append((f, c, ca, p, q))
            if i % 97 == 0:
                sin_precio.append((None, None, None, None, None))
        guardar(archivo, "Agosto", ["Fecha", "Cliente", "Canal", "Código", "Cantidad"], sin_precio)
    elif mes == 9:  # números como texto con coma decimal
        filas = [(f, c, ca, p, str(q), f"{pr:.1f}".replace(".", ",")) for f, c, ca, p, q, pr in filas]
        guardar(archivo, "Ventas", ["Fecha de venta", "Razon social", "Canal", "Código", "Cantidad", "Precio unitario"], filas)
    else:  # octubre: una columna extra que no se usa
        filas = [(f, c, ca, p, q, pr, "") for f, c, ca, p, q, pr in filas]
        guardar(archivo, "Ventas", ["Fecha", "Cliente", "Canal", "Código", "Cantidad", "Precio unitario", "Observaciones"], filas)
    print(os.path.basename(archivo), len(filas), "renglones")

guardar(os.path.join(DATOS, "maestros", "Productos.xlsx"), "Productos",
        ["Código", "Producto", "Línea", "Kg por unidad", "Precio lista", "Costo unitario"], PRODUCTOS)

MERMA = {"Pastas frescas": (0.035, 0.055), "Tapas de empanadas": (0.020, 0.035), "Pascualinas": (0.025, 0.040)}
KG = {"Pastas frescas": (900, 1400), "Tapas de empanadas": (700, 1000), "Pascualinas": (200, 350)}
prod = []
for anio, mes in MESES:
    for d in dias_habiles(anio, mes):
        for linea in KG:
            kg = random.randint(*KG[linea]) * (ESTACION[mes] if linea == "Pastas frescas" else 1.0)
            lo, hi = MERMA[linea]
            if linea == "Pastas frescas" and mes == 7:
                lo, hi = 0.060, 0.075  # una línea con problema en julio, para que el tablero lo muestre
            prod.append((d, linea, round(kg), round(kg * random.uniform(lo, hi), 1)))
guardar(os.path.join(DATOS, "produccion", "Produccion_2026.xlsx"), "Produccion",
        ["Fecha", "Línea", "Kg producidos", "Kg merma"], prod)
print("Produccion_2026.xlsx", len(prod), "renglones")
