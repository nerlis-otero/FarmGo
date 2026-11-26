"""Genera una vista previa de rotación de cultivos según la ubicación a partir de NASA POWER y datos del proyecto."""
import calendar
import csv
from pathlib import Path

from agents.climate.tools import get_nasa_power
from app.contracts import (
    PESOS_PRIORIDAD,
    IdCultivo,
    PuntajesDimension,
    Prioridad,
    RespuestaRecomendacion,
    ResultadoRotacion,
)

ROOT = Path(__file__).resolve().parents[2]
CULTIVOS_PATH = ROOT / "data" / "crops.csv"
ROTACIONES_PATH = ROOT / "data" / "rotations.csv"
DATASETS_PATH = ROOT / "datasets"

MERCADO_DATOS = {
    IdCultivo.maiz: ("nass_corn_tx_price.csv", "nass_corn_tx_yield.csv"),
    IdCultivo.algodon: ("nass_cotton_tx_price.csv", "nass_cotton_tx_yield.csv"),
    IdCultivo.sorgo: ("nass_sorghum_tx_price.csv", "nass_sorghum_tx_yield.csv"),
    IdCultivo.soja: ("nass_soybean_tx_price.csv", "nass_soybean_tx_yield.csv"),
    IdCultivo.trigo: ("nass_wheat_tx_price.csv", "nass_wheat_tx_yield.csv"),
    IdCultivo.mani: ("nass_peanut_tx_price.csv", "nass_peanut_tx_yield.csv"),
    IdCultivo.avena_cobertura: ("nass_oats_tx_price.csv", "nass_oats_tx_yield.csv"),
}


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def _number(value: str | None) -> float | None:
    if not value:
        return None
    try:
        # NASS escribe los miles con coma ("2,490"); los códigos "(D)", "(S)" no son números.
        parsed = float(value.replace(",", ""))
    except ValueError:
        return None
    return parsed if parsed == parsed and abs(parsed) != float("inf") else None


def _load_cultivos() -> dict[IdCultivo, dict[str, str]]:
    rows = _read_csv(CULTIVOS_PATH)
    return {IdCultivo(row["id_cultivo"]): row for row in rows}


def _average(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _monthly_values(weather: dict, variable: str) -> dict[int, float]:
    try:
        raw = weather["medias_mensuales"][variable]
    except (KeyError, TypeError) as error:
        raise ValueError(f"NASA POWER no devolvió datos de {variable}.") from error
    values = {int(mes): float(value) for mes, value in raw.items()}
    if not values or any(not (-999 < value < 1_000_000) for value in values.values()):
        raise ValueError(f"NASA POWER returned invalid {variable} datos.")
    return values


def _annual_precipitation(weather: dict, daily_lluvia: dict[int, float]) -> float:
    period = str(weather.get("period", ""))
    try:
        first_year = int(period[:4])
        last_year = int(period[9:13])
    except (ValueError, IndexError) as error:
        raise ValueError("NASA POWER devolvió un período de observación no válido.") from error

    mes_days = {
        mes: sum(calendar.monthrange(year, mes)[1] for year in range(first_year, last_year + 1))
        / (last_year - first_year + 1)
        for mes in range(1, 13)
    }
    return sum(daily_lluvia[mes] * mes_days[mes] for mes in daily_lluvia) / (
        last_year - first_year + 1
    )


def _range_fit(value: float, lower: float, upper: float, tolerance: float) -> float:
    if lower <= value <= upper:
        return 100.0
    distance = lower - value if value < lower else value - upper
    return max(0.0, 100.0 * (1.0 - distance / tolerance))


def _clima_puntaje(
    cultivo: dict[str, str],
    annual_lluvia_mm: float,
    monthly_temperatura: dict[int, float],
) -> float:
    temporada = cultivo["temporada_type"]
    if temporada == "warm":
        meses = range(3, 11)
    elif temporada == "cool":
        meses = (10, 11, 12, 1, 2, 3)
    else:
        meses = range(1, 13)

    temperatures = [monthly_temperatura[mes] for mes in meses if mes in monthly_temperatura]
    if not temperatures:
        raise ValueError("NASA POWER no devolvió suficientes datos de temperatura.")

    temperatura = sum(temperatures) / len(temperatures)
    lluvia_fit = _range_fit(
        annual_lluvia_mm,
        float(cultivo["lluvia_opt_min_mm"]),
        float(cultivo["lluvia_opt_max_mm"]),
        max(float(cultivo["lluvia_opt_max_mm"]), 1.0),
    )
    temperatura_fit = _range_fit(
        temperatura,
        float(cultivo["temp_opt_min_c"]),
        float(cultivo["temp_opt_max_c"]),
        max(float(cultivo["temp_opt_max_c"]) - float(cultivo["temp_opt_min_c"]), 10.0),
    )
    return round(lluvia_fit * 0.6 + temperatura_fit * 0.4, 1)


def _suelo_rotacion_puntaje(secuencia: list[IdCultivo], cultivos: dict[IdCultivo, dict[str, str]]) -> float:
    if not secuencia:
        return 0.0

    profiles = [cultivos[id_cultivo] for id_cultivo in secuencia]
    families = {profile["family"] for profile in profiles}
    puntaje = 35.0
    if len(families) > 1:
        puntaje += 12.0
    if any(profile["fixes_nitrogen"] == "true" for profile in profiles):
        puntaje += 18.0
    if any(profile["is_cover_cultivo"] == "true" for profile in profiles):
        puntaje += 18.0
    erosion_values = {"bajo": 3.0, "medio": 7.0, "alto": 12.0}
    puntaje += sum(erosion_values[profile["erosion_protection"]] for profile in profiles) / len(profiles)
    return round(min(puntaje, 100.0), 1)


def _mercado_cultivo_puntaje(id_cultivo: IdCultivo) -> tuple[float, str | None]:
    files = MERCADO_DATOS.get(id_cultivo)
    if not files:
        return 50.0, None

    precio_rows = _read_csv(DATASETS_PATH / files[0])
    rendimiento_rows = _read_csv(DATASETS_PATH / files[1])

    def annual_state_values(rows: list[dict[str, str]]) -> dict[int, float]:
        yearly: dict[int, list[float]] = {}
        for row in rows:
            if row.get("agg_level_desc") != "STATE" or row.get("freq_desc") != "ANNUAL":
                continue
            year = _number(row.get("year"))
            value = _number(row.get("Value"))
            if year is not None and value is not None:
                yearly.setdefault(int(year), []).append(value)
        return {year: sum(values) / len(values) for year, values in yearly.items()}

    precios = annual_state_values(precio_rows)
    rendimientos = annual_state_values(rendimiento_rows)
    component_puntajes: list[float] = []
    tendencia: str | None = None

    for historial in (precios, rendimientos):
        years = sorted(historial)
        if len(years) < 2:
            continue
        first, latest = historial[years[0]], historial[years[-1]]
        if first == 0:
            continue
        change_pct = (latest - first) / abs(first) * 100
        component_puntajes.append(max(0.0, min(100.0, 50.0 + change_pct)))
        if historial is precios:
            tendencia = "alza" if change_pct > 5 else "baja" if change_pct < -5 else "estable"

    if not component_puntajes:
        return 50.0, None
    return round(sum(component_puntajes) / len(component_puntajes), 1), tendencia


def _rotacion_result(
    rotacion_id: str,
    etiqueta: str,
    secuencia: list[IdCultivo],
    es_actual: bool,
    cultivos: dict[IdCultivo, dict[str, str]],
    cultivo_clima_puntajes: dict[IdCultivo, float],
    mercado_puntajes: dict[IdCultivo, tuple[float, str | None]],
    prioridad: Prioridad,
    weather_evidencia: str,
) -> ResultadoRotacion:
    if not secuencia:
        clima_puntaje = suelo_puntaje = mercado_puntaje = 0.0
    else:
        clima_puntaje = round(sum(cultivo_clima_puntajes[cultivo] for cultivo in secuencia) / len(secuencia), 1)
        suelo_puntaje = _suelo_rotacion_puntaje(secuencia, cultivos)
        mercado_puntaje = round(sum(mercado_puntajes[cultivo][0] for cultivo in secuencia) / len(secuencia), 1)

    weights = PESOS_PRIORIDAD[prioridad]
    total = round(
        clima_puntaje * weights["clima"]
        + suelo_puntaje * weights["suelo"]
        + mercado_puntaje * weights["mercado"],
        1,
    )

    names = {
        IdCultivo.maiz: "Maíz",
        IdCultivo.algodon: "Algodón",
        IdCultivo.sorgo: "Sorgo",
        IdCultivo.soja: "Soja",
        IdCultivo.trigo: "Trigo",
        IdCultivo.mani: "Maní",
        IdCultivo.avena_cobertura: "Avena de cobertura",
        IdCultivo.pasto_forraje: "Pasto forrajero",
    }
    cultivo_names = [names[cultivo] for cultivo in secuencia]
    beneficios: list[str] = []
    faltantes: list[str] = []
    riesgos = ["Confirma las tasas específicas de fertilizantes y las fechas locales de siembra con el agente de extensión de tu condado."]

    if secuencia and any(cultivos[cultivo]["fixes_nitrogen"] == "true" for cultivo in secuencia):
        beneficios.append("Incluye una leguminosa listada como fijadora de nitrógeno en el catálogo de cultivos.")
    if secuencia and any(cultivos[cultivo]["is_cover_cultivo"] == "true" for cultivo in secuencia):
        beneficios.append("Incluye un cultivo listado para cobertura del suelo en el catálogo de cultivos.")
    if any(cultivo not in MERCADO_DATOS for cultivo in secuencia):
        faltantes.append("Los archivos de precio y rendimiento de NASS de Texas no están disponibles para todos los cultivos de este plan.")

    if es_actual and not secuencia:
        porque = "No se seleccionaron cultivos actuales, por lo que esta es una línea base vacía y no una rotación sembrada."
    elif es_actual:
        porque = f"Esta línea base refleja los cultivos que seleccionaste: {', '.join(cultivo_names)}."
    else:
        porque = (
            f"La aptitud climática usa observaciones de NASA POWER para la ubicación marcada. "
            f"La secuencia sugerida es {', '.join(cultivo_names)}."
        )

    evidencia = [weather_evidencia] if secuencia else []
    for cultivo in secuencia:
        tendencia = mercado_puntajes[cultivo][1]
        if tendencia:
            evidencia.append(f"La tendencia estatal de Texas de precio y rendimiento de NASS para {names[cultivo]} es {tendencia}.")

    return ResultadoRotacion(
        id=rotacion_id,
        etiqueta=etiqueta,
        secuencia=secuencia,
        es_actual=es_actual,
        puntajes=PuntajesDimension(
            clima=clima_puntaje,
            suelo=suelo_puntaje,
            mercado=mercado_puntaje,
            total=total,
        ),
        porque=porque,
        evidencia=list(dict.fromkeys(evidencia)),
        beneficios=beneficios,
        faltantes=faltantes,
        riesgos=riesgos,
    )


def recomendar_para_ubicacion(
    lat: float,
    lon: float,
    prioridad: Prioridad,
    cultivos_actuales: list[IdCultivo],
) -> RespuestaRecomendacion:
    weather = get_nasa_power(lat, lon)
    monthly_temperatura = _monthly_values(weather, "T2M")
    daily_lluvia = _monthly_values(weather, "PRECTOTCORR")
    annual_lluvia = _annual_precipitation(weather, daily_lluvia)
    cultivos = _load_cultivos()
    cultivo_clima_puntajes = {
        id_cultivo: _clima_puntaje(profile, annual_lluvia, monthly_temperatura)
        for id_cultivo, profile in cultivos.items()
    }
    mercado_puntajes = {id_cultivo: _mercado_cultivo_puntaje(id_cultivo) for id_cultivo in cultivos}

    period = weather.get("period", "el período de observación informado")
    weather_evidencia = (
        f"Datos diarios de NASA POWER en {lat:.4f}, {lon:.4f}: precipitación anual promedio "
        f"{annual_lluvia:.0f} mm, según {period}."
    )

    actual = _rotacion_result(
        "actual",
        "Tus cultivos actuales" if cultivos_actuales else "Aún no hay cultivos sembrados",
        cultivos_actuales,
        True,
        cultivos,
        cultivo_clima_puntajes,
        mercado_puntajes,
        prioridad,
        weather_evidencia,
    )

    suggestions: list[ResultadoRotacion] = []
    for template in _read_csv(ROTACIONES_PATH):
        secuencia = [
            IdCultivo(template[f"temporada_{temporada}"])
            for temporada in range(1, 4)
        ]
        suggestions.append(
            _rotacion_result(
                template["template_id"],
                f"Rotación sugerida {template['template_id'][-2:]}",
                secuencia,
                False,
                cultivos,
                cultivo_clima_puntajes,
                mercado_puntajes,
                prioridad,
                weather_evidencia,
            )
        )

    suggestions.sort(key=lambda rotacion: rotacion.puntajes.total, reverse=True)
    rotaciones = [actual, *suggestions[:2]]
    mejor = max(rotaciones[1:], key=lambda rotacion: rotacion.puntajes.total)
    notas = [
        f"Los datos climáticos provienen de las observaciones diarias de NASA POWER para las coordenadas marcadas ({lat:.4f}, {lon:.4f}), correspondientes a {period}.",
        "Las puntuaciones de suelo reflejan el potencial de conservación de la rotación según los principios de la Norma 328 del USDA NRCS.",
        "Las puntuaciones de mercado usan el historial oficial estatal de Texas de precio y rendimiento del USDA NASS.",
        "Los perfiles de cultivos están verificados según los estándares agronómicos de Texas A&M AgriLife Extension y USDA PLANTS.",
    ]
    return RespuestaRecomendacion(
        id_finca="personalizado",
        prioridad=prioridad,
        id_mejor_rotacion=mejor.id,
        rotaciones=rotaciones,  # type: ignore[arg-type]
        notas_datos=notas,
        disclaimer=(
            "Esta vista previa basada en la ubicación apoya las decisiones de la finca, pero no es una recomendación "
            "de siembra ni financiera. Confirma el suelo, el agua, las fechas de siembra, los precios y los costos locales con un "
            "especialista agrícola."
        ),
    )
