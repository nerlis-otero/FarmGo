import csv
from pathlib import Path

try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    pd = None
    HAS_PANDAS = False

from app.contracts import IdCultivo, CultivoMercado, MetricasMercado

ROOT_DIR = Path(__file__).resolve().parents[3]
DATASETS_DIR = ROOT_DIR / "datasets"
PRECIO_FILE = DATASETS_DIR / "nass_precio_texas_limpio.csv"
RENDIMIENTO_FILE = DATASETS_DIR / "nass_rendimiento_texas_limpio.csv"

GENERAL_FALTANTES = [
    "Los precios y rendimientos son promedios estatales de Texas, no valores específicos de tu condado.",
    "No incluye costos de producción: el ingreso bruto por acre no es ganancia neta.",
    "Los datos cubren de 2020 a 2025; se omite el año de cultivo actual por estar incompleto.",
]

LAST_YEAR = 2025  # año de cultivo completo más reciente

# Precauciones específicas por cultivo
CULTIVO_NOTAS = {
    "avena_cobertura": (
        "avena_cobertura: el precio y el rendimiento reflejan la avena de grano; su uso como cultivo de cobertura no genera este ingreso en efectivo."
    ),
}


def _cultivo_faltantes(cultivo: str, last_precio_year: int) -> list[str]:
    notas = []
    if last_precio_year < LAST_YEAR:
        notas.append(
            f"{cultivo}: USDA NASS no ha publicado el precio de {LAST_YEAR}; se usa {last_precio_year} como el más reciente disponible."
        )
    if cultivo in CULTIVO_NOTAS:
        notas.append(CULTIVO_NOTAS[cultivo])
    return notas


def _tendencia(precios: list[float] | pd.Series):
    """Compara el último precio contra el promedio de los años anteriores."""
    if len(precios) < 2:
        return None
    if HAS_PANDAS and isinstance(precios, pd.Series):
        before = precios.iloc[:-1].mean()
        last = precios.iloc[-1]
    else:
        before = sum(precios[:-1]) / len(precios[:-1])
        last = precios[-1]

    change = (last - before) / before * 100
    if change > 10:
        return "alza"
    if change < -10:
        return "baja"
    return "estable"


def _ingreso_por_acre(cultivo: str, precio: float, avg_rendimiento: float) -> float:
    if cultivo == "sorgo":
        # precio en $/quintal (100 lb); 1 bushel de sorgo = 56 lb
        return round(precio / 100 * 56 * avg_rendimiento, 2)
    # maíz: $/bushel x bushel/acre | algodón: $/libra x libra/acre
    return round(precio * avg_rendimiento, 2)


def obtener_metricas_mercado(cultivo_ids: list[IdCultivo]) -> MetricasMercado:
    cultivos: dict[IdCultivo, CultivoMercado] = {}
    faltantes = list(GENERAL_FALTANTES)

    if HAS_PANDAS:
        precios = pd.read_csv(PRECIO_FILE)
        rendimientos = pd.read_csv(RENDIMIENTO_FILE)

        for cultivo in cultivo_ids:
            p = precios[precios["id_cultivo"] == cultivo.value].sort_values("year")
            y = rendimientos[rendimientos["id_cultivo"] == cultivo.value].sort_values("year")

            if p.empty or y.empty:
                cultivos[cultivo] = CultivoMercado()  # Todo en None: no inventar datos
                faltantes.append(f"No hay datos de mercado disponibles para {cultivo.value}.")
                continue

            latest_precio = float(p["precio_value"].iloc[-1])
            avg_rendimiento = float(y["rendimiento_value"].mean())

            cultivos[cultivo] = CultivoMercado(
                precio=round(latest_precio, 3),
                precio_unit=p["unit_desc"].iloc[-1],
                typical_rendimiento=round(avg_rendimiento, 1),
                rendimiento_unit=y["unit_desc"].iloc[-1],
                precio_tendencia=_tendencia(p["precio_value"]),
                ingreso_por_acre=_ingreso_por_acre(cultivo.value, latest_precio, avg_rendimiento),
            )
            faltantes.extend(_cultivo_faltantes(cultivo.value, int(p["year"].iloc[-1])))
    else:
        # Respaldo estándar con módulo csv si pandas no está instalado
        precios_list: list[dict] = []
        if PRECIO_FILE.exists():
            with open(PRECIO_FILE, mode="r", encoding="utf-8") as f:
                precios_list = list(csv.DictReader(f))

        rendimientos_list: list[dict] = []
        if RENDIMIENTO_FILE.exists():
            with open(RENDIMIENTO_FILE, mode="r", encoding="utf-8") as f:
                rendimientos_list = list(csv.DictReader(f))

        for cultivo in cultivo_ids:
            p_rows = sorted([r for r in precios_list if r["id_cultivo"] == cultivo.value], key=lambda x: int(x["year"]))
            y_rows = sorted([r for r in rendimientos_list if r["id_cultivo"] == cultivo.value], key=lambda x: int(x["year"]))

            if not p_rows or not y_rows:
                cultivos[cultivo] = CultivoMercado()
                faltantes.append(f"No hay datos de mercado disponibles para {cultivo.value}.")
                continue

            latest_precio = float(p_rows[-1]["precio_value"])
            all_rendimientos = [float(r["rendimiento_value"]) for r in y_rows]
            avg_rendimiento = sum(all_rendimientos) / len(all_rendimientos)
            precio_vals = [float(r["precio_value"]) for r in p_rows]

            cultivos[cultivo] = CultivoMercado(
                precio=round(latest_precio, 3),
                precio_unit=p_rows[-1]["unit_desc"],
                typical_rendimiento=round(avg_rendimiento, 1),
                rendimiento_unit=y_rows[-1]["unit_desc"],
                precio_tendencia=_tendencia(precio_vals),
                ingreso_por_acre=_ingreso_por_acre(cultivo.value, latest_precio, avg_rendimiento),
            )
            faltantes.extend(_cultivo_faltantes(cultivo.value, int(p_rows[-1]["year"])))

    return MetricasMercado(cultivos=cultivos, faltantes=faltantes)
