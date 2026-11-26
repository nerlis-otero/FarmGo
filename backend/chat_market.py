"""Datos de mercado para el chatbot: lee los CSV locales de NASS. Sin LLM ni red."""
import csv
from collections import defaultdict
from pathlib import Path

RUTA_DATOS = Path(__file__).resolve().parent.parent / "datasets"  # farmfuture-ai/datasets

CLAVE_ARCHIVO = {  # id_cultivo -> nombre usado en los archivos NASS
    "maiz": "maiz", "algodon": "algodon", "sorgo": "sorgo", "soja": "soja",
    "trigo": "trigo", "mani": "mani", "avena_cobertura": "avena",
}

COL_ANIO = ("year", "año", "anio")
COL_VALOR = ("value", "valor")
COL_UNIDAD = ("datos item", "unit", "unidad", "short_desc")


def _buscar(headers: dict, candidates):
    for c in candidates:
        if c in headers:
            return headers[c]
    return None


def _cargar_serie(path: Path):
    """Promedia los valores NASS por año. Devuelve ({anio: valor}, unidad)."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        first = f.readline()
        f.seek(0)
        delim = max(",;\t", key=first.count)
        reader = csv.DictReader(f, delimiter=delim)
        headers = {h.strip().lower(): h for h in (reader.fieldnames or [])}
        ycol, vcol = _buscar(headers, COL_ANIO), _buscar(headers, COL_VALOR)
        ucol = _buscar(headers, COL_UNIDAD)
        if not ycol or not vcol:
            raise ValueError(f"se esperaban columnas año/valor; se encontraron: {list(headers)}")

        by_year, unit = defaultdict(list), None
        for row in reader:
            try:
                year = int(str(row[ycol]).strip())
                value = float(str(row[vcol]).replace(",", "").replace("$", "").strip())
            except (ValueError, TypeError):
                continue  # omite valores suprimidos como "(D)"
            by_year[year].append(value)
            if ucol and not unit:
                unit = row.get(ucol)
    series = {y: round(sum(v) / len(v), 2) for y, v in sorted(by_year.items())}
    return series, unit


def _cambio_reciente(series: dict, points: int = 5):
    ys = sorted(series)[-points:]
    if len(ys) < 2 or series[ys[0]] == 0:
        return None
    return {
        "anio_inicio": ys[0],
        "anio_fin": ys[-1],
        "pct": round((series[ys[-1]] - series[ys[0]]) / series[ys[0]] * 100, 1),
    }


def obtener_historial_mercado(cultivo: str, years: int = 6) -> dict:
    if cultivo not in CLAVE_ARCHIVO:
        return {"error": f"No hay datos de mercado para '{cultivo}'. Disponibles: {sorted(CLAVE_ARCHIVO)}"}

    out = {
        "cultivo": cultivo,
        "fuente": "USDA NASS QuickStats, datos históricos estatales de Texas",
        "limitaciones": "Datos históricos estatales. No son precios en vivo, ni precios locales, ni una predicción.",
    }
    for etiqueta in ("precio", "rendimiento"):
        path = RUTA_DATOS / f"nass_{CLAVE_ARCHIVO[cultivo]}_tx_{etiqueta}.csv"
        if not path.exists():
            out[etiqueta] = {"error": f"archivo no encontrado: {path.name}"}
            continue
        try:
            series, unit = _cargar_serie(path)
        except Exception as e:
            out[etiqueta] = {"error": str(e)}
            continue
        if not series:
            out[etiqueta] = {"error": "no hay filas utilizables"}
            continue
        out[etiqueta] = {
            "unidad": unit,
            "por_anio": dict(list(series.items())[-years:]),
            "cambio_reciente": _cambio_reciente(series),  # calculado por código, no por el modelo
        }
        out["nota_anio_reciente"] = "El año más reciente puede estar incompleto."
    if cultivo == "avena_cobertura":
        out["nota"] = "Los datos corresponden a avena de grano y se usan como referencia para avena_cobertura."
    return out