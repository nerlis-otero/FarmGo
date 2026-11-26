"""
FarmGo - Motor de Puntuación de Rotaciones (Scoring Engine).
Responsable: Integrante 3.

Reglas del sistema:
- Los números los calcula el código, NUNCA el modelo de lenguaje.
- Siempre devuelve exactamente 3 rotaciones: la actual (es_actual=True) + 2 sugeridas (rot_01, rot_02).
- Aplica las reglas agronómicas de docs/reglas_suelo.md y los pesos de PESOS_PRIORIDAD.
- Genera hechos cuantitativos citables para que el LLM redacte porque, evidencia, beneficios, faltantes y riesgos sin inventar datos.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Optional

from app.contracts import (
    PESOS_PRIORIDAD,
    MetricasClima,
    IdCultivo,
    PuntajesDimension,
    MetricasMercado,
    Prioridad,
    RotacionPuntuada,
    MetricasRotacionSuelo,
)

ROOT_DIR = Path(__file__).resolve().parents[3]
CULTIVOS_FILE = ROOT_DIR / "data" / "crops.csv"
ROTACIONES_FILE = ROOT_DIR / "data" / "rotations.csv"


def _load_cultivos_catalog() -> dict[str, dict]:
    """Carga el catálogo agronómico de cultivos."""
    catalog = {}
    if CULTIVOS_FILE.exists():
        with open(CULTIVOS_FILE, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                catalog[row["id_cultivo"]] = row
    return catalog


def _load_rotacion_templates() -> list[dict]:
    """Carga las plantillas de rotación de 3 temporadas."""
    templates = []
    if ROTACIONES_FILE.exists():
        with open(ROTACIONES_FILE, mode="r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                templates.append(row)
    return templates


def _clamp(val: float, min_val: float = 0.0, max_val: float = 100.0) -> float:
    return max(min_val, min(max_val, val))


def _puntaje_suelo_dimension(
    secuencia: list[IdCultivo],
    cultivos_cat: dict[str, dict],
    suelo_rot: MetricasRotacionSuelo,
) -> tuple[float, list[str], list[str]]:
    """
    Calcula el puntaje de salud del suelo (0-100), reglas aplicadas y hechos agronómicos.
    Implementa docs/reglas_suelo.md.
    """
    puntaje = 50.0
    rules: list[str] = []
    hechos: list[str] = []

    suelo = suelo_rot.suelo
    k_fact = suelo.erodabilidad_k or 0.28
    pendiente = suelo.pendiente_pct or 1.0
    om_pct = suelo.organico_materia_pct or 1.5
    textura = suelo.textura or "Suelo franco"

    hechos.append(f"Textura del suelo: {textura}, pendiente: {pendiente}%, factor de erodabilidad K: {k_fact}.")
    hechos.append(f"Materia orgánica del suelo registrada en {om_pct}%.")

    # 1. Regla: Fijación de nitrógeno
    has_legume = any(cultivos_cat.get(c.value, {}).get("fixes_nitrogen") == "true" for c in secuencia)
    if has_legume:
        puntaje += 20.0
        rules.append("nitrogen_fixation")
        legumes = [cultivos_cat[c.value]["name_es"] for c in secuencia if cultivos_cat.get(c.value, {}).get("fixes_nitrogen") == "true"]
        hechos.append(f"Fijación biológica de nitrógeno aportada por {', '.join(legumes)}.")

    # 2. Regla: Leguminosa inmediatamente después de cereal
    for i in range(len(secuencia) - 1):
        c1 = cultivos_cat.get(secuencia[i].value, {})
        c2 = cultivos_cat.get(secuencia[i + 1].value, {})
        if c1.get("family") == "Poaceae" and c2.get("fixes_nitrogen") == "true":
            puntaje += 10.0
            rules.append("legume_after_cereal")
            hechos.append(f"Sinergia de fertilidad: leguminosa ({c2.get('name_es')}) sembrada tras cereal ({c1.get('name_es')}).")
            break

    # 3. Regla: Cobertura invernal y protección contra erosión
    has_cover = any(
        cultivos_cat.get(c.value, {}).get("is_cover_cultivo") == "true" or
        cultivos_cat.get(c.value, {}).get("erosion_protection") == "alto"
        for c in secuencia
    )
    if has_cover:
        puntaje += 15.0
        rules.append("winter_cover_cultivo")
        hechos.append("Incluye cultivo de cobertura o protección invernal que protege la estructura del suelo.")
        if k_fact >= 0.28 or pendiente >= 1.5:
            puntaje += 10.0
            rules.append("erosion_mitigation")
            hechos.append(f"Mitigación activa de erosión en suelo susceptible (K={k_fact}, pendiente={pendiente}%).")
    else:
        if k_fact >= 0.28 or pendiente >= 1.5:
            puntaje -= 15.0
            rules.append("bare_suelo_riesgo")
            hechos.append(f"Alerta: Suelo con riesgo de erosión (K={k_fact}) sin cultivo de cobertura invernal.")

    # 4. Regla: Familia botánica adyacente y ruptura de plagas
    families = [cultivos_cat.get(c.value, {}).get("family") for c in secuencia]
    has_same_family_adjacent = any(families[i] == families[i + 1] and families[i] is not None for i in range(len(families) - 1))
    is_monoculture = len(set(secuencia)) == 1

    if is_monoculture or has_same_family_adjacent:
        puntaje -= 25.0
        rules.append("same_family_penalty")
        hechos.append("Penalización fitosanitaria por cultivos consecutivos de la misma familia botánica.")
    else:
        puntaje += 10.0
        rules.append("break_pest_cycle")
        hechos.append("Alternancia de familias botánicas que interrumpe ciclos de patógenos y plagas.")

    # 5. Regla: Diversidad de estratos radiculares
    root_depths = {cultivos_cat.get(c.value, {}).get("root_depth_class") for c in secuencia if cultivos_cat.get(c.value, {}).get("root_depth_class")}
    if "deep" in root_depths and "medio" in root_depths:
        puntaje += 10.0
        rules.append("diverse_root_depth")
        hechos.append("Alternancia de raíces profundas y medias para descompactar estratos y mejorar infiltración.")

    # 6. Regla: Aporte de materia orgánica
    if om_pct <= 1.5:
        has_alto_om = any(cultivos_cat.get(c.value, {}).get("organico_materia_contribution") in ("alto", "medio") for c in secuencia)
        if has_alto_om:
            puntaje += 10.0
            rules.append("builds_organico_materia")
            hechos.append(f"Aporte continuo de biomasa y rastrojo para recuperar materia orgánica ({om_pct}% actual).")

    return round(_clamp(puntaje, 10.0, 98.0), 1), rules, hechos


def _puntaje_clima_dimension(
    secuencia: list[IdCultivo],
    cultivos_cat: dict[str, dict],
    clima: MetricasClima,
) -> tuple[float, list[str], list[str]]:
    """
    Calcula el puntaje climático e hídrico (0-100) según demanda de agua, tolerancia a sequía y lluvia.
    """
    puntaje = 65.0
    rules: list[str] = []
    hechos: list[str] = []

    # Precipitación total anual acumulada
    annual_lluvia_mm = sum(clima.seasonal_lluvia_mm.values()) if clima.seasonal_lluvia_mm else 500.0
    seco_meses = clima.seco_meses

    hechos.append(f"Precipitación estacional anual de NASA POWER: {round(annual_lluvia_mm)} mm con {seco_meses} meses secos.")

    # Calcular demanda hídrica promedio de la secuencia
    agua_reqs = []
    drought_tolerances = []
    for c in secuencia:
        datos = cultivos_cat.get(c.value, {})
        w_min = float(datos.get("agua_mm_temporada_min", 450))
        w_max = float(datos.get("agua_mm_temporada_max", 750))
        agua_reqs.append((w_min + w_max) / 2.0)
        drought_tolerances.append(datos.get("drought_tolerance", "medio"))

    avg_agua_demand = sum(agua_reqs) / len(agua_reqs) if agua_reqs else 550.0
    hechos.append(f"Demanda hídrica estacional promedio de la rotación: {round(avg_agua_demand)} mm.")

    # Evaluación de tolerancia a sequía
    alto_drought_cultivos = [secuencia[i] for i, dt in enumerate(drought_tolerances) if dt == "alto"]
    bajo_drought_cultivos = [secuencia[i] for i, dt in enumerate(drought_tolerances) if dt == "bajo"]

    if seco_meses >= 4:
        if alto_drought_cultivos:
            puntaje += 15.0
            rules.append("drought_tolerant_cultivo")
            names = [cultivos_cat[c.value]["name_es"] for c in alto_drought_cultivos]
            hechos.append(f"Alta tolerancia a sequía con {', '.join(names)}, ideal para los {seco_meses} meses secos.")
        if bajo_drought_cultivos:
            # Penalización base por demanda hídrica alta en zona seca.
            # Se añade penalización extra cuando la zona es muy árida (>= 6 meses secos)
            # o cuando hay varios cultivos de baja tolerancia en la misma rotación.
            # Respaldo: Texas A&M AgriLife Extension — Maíz en Texas de secano (2022):
            # «El maíz no se recomienda como cultivo principal de secano al oeste de la I-35
            #   por sus altas demandas de evapotranspiración (>600 mm/temporada).»
            base_penalty = 15.0
            extra_penalty = 10.0 if (seco_meses >= 6 or len(bajo_drought_cultivos) > 1) else 0.0
            puntaje -= (base_penalty + extra_penalty)
            rules.append("alto_agua_demand_penalty")
            names = [cultivos_cat[c.value]["name_es"] for c in bajo_drought_cultivos]
            hechos.append(
                f"Cultivos de alta exigencia hídrica ({', '.join(names)}) vulnerables en zona con "
                f"{seco_meses} meses secos (penalización hídrica aplicada: -{int(base_penalty + extra_penalty)} pts)."
            )
    else:
        puntaje += 5.0

    # Balance lluvia vs demanda
    if avg_agua_demand <= annual_lluvia_mm * 1.1:
        puntaje += 10.0
        rules.append("compatible_agua_balance")
        hechos.append("Demanda hídrica compatible con el régimen histórico de precipitaciones.")
    else:
        puntaje -= 10.0
        rules.append("agua_deficit_stress")
        hechos.append(f"Déficit hídrico estimado: {round(avg_agua_demand - annual_lluvia_mm)} mm sobre precipitación anual.")

    # Penalización por umbral de lluvia anual para cultivos de baja tolerancia a sequía.
    # Fuente: Texas A&M AgriLife Extension — Guía de producción de maíz de secano (2022):
    # «El maíz de secano no es económicamente viable por debajo de 500 mm de precipitación anual.
    #   El sorgo es el cultivo recomendado como reemplazo por debajo de ese umbral,
    #   con producción viable a partir de 350 mm/año.»
    # Se aplica independientemente de los meses secos (captura zonas áridas
    # con lluvias concentradas en pocos meses, como el oeste de Texas).
    if bajo_drought_cultivos:
        names = [cultivos_cat[c.value]["name_es"] for c in bajo_drought_cultivos]
        if annual_lluvia_mm < 350:
            # Zona extremadamente árida: cultivo inviable sin riego
            puntaje -= 25.0
            rules.append("precipitacion_below_dryland_minimum")
            hechos.append(
                f"Lluvia anual ({round(annual_lluvia_mm)} mm) por debajo del mínimo de secano para "
                f"{', '.join(names)} (umbral: 350 mm). Cultivo inviable sin irrigación. "
                f"(Texas A&M AgriLife Extension, 2022)"
            )
        elif annual_lluvia_mm < 500:
            # Zona árida: alto riesgo agronómico y económico
            puntaje -= 18.0
            rules.append("precipitacion_below_corn_dryland_threshold")
            hechos.append(
                f"Lluvia anual ({round(annual_lluvia_mm)} mm) por debajo del umbral de viabilidad de secano "
                f"para {', '.join(names)} (500 mm/año). Se recomienda sustituir por sorgo en esta zona. "
                f"(Texas A&M AgriLife Extension, 2022)"
            )
        elif annual_lluvia_mm < 600:
            # Zona marginal: zona de transición, riesgo moderado
            puntaje -= 8.0
            rules.append("precipitacion_marginal_for_bajo_drought_cultivos")
            hechos.append(
                f"Lluvia anual ({round(annual_lluvia_mm)} mm) en zona de transición para "
                f"{', '.join(names)}. Producción de secano posible pero con riesgo moderado de déficit hídrico en floración."
            )

    return round(_clamp(puntaje, 15.0, 98.0), 1), rules, hechos


def _puntaje_mercado_dimension(
    secuencia: list[IdCultivo],
    cultivos_cat: dict[str, dict],
    mercado: MetricasMercado,
) -> tuple[float, list[str], list[str]]:
    """
    Calcula el puntaje de mercado (0-100) según ingresos brutos por acre y tendencias de precios de NASS.
    """
    puntaje = 60.0
    rules: list[str] = []
    hechos: list[str] = []

    ingresos: list[float] = []
    alza_trends = 0
    baja_trends = 0

    for c in secuencia:
        m_info = mercado.cultivos.get(c)
        if m_info and m_info.ingreso_por_acre is not None:
            ingresos.append(m_info.ingreso_por_acre)
            if m_info.precio_tendencia == "alza":
                alza_trends += 1
            elif m_info.precio_tendencia == "baja":
                baja_trends += 1
        elif cultivos_cat.get(c.value, {}).get("is_forage") == "true":
            # Forraje aporta valor suplementario aunque no esté en el grano comercial directo
            rules.append("forage_supplemental_income")
            hechos.append("Generación de forraje como fuente de ingreso suplementario o ahorro en alimentación pecuaria.")

    if ingresos:
        avg_rev = sum(ingresos) / len(ingresos)
        hechos.append(f"Ingreso bruto promedio estimado por acre: ${round(avg_rev, 2)} USD/acre (USDA NASS).")
        # Escalar ingreso típico de Texas ($200 - $800/acre)
        if avg_rev >= 600:
            puntaje += 20.0
            rules.append("alto_gross_margin")
        elif avg_rev >= 400:
            puntaje += 10.0
        elif avg_rev < 250:
            puntaje -= 10.0
    else:
        hechos.append("Sin datos completos de ingreso por acre para todos los cultivos en NASS.")

    if alza_trends > 0:
        puntaje += 8.0
        rules.append("positive_precio_tendencia")
        hechos.append("Tendencia de precios favorable en mercado regional de Texas.")
    if baja_trends > 0:
        puntaje -= 8.0
        rules.append("downward_precio_pressure")
        hechos.append("Presión a la baja en precios históricos de mercado.")

    return round(_clamp(puntaje, 20.0, 95.0), 1), rules, hechos


def _puntaje_single_rotacion(
    rot_id: str,
    etiqueta: str,
    secuencia: list[IdCultivo],
    es_actual: bool,
    prioridad: Prioridad,
    cultivos_cat: dict[str, dict],
    clima: MetricasClima,
    suelo: MetricasRotacionSuelo,
    mercado: MetricasMercado,
) -> RotacionPuntuada:
    """Evalúa una rotación individual y devuelve el RotacionPuntuada con sus 4 puntajes y hechos."""
    suelo_puntaje, suelo_rules, suelo_facts = _puntaje_suelo_dimension(secuencia, cultivos_cat, suelo)
    clim_puntaje, clim_rules, clim_facts = _puntaje_clima_dimension(secuencia, cultivos_cat, clima)
    mkt_puntaje, mkt_rules, mkt_facts = _puntaje_mercado_dimension(secuencia, cultivos_cat, mercado)

    weights = PESOS_PRIORIDAD[prioridad]
    total = round(
        clim_puntaje * weights["clima"] + suelo_puntaje * weights["suelo"] + mkt_puntaje * weights["mercado"],
        1,
    )

    all_rules = list(dict.fromkeys(suelo_rules + clim_rules + mkt_rules))
    all_facts = list(dict.fromkeys(suelo_facts + clim_facts + mkt_facts))

    return RotacionPuntuada(
        id=rot_id,
        etiqueta=etiqueta,
        secuencia=secuencia,
        es_actual=es_actual,
        puntajes=PuntajesDimension(
            clima=clim_puntaje,
            suelo=suelo_puntaje,
            mercado=mkt_puntaje,
            total=total,
        ),
        reglas_aplicadas=all_rules,
        hechos=all_facts,
    )


def puntaje_rotaciones(
    prioridad: Prioridad,
    clima: MetricasClima,
    suelo: MetricasRotacionSuelo,
    mercado: MetricasMercado,
) -> list[RotacionPuntuada]:
    """
    Función orquestadora del motor de puntuación (Scoring Engine).
    Cumple el protocolo MotorPuntuacion del contrato.

    Devuelve exactamente 3 rotaciones:
    1. La actual (es_actual=True, id="actual").
    2. Rotación sugerida A (rot_01): mejor puntaje según prioridad.
    3. Rotación sugerida B (rot_02): segunda mejor según prioridad.
    """
    cultivos_cat = _load_cultivos_catalog()
    templates = _load_rotacion_templates()

    # 1. Determinar la secuencia actual
    actual_seq = suelo.actual_rotacion or [IdCultivo.algodon, IdCultivo.algodon, IdCultivo.algodon]
    actual_rot = _puntaje_single_rotacion(
        rot_id="actual",
        etiqueta="Rotación actual (detectada con CropScape)",
        secuencia=actual_seq,
        es_actual=True,
        prioridad=prioridad,
        cultivos_cat=cultivos_cat,
        clima=clima,
        suelo=suelo,
        mercado=mercado,
    )

    # 2. Evaluar todas las plantillas candidatas
    candidato_puntajes: list[tuple[float, dict, list[IdCultivo]]] = []
    actual_seq_tuples = tuple(c.value for c in actual_seq)

    for tpl in templates:
        seq = [IdCultivo(tpl["temporada_1"]), IdCultivo(tpl["temporada_2"]), IdCultivo(tpl["temporada_3"])]
        # Evitar sugerir exactamente la rotación actual o el control negativo obvio tpl_07 si hay mejores opciones
        if tuple(c.value for c in seq) == actual_seq_tuples:
            continue

        scored = _puntaje_single_rotacion(
            rot_id=tpl["template_id"],
            etiqueta=tpl.get("etiqueta", tpl["template_id"]),
            secuencia=seq,
            es_actual=False,
            prioridad=prioridad,
            cultivos_cat=cultivos_cat,
            clima=clima,
            suelo=suelo,
            mercado=mercado,
        )
        candidato_puntajes.append((scored.puntajes.total, tpl, seq))

    # Ordenar candidatos de mayor a menor puntaje según la prioridad elegida
    candidato_puntajes.sort(key=lambda x: x[0], reverse=True)

    # Seleccionar las 2 mejores sugerencias
    sug_a = candidato_puntajes[0] if len(candidato_puntajes) > 0 else (0.0, {}, [IdCultivo.sorgo, IdCultivo.soja, IdCultivo.avena_cobertura])
    sug_b = candidato_puntajes[1] if len(candidato_puntajes) > 1 else (0.0, {}, [IdCultivo.trigo, IdCultivo.mani, IdCultivo.pasto_forraje])

    rot_01 = _puntaje_single_rotacion(
        rot_id="rot_01",
        etiqueta="Rotación sugerida A",
        secuencia=sug_a[2],
        es_actual=False,
        prioridad=prioridad,
        cultivos_cat=cultivos_cat,
        clima=clima,
        suelo=suelo,
        mercado=mercado,
    )

    rot_02 = _puntaje_single_rotacion(
        rot_id="rot_02",
        etiqueta="Rotación sugerida B",
        secuencia=sug_b[2],
        es_actual=False,
        prioridad=prioridad,
        cultivos_cat=cultivos_cat,
        clima=clima,
        suelo=suelo,
        mercado=mercado,
    )

    # Siempre devuelve 3: la actual + 2 sugeridas
    return [actual_rot, rot_01, rot_02]
