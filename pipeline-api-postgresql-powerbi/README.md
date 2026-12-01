# Pipeline incremental: API → PostgreSQL → Power BI (demo)

*[English version](./README.en.md)*

## Contexto

Muchas empresas tienen sus datos en un sistema en la nube que solo se puede leer por API, y los reportes se arman bajando planillas a mano. Este proyecto muestra la alternativa: un **pipeline que se ejecuta solo**, trae únicamente lo que cambió desde la última vez, guarda la historia completa en PostgreSQL y deja un modelo listo para Power BI, con bitácora y controles de calidad en cada ejecución.

Además cruza las ventas con la **cotización oficial del dólar de la API pública del BCRA**, para ver cuánto crece el negocio en pesos y cuánto en dólares.

> **Basado en un caso real:** para una empresa de salud construí y mantengo en producción, con desarrollo asistido por IA, un pipeline de 16 pasos que sincroniza la API del cliente con un modelo PostgreSQL por capas y alimenta su tablero de Power BI. Este demo reproduce la arquitectura con una **API simulada y datos ficticios** (una tienda online inventada); la cotización del BCRA es real.

## Arquitectura

```mermaid
flowchart LR
    A[API de ventas<br/>paginada, con token<br/>y límite de pedidos] -->|solo cambios desde<br/>la marca de agua| P(pipeline.py)
    B[API pública del BCRA<br/>dólar oficial] -->|fechas que faltan| P
    P --> R[(raw<br/>historial append-only<br/>+ bitácora + calidad)]
    R --> S[(stg<br/>última versión de cada orden<br/>cotización de todos los días)]
    S --> T[(rpt<br/>modelo estrella)]
    T --> PBI[Power BI]
```

| Capa | Objetos | Qué resuelve |
|---|---|---|
| `raw` | `ordenes_historial`, `cotizaciones_bcra`, `control_cargas`, `control_calidad` | Guarda cada foto de cada orden tal como llegó, sin borrar nunca; un hash evita duplicados. Registra cada ejecución y sus controles. |
| `stg` | `ordenes`, `cotizacion_diaria` | Toma la última versión de cada orden y completa fines de semana y feriados con la cotización del día hábil anterior. |
| `rpt` | `fact_ventas`, `dim_fecha`, `resumen_mensual` | Modelo estrella con importes en pesos y en dólares, listo para Power BI. |

## Qué hace el pipeline (`pipeline/pipeline.py`)

1. Conecta a PostgreSQL y crea esquemas y tablas si no existen.
2. Abre un registro en la bitácora.
3. Calcula la **marca de agua**: la última actualización cargada, con 1 hora de solapamiento por seguridad.
4. Descarga de la API solo las órdenes modificadas desde ahí, página por página, con **reintentos** ante 429, errores 5xx y cortes de red (respeta `Retry-After`).
5. Guarda cada orden en la capa `raw`; las fotos idénticas se descartan.
6. Descarga del BCRA las cotizaciones que faltan. Si el BCRA no responde, sigue igual y lo deja anotado.
7. Recrea las vistas de `stg` y `rpt`.
8. Corre los **controles de calidad**: importes inválidos, órdenes repetidas, días sin cotización, ventas sin importe en dólares.
9. Cierra la carga con su estado.

## Resultados de la demo

`ejecutar_demo.py` hace dos cargas: la API "al 15/10" y después "al 30/11".

| Carga | Desde | Órdenes recibidas | Fotos nuevas | Cotizaciones BCRA | Reintentos | Estado |
|---|---|---|---|---|---|---|
| 1 | primera carga | 7.520 | 7.520 | 38 | 1 (HTTP 429) | OK |
| 2 | 15/10 22:59 | 9.769 | 9.755 (14 repetidas por el solapamiento) | 28 | 1 (HTTP 429) | OK |

La segunda carga trae las órdenes nuevas y también las viejas que cambiaron de estado (pendiente → pagada → devuelta); la capa `stg` se queda con la última versión y la `raw` conserva toda la historia.

| Mes | Órdenes pagadas | Ventas en pesos | Ventas en dólares | Ticket promedio | Canceladas | Devueltas |
|---|---|---|---|---|---|---|
| Sep 2026 | 4.118 | $ 283.409.470 | USD 187.218 | $ 68.822 | 7,6 % | 3,0 % |
| Oct 2026 | 4.966 | $ 339.728.630 | USD 222.968 | $ 68.411 | 8,3 % | 3,4 % |
| Nov 2026 | 5.205 | $ 363.000.180 | USD 232.338 | $ 69.741 | 7,8 % | 2,2 % |

*(Ventas ficticias; cotizaciones reales del BCRA.)*

![Ejecución del pipeline](./Capturas/Ejecucion_pipeline.png)

## Cómo ejecutarlo

```bash
pip install -r requirements.txt
# 1. Creá una base vacía en PostgreSQL (por ejemplo, demo_pipeline)
# 2. Copiá .env.example como .env y completá la conexión
python ejecutar_demo.py          # demo completa: API simulada + dos cargas
# o, por separado:
python api_simulada/servidor.py --corte 2026-11-30
python pipeline/pipeline.py      # en otra terminal; programable con el Programador de tareas o cron
```

## Tablero en Power BI

`powerbi/Ventas_pipeline.pbip` es un **proyecto de Power BI** (modelo en TMDL e informe en PBIR, en texto plano y versionado en Git) sobre la capa `rpt`: modelo estrella, 9 medidas DAX y dos páginas. Cómo abrirlo, el modelo y las medidas: [`powerbi/Guia_Power_BI.md`](./powerbi/Guia_Power_BI.md).

![Tablero de ventas en pesos y en dólares](./Capturas/Tablero_PowerBI_ventas.png)

![Calidad de datos y bitácora de cargas](./Capturas/Tablero_PowerBI_calidad.png)

## Stack técnico

`Python (requests, psycopg2), desarrollado con IA (Claude Code)` · `PostgreSQL (JSONB, DISTINCT ON, LATERAL, generate_series)` · `APIs REST` · `Carga incremental` · `Modelo estrella` · `Power BI / DAX`
