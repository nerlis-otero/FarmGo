"""Agente de mercado: datos reales de USDA NASS adaptados a la prioridad del agricultor."""
from app.contracts import IdCultivo
from app.services.mercado_service import obtener_metricas_mercado

# Cultivos comerciales evaluados
CULTIVOS = [IdCultivo.maiz, IdCultivo.algodon, IdCultivo.sorgo, IdCultivo.soja, IdCultivo.trigo, IdCultivo.mani]
TEXTO_TENDENCIA = {"alza": "precio en tendencia alcista", "estable": "precio estable", "baja": "precio en tendencia bajista"}
AJUSTE_TENDENCIA = {"alza": 5, "estable": 0, "baja": -10}

# Multiplicadores de idoneidad y restricción según el objetivo del agricultor
MULTIPLICADORES_AHORRO_AGUA = {
    IdCultivo.algodon: 2.2,  # Alta tolerancia a la sequía, excelente retorno comercial en secano
    IdCultivo.sorgo: 2.5,    # Cultivo de grano más resistente a la sequía en Texas
    IdCultivo.trigo: 1.8,    # Cultivo de invierno con baja demanda hídrica estacional
    IdCultivo.maiz: 0.5,     # Alto riesgo de estrés hídrico
    IdCultivo.mani: 0.3,     # Requisitos hídricos intensivos (mayor riesgo de pérdida)
    IdCultivo.soja: 0.9,
}

MULTIPLICADORES_SALUD_SUELO = {
    IdCultivo.soja: 3.5,    # Rotación de leguminosas óptima, fija N y crea residuo protector
    IdCultivo.sorgo: 2.2,   # Aporta biomasa radicular y materia orgánica significativas
    IdCultivo.trigo: 1.5,
    IdCultivo.mani: 0.8,    # Altera la estructura del suelo al cosechar; menor calificación de conservación
    IdCultivo.algodon: 0.7,
    IdCultivo.maiz: 0.7,
}


def run(_lat: float, _lon: float, prioridad: str) -> dict:
    p = prioridad.lower().replace(" ", "_")
    m = obtener_metricas_mercado(CULTIVOS)
    valid = {c: v for c, v in m.cultivos.items() if v.ingreso_por_acre is not None}
    if not valid:
        return {"mejorCultivoMercado": None, "puntajeMercado": 0, "razones": ["No hay datos de mercado disponibles"]}

    # Clasificación ponderada según la prioridad del agricultor
    def _rank_puntaje(item):
        cultivo, info = item
        rev = info.ingreso_por_acre
        tendencia = AJUSTE_TENDENCIA.get(info.precio_tendencia, 0)
        if "agua" in p:
            multiplier = MULTIPLICADORES_AHORRO_AGUA.get(cultivo, 1.0)
            return (rev * multiplier) + tendencia
        elif "suelo" in p:
            multiplier = MULTIPLICADORES_SALUD_SUELO.get(cultivo, 1.0)
            return (rev * multiplier) + tendencia
        elif "ganancia" in p:
            return rev + (tendencia * 2)
        else:  # equilibrado
            return rev + tendencia

    mejor, info = max(valid.items(), key=_rank_puntaje)

    # Escala de puntaje calibrada (600 USD/acre ≈ 90 pts base)
    puntaje = round(min(100, (info.ingreso_por_acre / 7.5) + 20 + AJUSTE_TENDENCIA.get(info.precio_tendencia, 0)))
    puntaje = max(0, min(100, puntaje))

    prioridad_context = ""
    if "agua" in p:
        prioridad_context = "Elegido por su alta eficiencia de retorno por agua según tu objetivo de ahorro."
    elif "suelo" in p:
        prioridad_context = "Elegido por su sólido valor de mercado combinado con beneficios biológicos para la salud del suelo."
    elif "ganancia" in p:
        prioridad_context = "Elegido para maximizar el ingreso bruto por acre según los precios de cosecha de Texas."
    else:
        prioridad_context = "Elegido por su margen bruto equilibrado, estabilidad de precios y gestión del riesgo."

    cultivo_name = mejor.value.replace("_", " ").title()
    if mejor == IdCultivo.mani:
        cultivo_name = "Maní"
    elif mejor == IdCultivo.avena_cobertura:
        cultivo_name = "Cultivo de cobertura avena"

    return {
        "mejorCultivoMercado": cultivo_name,
        "puntajeMercado": puntaje,
        "razones": [
            f"Ingreso bruto estimado: ${info.ingreso_por_acre} USD/acre (rendimiento promedio 2020-2025 a precios de 2025)",
            f"Tendencia de mercado: {TEXTO_TENDENCIA.get(info.precio_tendencia, 'sin datos de tendencia')}",
            prioridad_context,
            "Datos oficiales estatales de USDA NASS Texas (ingreso bruto antes de costos de producción)",
        ],
    }