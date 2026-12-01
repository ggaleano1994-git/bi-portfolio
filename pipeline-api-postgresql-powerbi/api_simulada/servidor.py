# -*- coding: utf-8 -*-
"""API REST simulada de una tienda online ficticia (datos inventados, semilla fija).

Imita una API real de e-commerce:
  GET /api/v1/orders?updated_since=<ISO>&page=<n>&page_size=<n>
  - requiere el encabezado Authorization: Bearer <token> (401 si falta)
  - devuelve el estado actual de cada orden modificada después de updated_since, paginado
  - la primera vez que se pide la página 3 responde 429 (Too Many Requests) con Retry-After, para probar los reintentos

--corte simula "hoy": solo existen las órdenes y los cambios de estado anteriores a esa fecha.
Así se pueden hacer dos cargas (por ejemplo, al 15/10 y al 30/11) y ver la carga incremental.

Uso:  python api_simulada/servidor.py --corte 2026-10-15 --puerto 8765
"""
import argparse
import datetime as dt
import json
import math
import random
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

TOKEN = "demo-token"
INICIO, FIN = dt.datetime(2026, 9, 1), dt.datetime(2026, 11, 30, 23, 59)
CANALES = [("web", 50), ("app", 35), ("marketplace", 15)]
PROVINCIAS = [("Buenos Aires", 38), ("CABA", 22), ("Córdoba", 10), ("Santa Fe", 9), ("Mendoza", 5), ("Tucumán", 4),
              ("Corrientes", 4), ("Chaco", 3), ("Misiones", 3), ("Neuquén", 2)]
CATEGORIAS = [("Indumentaria", 40, 38000), ("Calzado", 20, 72000), ("Accesorios", 25, 15000), ("Deportes", 15, 55000)]
MEDIOS = [("mercadopago", 55), ("tarjeta", 35), ("transferencia", 10)]


def pesos(opciones):
    return random.choices([o[0] for o in opciones], [o[1] for o in opciones])[0]


def generar():
    """Devuelve, por orden, la lista de versiones (updated_at, estado)."""
    random.seed(42)
    ordenes = []
    dia, n = INICIO, 1
    while dia <= FIN:
        # más ventas los fines de semana y una tendencia que crece hacia noviembre
        base = 150 * (1.25 if dia.weekday() >= 5 else 1) * (1 + 0.004 * (dia - INICIO).days)
        for _ in range(int(random.gauss(base, base * 0.12))):
            creada = dia + dt.timedelta(minutes=random.randint(0, 24 * 60 - 1))
            cat = random.choices(CATEGORIAS, [c[1] for c in CATEGORIAS])[0]
            items = random.choices([1, 2, 3, 4], [55, 28, 12, 5])[0]
            monto = round(sum(max(4000, random.gauss(cat[2], cat[2] * 0.35)) for _ in range(items)) / 10) * 10
            o = {"order_id": f"ORD-{n:06d}", "created_at": creada, "channel": pesos(CANALES), "province": pesos(PROVINCIAS),
                 "category": cat[0], "items": items, "amount_ars": float(monto), "payment_method": pesos(MEDIOS)}
            versiones = [(creada, "pending")]
            r = random.random()
            if r < 0.88:
                t = creada + dt.timedelta(minutes=random.randint(1, 60 * 48))
                versiones.append((t, "paid"))
                if random.random() < 0.035:
                    versiones.append((t + dt.timedelta(days=random.randint(1, 12)), "refunded"))
            elif r < 0.96:
                versiones.append((creada + dt.timedelta(hours=random.randint(24, 96)), "cancelled"))
            o["versiones"] = versiones
            ordenes.append(o)
            n += 1
        dia += dt.timedelta(days=1)
    return ordenes


ORDENES = generar()


def estado_al(o, corte):
    vigentes = [v for v in o["versiones"] if v[0] <= corte]
    if not vigentes:
        return None
    t, est = vigentes[-1]
    return {"order_id": o["order_id"], "created_at": o["created_at"].isoformat(), "updated_at": t.isoformat(), "status": est,
            "channel": o["channel"], "province": o["province"], "category": o["category"], "items": o["items"],
            "amount_ars": o["amount_ars"], "payment_method": o["payment_method"]}


class Handler(BaseHTTPRequestHandler):
    corte = FIN
    pedidos_pagina3 = 0

    def _json(self, code, cuerpo, extra=None):
        datos = json.dumps(cuerpo).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path != "/api/v1/orders":
            return self._json(404, {"error": "not found"})
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._json(401, {"error": "unauthorized"})
        q = parse_qs(url.query)
        desde = dt.datetime.fromisoformat(q.get("updated_since", ["1970-01-01T00:00:00"])[0])
        pagina = int(q.get("page", ["1"])[0])
        tam = min(int(q.get("page_size", ["500"])[0]), 1000)
        if pagina == 3:
            Handler.pedidos_pagina3 += 1
            if Handler.pedidos_pagina3 == 1:
                return self._json(429, {"error": "too many requests"}, {"Retry-After": "1"})
        filas = [e for e in (estado_al(o, Handler.corte) for o in ORDENES) if e and dt.datetime.fromisoformat(e["updated_at"]) > desde]
        filas.sort(key=lambda e: (e["updated_at"], e["order_id"]))
        total = max(1, math.ceil(len(filas) / tam))
        self._json(200, {"data": filas[(pagina - 1) * tam: pagina * tam], "page": pagina, "page_size": tam,
                         "total_pages": total, "total_records": len(filas)})

    def log_message(self, *args):
        pass


def crear_servidor(corte, puerto):
    Handler.corte = dt.datetime.combine(dt.date.fromisoformat(corte), dt.time(23, 59, 59))
    Handler.pedidos_pagina3 = 0
    return ThreadingHTTPServer(("127.0.0.1", puerto), Handler)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--corte", default="2026-11-30")
    ap.add_argument("--puerto", type=int, default=8765)
    a = ap.parse_args()
    print(f"API simulada en http://127.0.0.1:{a.puerto}/api/v1/orders (corte {a.corte}). Ctrl+C para cortar.")
    crear_servidor(a.corte, a.puerto).serve_forever()
