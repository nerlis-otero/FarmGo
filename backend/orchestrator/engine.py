"""Recomendacion Engine: no consulta datos, solo combina las salidas de los agentes."""

PESOS = {
    "ganancia":       {"clima": 0.2, "suelo": 0.2, "mercado": 0.6},
    "agua_ahorro": {"clima": 0.6, "suelo": 0.2, "mercado": 0.2},
    "suelo_salud":  {"clima": 0.2, "suelo": 0.6, "mercado": 0.2},
    "equilibrado":     {"clima": 1 / 3, "suelo": 1 / 3, "mercado": 1 / 3},
}


def recomendar(clima: dict, suelo: dict, mercado: dict, prioridad: str) -> dict:
    w = PESOS.get(prioridad, PESOS["equilibrado"])
    overall = (
        w["clima"] * clima["puntajeClima"]
        + w["suelo"] * suelo["puntajeSuelo"]
        + w["mercado"] * mercado["puntajeMercado"]
    )
    return {
        "prioridad": prioridad,
        "puntajeGeneral": round(overall, 1),
        "mejorCultivoParaSembrar": (clima["cultivosCandidatos"] or [None])[0],
        "mejorCultivoParaVender": mercado["mejorCultivoMercado"],
        "rotacionRecomendada": suelo["rotacionRecomendada"],
    }