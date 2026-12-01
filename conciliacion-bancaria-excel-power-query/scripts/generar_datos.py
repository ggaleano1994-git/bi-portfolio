# -*- coding: utf-8 -*-
"""Genera los datos ficticios del demo de conciliación bancaria (octubre de 2026).

Distribuidora inventada con tres cuentas corrientes en tres bancos inventados. Cada banco entrega el extracto
en un formato distinto, como pasa en la realidad:
  - Banco Norte: CSV separado por punto y coma, fechas dd/mm/aaaa, importes con coma decimal y débito/crédito separados.
  - Banco Litoral: Excel con 4 renglones de encabezado antes de la tabla, fechas escritas como texto e importe con signo.
  - Banco Federal: Excel con débitos y créditos en columnas separadas y un renglón de totales al final.
El mayor de bancos sale del ERP con todas las cuentas juntas (Debe / Haber).

Diferencias inyectadas a propósito: cheques emitidos que el proveedor todavía no cobró, depósitos de fin de mes que el
banco acredita en noviembre, gastos e impuestos bancarios sin registrar, intereses sin registrar, un débito automático
sin registrar, un error de tipeo en el mayor y movimientos que el banco registra uno o dos días después.
"""
import csv
import datetime as dt
import os
import random

from openpyxl import Workbook

random.seed(31)
RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
for sub in ("extractos", "mayor", "maestros"):
    os.makedirs(os.path.join(RAIZ, sub), exist_ok=True)

CUENTAS = [  # cuenta contable, banco, descripción, saldo inicial al 30/09 (conciliado), cobranzas, pagos, cheques
    ("1.1.02.01", "Banco Norte", "Banco Norte Cta. Cte. 0123/4", 18450320.55, 62, 30, 22),
    ("1.1.02.02", "Banco Litoral", "Banco Litoral Cta. Cte. 98765/1", 7230110.00, 41, 21, 12),
    ("1.1.02.03", "Banco Federal", "Banco Federal Cta. Cte. 555-2", 3905780.40, 26, 12, 8),
]
CLIENTES = ["Almacén San Martín", "Supermercado El Sol", "Kiosco La Esquina", "Autoservicio Mitre", "Mayorista Paraná",
            "Despensa Doña Rosa", "Minimercado Belgrano", "Almacén Los Pinos", "Super Familia", "Distribuidora Norte Grande"]
PROVEEDORES = ["Lácteos del Valle", "Molino Santa Clara", "Bebidas del Litoral", "Envases Mesopotamia", "Transporte Rápido",
               "Frigorífico Guaraní", "Papelera Central", "Aceitera Ibera"]
DIAS = [dt.date(2026, 10, d) for d in range(1, 32) if dt.date(2026, 10, d).weekday() < 5 and d != 12]  # 12/10 feriado
CIERRE = dt.date(2026, 10, 31)


def habil_mas(d, n):
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def cuit():
    return f"30-{random.randint(50000000, 71999999)}-{random.randint(0, 9)}"


def monto(a, b):
    return round(random.uniform(a, b) / 100) * 100.0


resumen = {}
mayor, extractos = [], {}
n_rec, n_op, n_chq, n_as = 1200, 560, 18400, 5000
for cod, banco, desc, saldo, n_c, n_p, n_ch in CUENTAS:
    ext = []  # (fecha banco, concepto, referencia, importe)
    lib = []  # (fecha libros, comprobante, concepto, importe)
    for _ in range(n_c):  # cobranzas por transferencia: el banco las acredita el mismo día o el siguiente
        d, imp, cli = random.choice(DIAS), monto(80000, 2500000), random.choice(CLIENTES)
        n_rec += 1
        lib.append((d, f"REC 0001-{n_rec:08d}", f"Cobranza {cli}", imp))
        fb = habil_mas(d, random.choice([0, 0, 0, 1]))
        if fb <= CIERRE:
            ext.append((fb, f"TRANSF. RECIBIDA CUIT {cuit()}", f"{random.randint(10**7, 10**8 - 1)}", imp))
        else:
            lib[-1] = (d, lib[-1][1], lib[-1][2], imp)  # queda como depósito en tránsito
    for _ in range(n_p):  # pagos a proveedores por transferencia
        d, imp, prov = random.choice(DIAS), monto(150000, 3200000), random.choice(PROVEEDORES)
        n_op += 1
        lib.append((d, f"OP 0001-{n_op:08d}", f"Pago a {prov}", -imp))
        ext.append((d, f"TRANSF. ENVIADA {prov.upper()}", f"{random.randint(10**7, 10**8 - 1)}", -imp))
    for _ in range(n_ch):  # cheques emitidos: se debitan cuando el proveedor los cobra
        d, imp, prov = random.choice(DIAS), monto(90000, 1800000), random.choice(PROVEEDORES)
        n_chq += 1
        lib.append((d, f"CHQ {n_chq:08d}", f"Cheque a {prov}", -imp))
        fb = habil_mas(d, random.randint(2, 18))
        if fb <= CIERRE:
            ext.append((fb, f"PAGO CHEQUE {n_chq:08d}", f"{n_chq:08d}", -imp))
    for d in (dt.date(2026, 10, 29), dt.date(2026, 10, 30)):  # depósitos de cheques de terceros de fin de mes (48 h de clearing)
        imp = monto(300000, 1900000)
        lib.append((d, f"DEP {random.randint(100000, 999999)}", "Depósito de cheques de terceros", imp))
    # gastos e impuestos que solo aparecen en el extracto
    com = {"Banco Norte": 38500.0, "Banco Litoral": 27900.0, "Banco Federal": 19800.0}[banco]
    ext.append((dt.date(2026, 10, 31), "COMISION MANTENIMIENTO CUENTA", "", -com))
    ext.append((dt.date(2026, 10, 31), "IVA 21% S/COMISIONES", "", -round(com * 0.21, 2)))
    for d in DIAS:  # impuesto a los débitos y créditos (0,6 %) sobre el movimiento de cada día
        mov = sum(abs(e[3]) for e in ext if e[0] == d and "TRANSF" in e[1] or e[0] == d and "CHEQUE" in e[1])
        if mov:
            ext.append((d, "IMPUESTO LEY 25413 DEB/CRED", "", -round(mov * 0.006, 2)))
    if banco == "Banco Federal":
        ext.append((dt.date(2026, 10, 30), "INTERESES CUENTA REMUNERADA", "", 41275.18))
    if banco == "Banco Litoral":
        ext.append((dt.date(2026, 10, 20), "DEBITO AUTOMATICO SEGURO INTEGRAL COMERCIO", "POL 77120", -86340.0))
    if banco == "Banco Norte":  # error de tipeo en el mayor: 1.532.000 cargado como 1.523.000
        d = dt.date(2026, 10, 14)
        n_op += 1
        lib.append((d, f"OP 0001-{n_op:08d}", "Pago a Aceitera Ibera", -1523000.0))
        ext.append((d, "TRANSF. ENVIADA ACEITERA IBERA", f"{random.randint(10**7, 10**8 - 1)}", -1532000.0))
    ext.sort(key=lambda e: (e[0], e[3] < 0))
    lib.sort(key=lambda x: x[0])
    extractos[banco] = (ext, saldo)
    for f, comp, conc, imp in lib:
        n_as += 1
        mayor.append((cod, desc, f, n_as, comp, conc, imp if imp > 0 else 0.0, -imp if imp < 0 else 0.0))
    resumen[banco] = {"extracto": round(saldo + sum(e[3] for e in ext), 2), "libros": round(saldo + sum(x[3] for x in lib), 2)}


def ar(n):  # 1234567.8 -> "1.234.567,80"
    return f"{n:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


# Banco Norte: CSV
ext, saldo = extractos["Banco Norte"]
with open(os.path.join(RAIZ, "extractos", "Banco_Norte_2026-10.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["Fecha", "Concepto", "Referencia", "Débito", "Crédito", "Saldo"])
    for f, conc, ref, imp in ext:
        saldo += imp
        w.writerow([f.strftime("%d/%m/%Y"), conc, ref, ar(-imp) if imp < 0 else "", ar(imp) if imp > 0 else "", ar(saldo)])

# Banco Litoral: Excel con encabezado de 4 renglones, fecha como texto, importe con signo
ext, saldo = extractos["Banco Litoral"]
wb = Workbook()
ws = wb.active
ws.title = "Movimientos"
ws.append(["BANCO LITORAL - Extracto de cuenta"])
ws.append(["Cuenta: Cta. Cte. 98765/1 - Distribuidora (ficticia)"])
ws.append(["Período: 01/10/2026 al 31/10/2026"])
ws.append([])
ws.append(["Fecha Mov.", "Descripción", "Nro. Comprobante", "Importe", "Saldo"])
for f, conc, ref, imp in ext:
    saldo += imp
    ws.append([f.isoformat(), conc.title(), ref, imp, round(saldo, 2)])
wb.save(os.path.join(RAIZ, "extractos", "Banco_Litoral_2026-10.xlsx"))

# Banco Federal: Excel con débitos y créditos separados y renglón de totales
ext, _ = extractos["Banco Federal"]
wb = Workbook()
ws = wb.active
ws.title = "Extracto"
ws.append(["Fecha", "Concepto", "Comprobante", "Débitos", "Créditos"])
for f, conc, ref, imp in ext:
    ws.append([dt.datetime.combine(f, dt.time()), conc, ref, -imp if imp < 0 else None, imp if imp > 0 else None])
ws.append([])
ws.append([None, "Totales", None, round(sum(-e[3] for e in ext if e[3] < 0), 2), round(sum(e[3] for e in ext if e[3] > 0), 2)])
wb.save(os.path.join(RAIZ, "extractos", "Banco_Federal_2026-10.xlsx"))

# Mayor del ERP
wb = Workbook()
ws = wb.active
ws.title = "Mayor"
ws.append(["Cuenta", "Descripción cuenta", "Fecha", "Asiento", "Comprobante", "Concepto", "Debe", "Haber"])
for cod, desc, f, asi, comp, conc, debe, haber in mayor:
    ws.append([cod, desc, dt.datetime.combine(f, dt.time()), asi, comp, conc, debe, haber])
wb.save(os.path.join(RAIZ, "mayor", "Mayor_bancos_2026-10.xlsx"))

# Maestro de cuentas con el saldo inicial (septiembre quedó conciliado)
wb = Workbook()
ws = wb.active
ws.title = "Cuentas"
ws.append(["Cuenta", "Banco", "Descripción", "Saldo inicial"])
for cod, banco, desc, saldo, *_ in CUENTAS:
    ws.append([cod, banco, desc, saldo])
wb.save(os.path.join(RAIZ, "maestros", "Cuentas.xlsx"))

for b, r in resumen.items():
    print(f"{b}: saldo extracto {ar(r['extracto'])} · saldo libros {ar(r['libros'])} · movimientos extracto {len(extractos[b][0])}")
print("Asientos del mayor:", len(mayor))
