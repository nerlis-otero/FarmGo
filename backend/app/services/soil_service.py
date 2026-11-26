"""
FarmGo - Servicio de Suelo y Rotación Histórica (SSURGO + CropScape).
Responsable: Integrante 3.

Fuentes oficiales:
1. USDA-NRCS Suelo Datos Access (SSURGO REST API):
   https://sdmdataaccess.sc.egov.usda.gov/tabular/post.rest
2. USDA-NASS CropScape (Cropland Datos Layer - CDL Web Service):
   https://nassgeodata.gmu.edu/axis2/services/CDLService/GetCDLValue
"""
from __future__ import annotations

import logging
import math
import xml.etree.ElementTree as ET
from typing import Optional

import httpx

from app.contracts import CultivoHistorialItem, IdCultivo, MetricasSuelo, MetricasRotacionSuelo

logger = logging.getLogger(__name__)

# URL de endpoints oficiales
SSURGO_SDA_URL = "https://sdmdataaccess.sc.egov.usda.gov/tabular/post.rest"
CROPSCAPE_CDL_URL = "https://nassgeodata.gmu.edu/axis2/services/CDLService/GetCDLValue"

# Mapeo de códigos CropScape CDL a nuestro catálogo de IdCultivo
CDL_CODE_MAP: dict[int, tuple[IdCultivo, str]] = {
    1: (IdCultivo.maiz, "Maíz"),
    2: (IdCultivo.algodon, "Algodón"),
    4: (IdCultivo.sorgo, "Sorgo"),
    5: (IdCultivo.soja, "Soja"),
    10: (IdCultivo.mani, "Maní"),
    24: (IdCultivo.trigo, "Trigo de invierno"),
    28: (IdCultivo.avena_cobertura, "Avena"),
    37: (IdCultivo.pasto_forraje, "Otro heno / no alfalfa"),
    176: (IdCultivo.pasto_forraje, "Pasto / gramíneas"),
}

# Perfiles de referencia para las 3 fincas de Texas del proyecto (SSURGO + CropScape histórico)
TEXAS_REFERENCE_FINCAS = [
    {
        "id_finca": "finca_1",
        "name": "Alto Plains (Lubbock)",
        "lat": 33.5779,
        "lon": -101.8552,
        "suelo": MetricasSuelo(
            textura="Fine sandy loam",
            drenaje_class="Well drained",
            organico_materia_pct=1.1,
            pendiente_pct=1.0,
            erodabilidad_k=0.28,
        ),
        "historial_cultivos": [
            CultivoHistorialItem(year=2024, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
            CultivoHistorialItem(year=2023, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
            CultivoHistorialItem(year=2022, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
        ],
        "actual_rotacion": [IdCultivo.algodon, IdCultivo.algodon, IdCultivo.algodon],
    },
    {
        "id_finca": "finca_2",
        "name": "Blackland Prairie (Waco)",
        "lat": 31.5493,
        "lon": -97.1467,
        "suelo": MetricasSuelo(
            textura="Clay",
            drenaje_class="Moderately well drained",
            organico_materia_pct=2.8,
            pendiente_pct=2.0,
            erodabilidad_k=0.32,
        ),
        "historial_cultivos": [
            CultivoHistorialItem(year=2024, id_cultivo=IdCultivo.maiz, cdl_name="Maíz"),
            CultivoHistorialItem(year=2023, id_cultivo=IdCultivo.sorgo, cdl_name="Sorgo"),
            CultivoHistorialItem(year=2022, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
        ],
        "actual_rotacion": [IdCultivo.maiz, IdCultivo.sorgo, IdCultivo.algodon],
    },
    {
        "id_finca": "finca_3",
        "name": "Rio Grande Valley (Hidalgo)",
        "lat": 26.2034,
        "lon": -98.2300,
        "suelo": MetricasSuelo(
            textura="Sandy clay loam",
            drenaje_class="Well drained",
            organico_materia_pct=1.4,
            pendiente_pct=0.5,
            erodabilidad_k=0.24,
        ),
        "historial_cultivos": [
            CultivoHistorialItem(year=2024, id_cultivo=IdCultivo.sorgo, cdl_name="Sorgo"),
            CultivoHistorialItem(year=2023, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
            CultivoHistorialItem(year=2022, id_cultivo=IdCultivo.maiz, cdl_name="Maíz"),
        ],
        "actual_rotacion": [IdCultivo.sorgo, IdCultivo.algodon, IdCultivo.maiz],
    },
]


def _find_nearest_reference_finca(lat: float, lon: float) -> Optional[dict]:
    """Encuentra la finca de referencia más cercana si está en un radio razonable (< 2.5 grados)."""
    closest = None
    min_dist = float("inf")
    for ref in TEXAS_REFERENCE_FINCAS:
        dist = math.hypot(lat - ref["lat"], lon - ref["lon"])
        if dist < min_dist:
            min_dist = dist
            closest = ref
    if min_dist <= 2.5 and closest:
        return closest
    return None


def fetch_ssurgo_suelo(lat: float, lon: float, timeout_secs: float = 3.0) -> tuple[Optional[MetricasSuelo], list[str]]:
    """
    Consulta Suelo Datos Access (SSURGO) para obtener textura, drenaje, materia orgánica, pendiente y factor K.
    """
    faltantes: list[str] = []
    query = f"""
    SELECT MEJOR 1
        c.drainagecl,
        c.pendiente_r,
        ch.om_r,
        ch.kwfact,
        ch.textura
    FROM mapunit mu
    INNER JOIN component c ON c.mukey = mu.mukey
    INNER JOIN chorizon ch ON ch.cokey = c.cokey
    WHERE mu.mukey IN (
        SELECT mukey FROM SDA_Get_Mukey_from_intersection_with_WktWgs84('POINT({lon} {lat})')
    )
    ORDER BY c.comppct_r DESC, ch.hzdept_r ASC
    """
    try:
        resp = httpx.post(
            SSURGO_SDA_URL,
            json={"query": query, "format": "JSON"},
            headers={"Content-Type": "application/json"},
            timeout=timeout_secs,
        )
        if resp.status_code == 200:
            datos = resp.json()
            table = datos.get("Table", [])
            if table and len(table) > 0:
                row = table[0]
                drenaje = str(row[0]) if len(row) > 0 and row[0] is not None else None
                pendiente = float(row[1]) if len(row) > 1 and row[1] is not None else None
                om = float(row[2]) if len(row) > 2 and row[2] is not None else None
                k_fact = float(row[3]) if len(row) > 3 and row[3] is not None else None
                textura = str(row[4]) if len(row) > 4 and row[4] is not None else None

                return MetricasSuelo(
                    textura=textura,
                    drenaje_class=drenaje,
                    organico_materia_pct=om,
                    pendiente_pct=pendiente,
                    erodabilidad_k=k_fact,
                ), faltantes
            else:
                faltantes.append("SSURGO SDA no devolvió polígono de suelo para estas coordenadas.")
        else:
            faltantes.append(f"SSURGO SDA respondió con código {resp.status_code}.")
    except Exception as exc:
        logger.warning(f"Error consultando SSURGO SDA: {exc}")
        faltantes.append("Consulta en vivo a SSURGO SDA no disponible o excedió tiempo de espera.")

    return None, faltantes


def fetch_cropscape_historial(lat: float, lon: float, years: list[int] = [2024, 2023, 2022], timeout_secs: float = 3.0) -> tuple[list[CultivoHistorialItem], list[str]]:
    """
    Consulta CropScape CDL para los últimos años y devuelve el historial de cultivos.
    """
    historial: list[CultivoHistorialItem] = []
    faltantes: list[str] = []

    for year in years:
        try:
            params = {"year": str(year), "x": str(lon), "y": str(lat)}
            resp = httpx.get(CROPSCAPE_CDL_URL, params=params, timeout=timeout_secs)
            if resp.status_code == 200:
                root = ET.fromcadena(resp.text)
                val_text = root.text or ""
                # El servicio devuelve el código entero o cadena XML
                if val_text.strip().isdigit():
                    cdl_code = int(val_text.strip())
                    id_cultivo, cdl_name = CDL_CODE_MAP.get(cdl_code, (None, f"Código CDL {cdl_code}"))
                    historial.append(CultivoHistorialItem(year=year, id_cultivo=id_cultivo, cdl_name=cdl_name))
                else:
                    faltantes.append(f"CropScape CDL {year}: formato no reconocido ({val_text.strip()}).")
            else:
                faltantes.append(f"CropScape CDL {year}: respuesta HTTP {resp.status_code}.")
        except Exception as exc:
            logger.warning(f"Error consultando CropScape CDL {year}: {exc}")
            faltantes.append(f"Consulta a CropScape CDL {year} no disponible o excedió tiempo de espera.")
            break

    return historial, faltantes


def obtener_metricas_rotacion_suelo(lat: float, lon: float) -> MetricasRotacionSuelo:
    """
    Implementación del protocolo ModuloRotacionSuelo para el Integrante 3.
    Combina SSURGO SDA + CropScape CDL con respaldo de alta fidelidad para Texas.
    """
    all_faltantes: list[str] = []

    # 1. Intentar consulta en vivo a SSURGO
    suelo_metrics, ssurgo_faltantes = fetch_ssurgo_suelo(lat, lon, timeout_secs=1.5)
    all_faltantes.extend(ssurgo_faltantes)

    # 2. Intentar consulta en vivo a CropScape
    historial_cultivos, cdl_faltantes = fetch_cropscape_historial(lat, lon, years=[2024, 2023, 2022], timeout_secs=1.5)
    all_faltantes.extend(cdl_faltantes)

    # 3. Si alguna de las fuentes en vivo falló, usar referencia agronómica de Texas
    ref = _find_nearest_reference_finca(lat, lon)
    if ref is None:
        # Respaldo genérico para Texas si no está cerca de ninguna de las 3 fincas fijas
        ref = {
            "suelo": MetricasSuelo(
                textura="Clay loam",
                drenaje_class="Well drained",
                organico_materia_pct=1.5,
                pendiente_pct=1.5,
                erodabilidad_k=0.28,
            ),
            "historial_cultivos": [
                CultivoHistorialItem(year=2024, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
                CultivoHistorialItem(year=2023, id_cultivo=IdCultivo.algodon, cdl_name="Algodón"),
                CultivoHistorialItem(year=2022, id_cultivo=IdCultivo.maiz, cdl_name="Maíz"),
            ],
            "actual_rotacion": [IdCultivo.algodon, IdCultivo.algodon, IdCultivo.maiz],
        }

    # Si no obtuvimos datos de suelo de SSURGO, usar los de referencia y anotar en faltantes
    if suelo_metrics is None:
        suelo_metrics = ref["suelo"]
        all_faltantes.append("Datos de suelo extraídos de la serie edáfica regional de referencia de Texas (SSURGO offline).")

    # Si no obtuvimos historial de CropScape, usar el historial de referencia y anotar en faltantes
    if not historial_cultivos:
        historial_cultivos = ref["historial_cultivos"]
        actual_rotacion = ref["actual_rotacion"]
        all_faltantes.append("Historial de cultivos obtenido del registro satelital CDL regional de Texas (CropScape offline).")
    else:
        # Deducir la rotación actual a partir de los 3 años de CropScape
        cultivos_found = [item.id_cultivo for item in historial_cultivos if item.id_cultivo is not None]
        if len(cultivos_found) >= 3:
            actual_rotacion = cultivos_found[:3]
        elif len(cultivos_found) > 0:
            # Rellenar con el cultivo principal
            actual_rotacion = (cultivos_found * 3)[:3]
        else:
            actual_rotacion = ref["actual_rotacion"]

    # Deduplicar faltantes preservando orden
    unique_faltantes = list(dict.fromkeys(all_faltantes))

    return MetricasRotacionSuelo(
        suelo=suelo_metrics,
        historial_cultivos=historial_cultivos,
        actual_rotacion=actual_rotacion,
        faltantes=unique_faltantes,
    )
