# -*- coding: utf-8 -*-
"""Demo completa en dos cargas: levanta la API simulada al 15/10, corre el pipeline, la vuelve a levantar
al 30/11 y corre el pipeline otra vez (carga incremental). Al final muestra el resumen y la bitácora.

Requiere una base PostgreSQL vacía configurada en .env (ver .env.example).
Uso:  python ejecutar_demo.py
"""
import os
import sys
import threading

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(RAIZ, "api_simulada"), os.path.join(RAIZ, "pipeline")]
import pipeline  # noqa: E402
import servidor  # noqa: E402

os.environ.setdefault("API_TOKEN", servidor.TOKEN)

for corte in ("2026-10-15", "2026-11-30"):
    print(f"\n=== API simulada con fecha de corte {corte} ===")
    srv = servidor.crear_servidor(corte, 8765)
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    try:
        pipeline.main()
    finally:
        srv.shutdown()
        srv.server_close()

import psycopg2  # noqa: E402

con = psycopg2.connect("")
cur = con.cursor()
print("\n=== Bitácora (raw.control_cargas) ===")
cur.execute("""SELECT id_carga, to_char(marca_agua_desde, 'YYYY-MM-DD HH24:MI'), to_char(marca_agua_hasta, 'YYYY-MM-DD HH24:MI'),
                      ordenes_recibidas, ordenes_nuevas, cotizaciones_nuevas, reintentos, estado
               FROM raw.control_cargas ORDER BY id_carga""")
print(f"{'carga':>5}  {'desde':16}  {'hasta':16}  {'recibidas':>9}  {'nuevas':>7}  {'cotiz.':>6}  {'reint.':>6}  estado")
for r in cur.fetchall():
    print(f"{r[0]:>5}  {r[1] or 'primera carga':16}  {r[2]:16}  {r[3]:>9}  {r[4]:>7}  {r[5]:>6}  {r[6]:>6}  {r[7]}")
print("\n=== rpt.resumen_mensual ===")
cur.execute("SELECT * FROM rpt.resumen_mensual")
cols = [d[0] for d in cur.description]
print("  ".join(f"{c:>19}" for c in cols))
for r in cur.fetchall():
    print("  ".join(f"{str(v):>19}" for v in r))
con.close()
