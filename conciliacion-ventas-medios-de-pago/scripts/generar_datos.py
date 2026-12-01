# -*- coding: utf-8 -*-
"""Genera los datos ficticios del demo de conciliación de ventas contra medios de pago.

Tienda online de indumentaria inventada, octubre de 2026. Ningún dato corresponde a una empresa real.
Se generan cuatro archivos en ../datos:
  - ordenes_sistema.csv ............ órdenes del sistema de ventas
  - mercadopago_operaciones.csv .... reporte de operaciones de Mercado Pago
  - payway_liquidaciones.csv ....... cupones liquidados por Payway (tarjetas)
  - extracto_banco.csv ............. extracto de la cuenta corriente del banco

Los errores se inyectan a propósito (cobros faltantes, duplicados, devoluciones, diferencias de importe,
cobros sin orden, órdenes sin código de autorización, transferencias hechas por otra persona) para que
el script de conciliación tenga algo que encontrar.
"""
import csv
import datetime as dt
import os
import random

random.seed(2026)
DATOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "datos")
os.makedirs(DATOS, exist_ok=True)

NOMBRES = ["Sofía", "Martina", "Valentina", "Camila", "Lucía", "Julieta", "Florencia", "Agustina", "Micaela", "Paula",
           "Mateo", "Santiago", "Joaquín", "Tomás", "Lautaro", "Facundo", "Nicolás", "Matías", "Franco", "Ignacio"]
APELLIDOS = ["González", "Rodríguez", "Gómez", "Fernández", "López", "Díaz", "Martínez", "Pérez", "Romero", "Sosa",
             "Álvarez", "Torres", "Ruiz", "Ramírez", "Flores", "Benítez", "Acosta", "Medina", "Herrera", "Aguirre",
             "Suárez", "Giménez", "Molina", "Castro", "Ortiz", "Silva", "Núñez", "Luna", "Juárez", "Cabrera"]
TARJETAS = ["VISA", "VISA", "VISA", "MASTERCARD", "MASTERCARD", "AMEX", "CABAL"]
INICIO = dt.datetime(2026, 10, 1)


def sin_tildes(s):
    return s.upper().translate(str.maketrans("ÁÉÍÓÚÜÑ", "AEIOUUN"))


def importe():
    # tickets de indumentaria entre $18.000 y $240.000, redondeados a $50
    return round(min(240000, max(18000, random.lognormvariate(11.0, 0.55))) / 50) * 50


def mas_dias_habiles(fecha, n):
    d = fecha
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


# ------------------------------------------------------------------ órdenes del sistema
ordenes = []
for i in range(2400):
    fecha = INICIO + dt.timedelta(days=random.randint(0, 30), hours=random.randint(8, 23), minutes=random.randint(0, 59))
    medio = random.choices(["Mercado Pago", "Tarjeta (Payway)", "Transferencia"], [55, 33, 12])[0]
    o = {
        "orden_id": f"PED-{10001 + i}",
        "fecha": fecha,
        "cliente": f"{random.choice(APELLIDOS)}, {random.choice(NOMBRES)}",
        "medio_pago": medio,
        "importe": importe(),
        "estado": random.choices(["Pagada", "Cancelada"], [97, 3])[0],
        "cod_autorizacion": "",
    }
    if medio == "Tarjeta (Payway)":
        o["cod_autorizacion"] = f"{random.randint(0, 999999):06d}"
    ordenes.append(o)
ordenes.sort(key=lambda o: o["fecha"])
for i, o in enumerate(ordenes):  # numeración correlativa por fecha, como en un sistema real
    o["orden_id"] = f"PED-{10001 + i}"


def elegir(medio, estado, n, excluir):
    pool = [o for o in ordenes if o["medio_pago"] == medio and o["estado"] == estado and o["orden_id"] not in excluir]
    elegidas = random.sample(pool, n)
    excluir.update(o["orden_id"] for o in elegidas)
    return {o["orden_id"] for o in elegidas}


# ------------------------------------------------------------------ Mercado Pago
usadas = set()
mp_faltantes = elegir("Mercado Pago", "Pagada", 18, usadas)
mp_duplicadas = elegir("Mercado Pago", "Pagada", 11, usadas)
mp_devueltas = elegir("Mercado Pago", "Pagada", 9, usadas)
mp_parciales = elegir("Mercado Pago", "Pagada", 7, usadas)
mp_canceladas_cobradas = elegir("Mercado Pago", "Cancelada", 4, usadas)

mp = []


def op_mp(ref, fecha, bruto, estado="approved"):
    comision = round(bruto * 0.0529, 2)
    iva = round(comision * 0.21, 2)
    ret = round(bruto * 0.01, 2)
    neto = 0.0 if estado == "refunded" else round(bruto - comision - iva - ret, 2)
    mp.append({
        "id_operacion": str(random.randint(10**10, 10**11 - 1)),
        "referencia_externa": ref,
        "fecha_aprobacion": (fecha + dt.timedelta(minutes=random.randint(1, 20))).strftime("%Y-%m-%d %H:%M:%S"),
        "estado": estado,
        "importe_bruto": f"{bruto:.2f}",
        "comision_mp": f"{comision:.2f}",
        "iva_comision": f"{iva:.2f}",
        "retencion_iibb": f"{ret:.2f}",
        "importe_neto": f"{neto:.2f}",
    })


for o in ordenes:
    if o["medio_pago"] != "Mercado Pago":
        continue
    oid = o["orden_id"]
    if o["estado"] == "Cancelada" and oid not in mp_canceladas_cobradas:
        continue
    if oid in mp_faltantes:
        continue
    if oid in mp_devueltas:
        op_mp(oid, o["fecha"], o["importe"], "refunded")
        continue
    bruto = o["importe"] * 0.9 if oid in mp_parciales else o["importe"]
    op_mp(oid, o["fecha"], bruto)
    if oid in mp_duplicadas:
        op_mp(oid, o["fecha"] + dt.timedelta(minutes=random.randint(1, 5)), o["importe"])
for _ in range(6):  # cobros por link de pago que nunca se cargaron en el sistema
    op_mp("", INICIO + dt.timedelta(days=random.randint(0, 30), hours=random.randint(9, 20)), importe())
random.shuffle(mp)

# ------------------------------------------------------------------ Payway (tarjetas)
pw_faltantes = elegir("Tarjeta (Payway)", "Pagada", 8, usadas)
pw_diferencias = elegir("Tarjeta (Payway)", "Pagada", 5, usadas)
pw_sin_autorizacion = elegir("Tarjeta (Payway)", "Pagada", 40, usadas)

payway = []


def cupon(fecha, aut, bruto):
    tarjeta = random.choice(TARJETAS)
    tasa = 0.018 if tarjeta != "AMEX" else 0.03
    arancel = round(bruto * tasa, 2)
    iva = round(arancel * 0.21, 2)
    ret = round(bruto * 0.01, 2)
    pago = mas_dias_habiles(fecha.date(), 2)
    payway.append({
        "nro_cupon": str(random.randint(1000, 9999)),
        "cod_autorizacion": aut,
        "fecha_operacion": fecha.strftime("%Y-%m-%d"),
        "fecha_pago": pago.strftime("%Y-%m-%d"),
        "tarjeta": tarjeta,
        "cuotas": random.choice([1, 1, 1, 3, 3, 6]),
        "importe_bruto": f"{bruto:.2f}",
        "arancel": f"{arancel:.2f}",
        "iva_arancel": f"{iva:.2f}",
        "retenciones": f"{ret:.2f}",
        "importe_neto": f"{round(bruto - arancel - iva - ret, 2):.2f}",
    })


for o in ordenes:
    if o["medio_pago"] != "Tarjeta (Payway)" or o["estado"] != "Pagada" or o["orden_id"] in pw_faltantes:
        continue
    bruto = o["importe"] + random.choice([-5000, -2500, 3000]) if o["orden_id"] in pw_diferencias else o["importe"]
    cupon(o["fecha"], o["cod_autorizacion"], bruto)
    if o["orden_id"] in pw_sin_autorizacion:
        o["cod_autorizacion"] = ""  # el cajero no cargó el código: hay que cruzar por importe y fecha
for _ in range(3):  # cupones de ventas en el local que no pasaron por el sistema
    cupon(INICIO + dt.timedelta(days=random.randint(0, 29)), f"{random.randint(0, 999999):06d}", importe())
payway.sort(key=lambda c: (c["fecha_operacion"], c["nro_cupon"]))

# ------------------------------------------------------------------ banco
tr_faltantes = elegir("Transferencia", "Pagada", 5, usadas)
tr_menos = elegir("Transferencia", "Pagada", 4, usadas)
tr_otro_pagador = elegir("Transferencia", "Pagada", 6, usadas)

banco = []
for o in ordenes:
    if o["medio_pago"] != "Transferencia" or o["estado"] != "Pagada" or o["orden_id"] in tr_faltantes:
        continue
    pagador = o["cliente"]
    if o["orden_id"] in tr_otro_pagador:
        pagador = f"{random.choice(APELLIDOS)}, {random.choice(NOMBRES)}"
    imp = o["importe"] - random.choice([1000, 2000, 5000]) if o["orden_id"] in tr_menos else o["importe"]
    banco.append({"fecha": (o["fecha"] + dt.timedelta(days=random.randint(0, 2))).date(),
                  "concepto": f"TRANSFERENCIA RECIBIDA - {sin_tildes(pagador.replace(',', ''))}",
                  "importe": imp})
for _ in range(3):  # depósitos que nadie identificó
    banco.append({"fecha": (INICIO + dt.timedelta(days=random.randint(0, 30))).date(),
                  "concepto": f"TRANSFERENCIA RECIBIDA - {sin_tildes(random.choice(APELLIDOS) + ' ' + random.choice(NOMBRES))}",
                  "importe": importe()})
# acreditaciones de Payway: un depósito por fecha de pago (los de noviembre no aparecen en el extracto de octubre)
por_dia = {}
for c in payway:
    por_dia[c["fecha_pago"]] = por_dia.get(c["fecha_pago"], 0) + float(c["importe_neto"])
for f, neto in por_dia.items():
    if f <= "2026-10-31":
        banco.append({"fecha": dt.date.fromisoformat(f), "concepto": "ACREDITACION PAYWAY LIQ. TARJETAS", "importe": round(neto, 2)})
# movimientos que no son ventas: retiros de fondos de Mercado Pago (se concilian en otro proceso), gastos e impuestos
for d in (5, 12, 19, 26):
    banco.append({"fecha": dt.date(2026, 10, d), "concepto": "TRANSFERENCIA RECIBIDA - MERCADO PAGO RETIRO DE FONDOS",
                  "importe": round(random.uniform(9e6, 14e6), 2)})
banco.append({"fecha": dt.date(2026, 10, 31), "concepto": "COMISION MANTENIMIENTO DE CUENTA", "importe": -18500.0})
banco.append({"fecha": dt.date(2026, 10, 15), "concepto": "IMPUESTO LEY 25413 DEBITOS Y CREDITOS", "importe": -42310.55})
banco.sort(key=lambda b: b["fecha"])

# ------------------------------------------------------------------ escritura
with open(os.path.join(DATOS, "ordenes_sistema.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(ordenes[0].keys()))
    w.writeheader()
    for o in ordenes:
        w.writerow({**o, "fecha": o["fecha"].strftime("%Y-%m-%d %H:%M"), "importe": f"{o['importe']:.2f}"})
for nombre, filas in (("mercadopago_operaciones.csv", mp), ("payway_liquidaciones.csv", payway)):
    with open(os.path.join(DATOS, nombre), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)
with open(os.path.join(DATOS, "extracto_banco.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["fecha", "concepto", "importe"])
    w.writeheader()
    for b in banco:
        w.writerow({"fecha": b["fecha"].isoformat(), "concepto": b["concepto"], "importe": f"{b['importe']:.2f}"})

print(f"Órdenes: {len(ordenes)} · Mercado Pago: {len(mp)} · Payway: {len(payway)} · Banco: {len(banco)}")
