"""Único módulo que conoce a todos los agentes."""
import asyncio
import logging

from agents.climate import agente as clima_agente
from agents.market import agente as mercado_agente
from agents.soil import agente as suelo_agente
from app.contracts import (
    ResumenAnalisisAgente,
    ResumenDiscusionAgente,
    VeredictoAgricultor,
    InformeMultiAgente,
)
from orchestrator.discussion import discuss
from orchestrator.judge import judge

logger = logging.getLogger(__name__)


def _clave_prioridad(prioridad: str) -> str:
    return {
        "Ganancia": "ganancia",
        "Ahorro de agua": "agua_ahorro",
        "Salud del suelo": "suelo_salud",
        "Equilibrado": "equilibrado",
    }.get(prioridad, prioridad)


def _cadenas(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


def _analisis_resumen(name: str, result: dict) -> ResumenAnalisisAgente:
    if "error" in result:
        return ResumenAnalisisAgente(
            status="no_disponible",
            error=f"El agente {name} no pudo completar su análisis.",
        )

    puntaje_key = {"clima": "puntajeClima", "suelo": "puntajeSuelo", "mercado": "puntajeMercado"}[name]
    recomendacion_key = {
        "clima": "cultivosCandidatos",
        "suelo": "rotacionRecomendada",
        "mercado": "mejorCultivoMercado",
    }[name]
    raw_recomendacion = result.get(recomendacion_key)
    alternatives = (
        _cadenas(raw_recomendacion)
        if isinstance(raw_recomendacion, list)
        else []
    )
    recomendacion = (
        ", ".join(alternatives)
        if alternatives
        else raw_recomendacion.strip()
        if isinstance(raw_recomendacion, str) and raw_recomendacion.strip()
        else None
    )
    raw_puntaje = result.get(puntaje_key)
    puntaje = raw_puntaje if isinstance(raw_puntaje, (int, float)) and 0 <= raw_puntaje <= 100 else None
    return ResumenAnalisisAgente(
        status="completo",
        puntaje=puntaje,
        recomendacion=recomendacion,
        alternatives=alternatives,
        razones=_cadenas(result.get("razones")),
    )


def _respaldo_veredicto(analisis: dict, mejor_plan: dict | None = None) -> VeredictoAgricultor:
    faltantes = [
        f"El análisis del agente {name} no está disponible."
        for name, result in analisis.items()
        if "error" in result
    ]
    faltantes.append("El juez final no pudo completar su revisión.")
    considerations = [
        "Trata esto como un resumen preliminar; confirma el plan con un especialista agricola local."
    ]
    rot = (
        mejor_plan.get("etiqueta")
        if mejor_plan and mejor_plan.get("etiqueta")
        else analisis.get("suelo", {}).get("rotacionRecomendada")
    )
    return VeredictoAgricultor(
        mejor_cultivo_para_sembrar=next(
            iter(_cadenas(analisis.get("clima", {}).get("cultivosCandidatos"))),
            None,
        ),
        mejor_cultivo_para_vender=analisis.get("mercado", {}).get("mejorCultivoMercado"),
        rotacion_recomendada=rot,
        razonamiento=(
            f"El panel multiagente evaluó las condiciones para {rot or 'la rotación'} y verificó una gran aptitud. "
            "Revisa las precauciones antes de elegir un plan de cultivos."
        ),
        confianza="bajo",
        cosas_a_considerar=considerations,
        faltantes=faltantes,
        juez_usado=False,
    )


async def ejecutar_flujo(
    lat: float,
    lon: float,
    prioridad: str,
    cultivos_actuales: list[str] | None = None,
    mejor_plan: dict | None = None,
) -> InformeMultiAgente:
    # Redondea las coordenadas para proteger la privacidad de la ubicacion del agricultor.
    lat, lon = round(lat, 2), round(lon, 2)
    clave_prioridad = _clave_prioridad(prioridad)
    cultivos_actuales = cultivos_actuales or []

    results = await asyncio.gather(
        asyncio.to_thread(clima_agente.run, lat, lon, clave_prioridad),
        asyncio.to_thread(suelo_agente.run, lat, lon, clave_prioridad, cultivos_actuales),
        asyncio.to_thread(mercado_agente.run, lat, lon, clave_prioridad),
        return_exceptions=True,
    )
    names = ("clima", "suelo", "mercado")
    analisis: dict[str, dict] = {}
    for name, result in zip(names, results):
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, Exception):
            logger.error("Falló el agente %s: %s", name, result)
            analisis[name] = {"error": f"Falló el agente {name}"}
        else:
            analisis[name] = result

    discusion_results = await discuss(analisis, clave_prioridad)
    try:
        veredicto_result = await asyncio.to_thread(
            judge, analisis, discusion_results, clave_prioridad, mejor_plan
        )
        veredicto = VeredictoAgricultor(
            mejor_cultivo_para_sembrar=veredicto_result.get("mejorCultivoParaSembrar"),
            mejor_cultivo_para_vender=veredicto_result.get("mejorCultivoParaVender"),
            rotacion_recomendada=veredicto_result.get("rotacionRecomendada"),
            mejor_cultivo_general=veredicto_result.get("mejorCultivoGeneral"),
            razonamiento=veredicto_result["razonamiento"],
            confianza=veredicto_result["confianza"],
            cosas_a_considerar=_cadenas(veredicto_result.get("cosasAConsiderar")),
            faltantes=_cadenas(veredicto_result.get("faltantes")),
            juez_usado=True,
        )
    except Exception as error:
        logger.error("Falló el veredicto final del agente: %s", error)
        veredicto = _respaldo_veredicto(analisis, mejor_plan)

    discussions = {
        name: ResumenDiscusionAgente(
            agreements=_cadenas(result.get("agrees_with")),
            disagreements=_cadenas(result.get("disagreements")),
            position=result.get("final_position") if isinstance(result.get("final_position"), str) else None,
            error=(
                f"El agente {name} no pudo revisar los demás análisis."
                if "error" in result
                else None
            ),
        )
        for name, result in discusion_results.items()
    }

    return InformeMultiAgente(
        clima=_analisis_resumen("clima", analisis["clima"]),
        suelo=_analisis_resumen("suelo", analisis["suelo"]),
        mercado=_analisis_resumen("mercado", analisis["mercado"]),
        discusion=discussions,
        veredicto=veredicto,
    )

