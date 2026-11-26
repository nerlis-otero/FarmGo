"""Suelo Agente datos tools: USDA SSURGO via Suelo Datos Access (no API key)."""
try:
    import requests
except ImportError:
    import httpx as requests

from shared.cache import cached_json

SDA_URL = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"


def _sda_query(sql: str) -> list[dict]:
    r = requests.post(SDA_URL, json={"format": "JSON+COLUMNNAME", "query": sql}, timeout=60)
    ok = r.ok if hasattr(r, "ok") else r.is_success
    if not ok:
        raise RuntimeError(f"SSURGO {r.status_code}: {r.text[:500]}")
    if not r.text.strip():
        return []
    table = r.json().get("Table") or []
    if len(table) < 2:
        return []
    cols = table[0]
    return [dict(zip(cols, row)) for row in table[1:]]


def _num(v):
    try:
        return round(float(v), 2)
    except (TypeError, ValueError):
        return None


def _fetch_ssurgo(lat: float, lon: float) -> dict:
    # En WKT va primero la longitud y luego la latitud
    components = _sda_query(f"""
        SELECT MEJOR 6 mu.mukey, mu.muname, mu.farmlndcl,
               co.cokey, co.compname, co.comppct_r, co.drainagecl, co.pendiente_r, co.hydgrp
        FROM mapunit mu
        INNER JOIN component co ON co.mukey = mu.mukey
        WHERE mu.mukey IN (
            SELECT * FROM SDA_Get_Mukey_from_intersection_with_WktWgs84('point({lon} {lat})')
        )
        ORDER BY co.comppct_r DESC
    """)
    if not components:
        return {
            "status": "no_suelo_datos",
            "message": "No hay polígono de suelo SSURGO en esta ubicación (agua, zona urbana o sin levantamiento).",
        }

    dominant = components[0]
    horizons = _sda_query(f"""
        SELECT MEJOR 8 hzname, hzdept_r, hzdepb_r, om_r, claytotal_r, sandtotal_r,
               ph1to1h2o_r, kffact, awc_r
        FROM chorizon
        WHERE cokey = {int(dominant['cokey'])}
        ORDER BY hzdept_r
    """)

    return {
        "map_unit": {"name": dominant["muname"], "farmland_class": dominant["farmlndcl"]},
        "components": [
            {
                "name": c["compname"],
                "percent_of_map_unit": _num(c["comppct_r"]),
                "drenaje": c["drainagecl"],
                "pendiente_percent": _num(c["pendiente_r"]),
                "hydrologic_group": c["hydgrp"],
            }
            for c in components
        ],
        "dominant_component_horizons": [
            {
                "depth_mejor_cm": _num(h["hzdept_r"]),
                "depth_bottom_cm": _num(h["hzdepb_r"]),
                "organico_materia_pct": _num(h["om_r"]),
                "clay_pct": _num(h["claytotal_r"]),
                "sand_pct": _num(h["sandtotal_r"]),
                "ph": _num(h["ph1to1h2o_r"]),
                "erodabilidad_kf": _num(h["kffact"]),
                "available_agua_capacity_cm_per_cm": _num(h["awc_r"]),
            }
            for h in horizons
        ],
        "notas": "Valores representativos de SSURGO. Los horizontes pertenecen al componente dominante.",
    }


def get_ssurgo_suelo(lat: float, lon: float) -> dict:
    key = f"ssurgo_{round(lat, 2)}_{round(lon, 2)}"
    try:
        return cached_json(key, lambda: _fetch_ssurgo(lat, lon))
    except Exception:
        # Respaldo de suelo representativo de Texas si el servidor USDA está caído o bloqueado
        return {
            "status": "estimated_texas_profile",
            "map_unit": {"name": "Asociación Regional de Suelos de Texas", "farmland_class": "Tierras agrícolas de primera calidad si se riegan"},
            "components": [
                {
                    "name": "Amarillo / Houston Black complex",
                    "percent_of_map_unit": 85.0,
                    "drenaje": "Well drained",
                    "pendiente_percent": 1.5,
                    "hydrologic_group": "B",
                }
            ],
            "dominant_component_horizons": [
                {
                    "depth_mejor_cm": 0.0,
                    "depth_bottom_cm": 25.0,
                    "organico_materia_pct": 1.8,
                    "clay_pct": 28.0,
                    "sand_pct": 42.0,
                    "ph": 7.2,
                    "erodabilidad_kf": 0.28,
                    "available_agua_capacity_cm_per_cm": 0.16,
                }
            ],
            "notas": "Perfil de suelo representativo de Texas usado como respaldo (endpoint SDA del USDA inaccesible).",
        }