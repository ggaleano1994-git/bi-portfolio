# -*- coding: utf-8 -*-
"""Pipeline incremental: API de ventas + cotización oficial del BCRA -> PostgreSQL (raw / stg / rpt) -> Power BI.

Pasos
  1. Conecta a PostgreSQL y crea los esquemas y tablas si no existen.
  2. Abre un registro en raw.control_cargas.
  3. Calcula la marca de agua: la última actualización ya cargada (con 1 hora de solapamiento por seguridad).
  4. Descarga de la API solo las órdenes modificadas desde la marca de agua, página por página,
     con reintentos ante 429 / 5xx / cortes de red.
  5. Guarda cada orden en raw.ordenes_historial (append-only); el hash evita duplicar fotos idénticas.
  6. Descarga del BCRA las cotizaciones del dólar oficial que faltan. Si el BCRA no responde, sigue igual
     y lo deja anotado: los reportes usan la última cotización disponible.
  7. Recrea las vistas de las capas stg y rpt.
  8. Corre los controles de calidad y los guarda en raw.control_calidad.
  9. Cierra la carga con su estado.

Configuración por variables de entorno (o archivo .env junto a este proyecto; ver .env.example):
  PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD, API_URL, API_TOKEN
Uso:  python pipeline/pipeline.py
"""
import datetime as dt
import hashlib
import json
import logging
import os
import sys
import time

import psycopg2
import requests
from psycopg2.extras import execute_values

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BCRA_URL = "https://api.bcra.gob.ar/estadisticascambiarias/v1.0/Cotizaciones/USD"
SOLAPAMIENTO = dt.timedelta(hours=1)
log = logging.getLogger("pipeline")


def cargar_env():
    ruta = os.path.join(RAIZ, ".env")
    if os.path.exists(ruta):
        for linea in open(ruta, encoding="utf-8"):
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def configurar_log():
    os.makedirs(os.path.join(RAIZ, "logs"), exist_ok=True)
    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    log.setLevel(logging.INFO)
    if not log.handlers:
        for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(os.path.join(RAIZ, "logs", "pipeline.log"), encoding="utf-8")):
            h.setFormatter(fmt)
            log.addHandler(h)


class Reintentos:
    """GET con reintentos exponenciales; respeta Retry-After cuando la API lo envía."""

    def __init__(self, intentos=5, espera=1.0):
        self.intentos, self.espera, self.total = intentos, espera, 0
        self.sesion = requests.Session()

    def get(self, url, **kw):
        for i in range(1, self.intentos + 1):
            try:
                r = self.sesion.get(url, timeout=30, **kw)
                if r.status_code == 429 or r.status_code >= 500:
                    pausa = float(r.headers.get("Retry-After", self.espera * 2 ** (i - 1)))
                    log.warning("   HTTP %s en %s: reintento %s en %.0f s", r.status_code, url.split("?")[0], i, pausa)
                else:
                    r.raise_for_status()
                    return r
            except requests.ConnectionError as e:
                pausa = self.espera * 2 ** (i - 1)
                log.warning("   Error de conexión (%s): reintento %s en %.0f s", type(e).__name__, i, pausa)
            self.total += 1
            time.sleep(pausa)
        raise RuntimeError(f"Sin respuesta válida de {url} después de {self.intentos} intentos")


def ejecutar_sql(cur, archivo):
    cur.execute(open(os.path.join(RAIZ, "sql", archivo), encoding="utf-8").read())


def main():
    cargar_env()
    configurar_log()
    api_url = os.environ.get("API_URL", "http://127.0.0.1:8765/api/v1/orders")
    token = os.environ.get("API_TOKEN", "")
    inicio = time.time()

    log.info("1/9  Conectando a PostgreSQL (%s/%s)", os.environ.get("PGHOST", "localhost"), os.environ.get("PGDATABASE", ""))
    con = psycopg2.connect("")  # toma PGHOST, PGPORT, PGDATABASE, PGUSER y PGPASSWORD del entorno
    con.autocommit = False
    cur = con.cursor()
    ejecutar_sql(cur, "01_esquema.sql")
    con.commit()

    cur.execute("INSERT INTO raw.control_cargas DEFAULT VALUES RETURNING id_carga")
    id_carga = cur.fetchone()[0]
    con.commit()
    log.info("2/9  Carga #%s abierta", id_carga)
    http = Reintentos()
    try:
        cur.execute("SELECT max(updated_at) FROM raw.ordenes_historial")
        ultima = cur.fetchone()[0]
        desde = (ultima - SOLAPAMIENTO) if ultima else dt.datetime(1970, 1, 1)
        log.info("3/9  Marca de agua: %s", "primera carga completa" if not ultima else f"cambios desde {desde:%Y-%m-%d %H:%M} (1 h de solapamiento)")

        filas, pagina, total_pag = [], 1, 1
        while pagina <= total_pag:
            r = http.get(api_url, params={"updated_since": desde.isoformat(), "page": pagina, "page_size": 1000},
                         headers={"Authorization": f"Bearer {token}"}).json()
            total_pag = r["total_pages"]
            filas += r["data"]
            pagina += 1
        log.info("4/9  API de ventas: %s órdenes recibidas en %s páginas (%s reintentos)", len(filas), total_pag, http.total)

        valores = []
        for f in filas:
            txt = json.dumps(f, sort_keys=True)
            valores.append((f["order_id"], f["updated_at"], txt, hashlib.sha256(txt.encode()).hexdigest(), id_carga))
        execute_values(cur, """INSERT INTO raw.ordenes_historial (order_id, updated_at, payload, hash_payload, id_carga)
                               VALUES %s ON CONFLICT (order_id, hash_payload) DO NOTHING""", valores, page_size=2000)
        cur.execute("SELECT count(*) FROM raw.ordenes_historial WHERE id_carga = %s", (id_carga,))
        nuevas = cur.fetchone()[0]
        con.commit()
        log.info("5/9  raw.ordenes_historial: %s fotos nuevas, %s ya estaban (solapamiento)", nuevas, len(filas) - nuevas)

        cur.execute("""SELECT coalesce((SELECT max(fecha) + 1 FROM raw.cotizaciones_bcra),
                                       (SELECT min((payload->>'created_at')::date) - 10 FROM raw.ordenes_historial)),
                              (SELECT max((payload->>'created_at')::date) FROM raw.ordenes_historial)""")
        c_desde, c_hasta = cur.fetchone()
        cot_nuevas, aviso = 0, None
        if c_desde and c_hasta and c_desde <= c_hasta:
            try:
                cot, offset = [], 0
                while True:
                    r = http.get(BCRA_URL, params={"fechadesde": c_desde.isoformat(), "fechahasta": c_hasta.isoformat(),
                                                   "limit": 1000, "offset": offset}).json()
                    for d in r.get("results", []):
                        for m in d["detalle"]:
                            if m["codigoMoneda"] == "USD" and m["tipoCotizacion"]:
                                cot.append((d["fecha"], "USD", m["tipoCotizacion"], id_carga))
                    offset += 1000
                    if offset >= r["metadata"]["resultset"]["count"]:
                        break
                execute_values(cur, "INSERT INTO raw.cotizaciones_bcra (fecha, moneda, tipo_cotizacion, id_carga) VALUES %s ON CONFLICT DO NOTHING", cot)
                cot_nuevas = cur.rowcount
                con.commit()
                log.info("6/9  BCRA: %s cotizaciones nuevas del %s al %s", cot_nuevas, c_desde, c_hasta)
            except Exception as e:  # el BCRA no es crítico: se sigue con la última cotización disponible
                con.rollback()
                aviso = f"BCRA sin respuesta: {e}"
                log.warning("6/9  %s. Se usa la última cotización cargada.", aviso)
        else:
            log.info("6/9  BCRA: cotizaciones al día")

        ejecutar_sql(cur, "02_vistas.sql")
        con.commit()
        log.info("7/9  Vistas stg y rpt recreadas")

        controles = {
            "Órdenes con importe menor o igual a cero": "SELECT count(*) FROM stg.ordenes WHERE importe_ars <= 0",
            "Órdenes repetidas en stg.ordenes": "SELECT count(*) - count(DISTINCT order_id) FROM stg.ordenes",
            "Días sin cotización": "SELECT count(*) FROM stg.cotizacion_diaria WHERE tipo_cotizacion IS NULL",
            "Días con cotización del día hábil anterior": "SELECT count(*) FROM stg.cotizacion_diaria WHERE es_arrastre",
            "Ventas en rpt.fact_ventas sin importe en USD": "SELECT count(*) FROM rpt.fact_ventas WHERE importe_usd IS NULL",
        }
        informativos = {"Días con cotización del día hábil anterior"}
        log.info("8/9  Controles de calidad:")
        for nombre, sql in controles.items():
            cur.execute(sql)
            casos = cur.fetchone()[0]
            res = "INFO" if nombre in informativos else ("OK" if casos == 0 else "REVISAR")
            cur.execute("INSERT INTO raw.control_calidad VALUES (%s, %s, %s, %s)", (id_carga, nombre, res, casos))
            log.info("        %-8s %-48s %s", res, nombre, casos)

        cur.execute("SELECT max(updated_at) FROM raw.ordenes_historial")
        hasta = cur.fetchone()[0]
        cur.execute("""UPDATE raw.control_cargas SET fin = now(), marca_agua_desde = %s, marca_agua_hasta = %s, ordenes_recibidas = %s,
                       ordenes_nuevas = %s, cotizaciones_nuevas = %s, reintentos = %s, estado = %s, detalle = %s WHERE id_carga = %s""",
                    (None if not ultima else desde, hasta, len(filas), nuevas, cot_nuevas, http.total,
                     "OK con avisos" if aviso else "OK", aviso, id_carga))
        con.commit()
        log.info("9/9  Carga #%s terminada en %.1f s", id_carga, time.time() - inicio)
    except Exception as e:
        con.rollback()
        cur.execute("UPDATE raw.control_cargas SET fin = now(), estado = 'ERROR', detalle = %s WHERE id_carga = %s", (str(e)[:500], id_carga))
        con.commit()
        log.error("La carga #%s falló: %s", id_carga, e)
        raise
    finally:
        con.close()


if __name__ == "__main__":
    main()
