"""
FarmGo - Servicio de Explicación y LLM (Groq / IA Existente).
Responsable: Integrante 1 (Tech Lead) integrado al pipeline del MVP.

Regla de oro:
- Los números los calcula el código, no el modelo.
- El modelo usa solo los datos recibidos (hechos y reglas_aplicadas), no inventa cifras y reporta faltantes en faltantes.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from app.contracts import Prioridad, ResultadoRotacion, RotacionPuntuada
logger = logging.getLogger(__name__)

# Intentar inicializar cliente Groq si existe la clave en el entorno
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
_groq_client = None
if GROQ_API_KEY:
    try:
        from groq import Groq
        _groq_client = Groq(api_key=GROQ_API_KEY)
    except Exception as exc:
        logger.warning(f"No se pudo inicializar Groq client: {exc}")


def _generate_rule_based_explanation(prioridad: Prioridad, r: RotacionPuntuada) -> dict:
    """Generador agronómico determinista que cumple el contrato sin inventar datos."""
    rules = set(r.reglas_aplicadas)
    seq_names = [c.value.replace("_", " ").title() for c in r.secuencia]
    seq_str = " → ".join(seq_names)

    # Construcción de 'porque'
    if r.es_actual:
        porque = f"Rotación actual ({seq_str}): representa la práctica histórica registrada en la parcela."
        if "same_family_penalty" in rules:
            porque += " Presenta riesgo por continuidad de la misma familia botánica sin descanso del suelo."
        elif "bare_suelo_riesgo" in rules:
            porque += " Deja el suelo expuesto a la intemperie en períodos críticos de bajo NDVI."
    else:
        razones = []
        if "nitrogen_fixation" in rules:
            razones.append("incorpora una leguminosa para fijar nitrógeno biológico")
        if "winter_cover_cultivo" in rules or "erosion_mitigation" in rules:
            razones.append("protege el suelo contra la erosión en los meses fríos")
        if "drought_tolerant_cultivo" in rules:
            razones.append("incluye cultivos de alta tolerancia a sequía para ahorrar agua")
        if "break_pest_cycle" in rules:
            razones.append("alterna familias botánicas para interrumpir el ciclo de plagas")

        if razones:
            porque = f"Sugerida para {prioridad.value}: " + ", ".join(razones) + "."
        else:
            porque = f"Sugerida para {prioridad.value}: optimiza el equilibrio entre suelo, clima y mercado regional."

    # Evidencia: toma hechos reales con cifras cuantificadas de r.hechos
    evidencia = [f for f in r.hechos if any(k in f for k in ["mm", "%", "K=", "$", "NASA", "SSURGO", "meses"])][:3]
    if not evidencia and r.hechos:
        evidencia = r.hechos[:2]

    # Beneficios
    beneficios: list[str] = []
    if "nitrogen_fixation" in rules:
        beneficios.append("Aporte de nitrógeno biológico que reduce la dependencia de fertilizantes sintéticos.")
    if "winter_cover_cultivo" in rules or "erosion_mitigation" in rules:
        beneficios.append("Cobertura vegetal activa que previene la pérdida de suelo por viento y lluvia.")
    if "drought_tolerant_cultivo" in rules:
        beneficios.append("Menor requerimiento hídrico durante la temporada de crecimiento.")
    if "diverse_root_depth" in rules:
        beneficios.append("Descompactación del suelo y mejor infiltración por alternancia de raíces profundas y medias.")
    if "alto_gross_margin" in rules:
        beneficios.append("Mayor margen bruto estimado por acre según rendimientos históricos.")
    if not beneficios:
        beneficios.append("Diversificación del riesgo agronómico y comercial en la parcela.")

    # Faltantes
    faltantes = [
        "No se conoce el sistema de riego específico (goteo, aspersión o secano) de la parcela.",
        "Los precios y rendimientos son promedios estatales de Texas, no específicos del condado.",
    ]

    # Riesgos
    riesgos = [
        "Revisar fechas de siembra y disponibilidad de semilla con la extensión agrícola local (Texas A&M AgriLife).",
        "Confirmar compatibilidad de maquinaria para la siembra y cosecha de la secuencia.",
    ]

    return {
        "porque": porque,
        "evidencia": evidencia,
        "beneficios": beneficios,
        "faltantes": faltantes,
        "riesgos": riesgos,
    }


def explain_rotaciones(
    prioridad: Prioridad,
    rotaciones: list[RotacionPuntuada],
) -> list[ResultadoRotacion]:
    """
    Función orquestadora del componente Explicador.
    Recibe las rotaciones con sus puntajes y hechos, y devuelve la lista de ResultadoRotacion.
    """
    results: list[ResultadoRotacion] = []

    for r in rotaciones:
        # Por defecto generamos la explicación agronómica garantizada con hechos reales
        exp = _generate_rule_based_explanation(prioridad, r)

        # Si Groq está configurado, podemos invocar al LLM para enriquecer la redacción
        if _groq_client:
            try:
                prompt = f"""
                Eres un agrónomo experto de Texas A&M AgriLife. Redacta una explicación concisa para un agricultor.
                Prioridad elegida: {prioridad.value}
                Rotación: {[c.value for c in r.secuencia]} (es_actual: {r.es_actual})
                Puntajes: Clima={r.puntajes.clima}, Suelo={r.puntajes.suelo}, Mercado={r.puntajes.mercado}, Total={r.puntajes.total}
                Reglas aplicadas: {r.reglas_aplicadas}
                Hechos objetivos (USA SOLO ESTOS DATOS, NO INVENTES CIFRAS):
                {json.dumps(r.hechos, ensure_ascii=False)}

                Responde estrictamente con un JSON con las claves:
                - "porque": resumen en 1 o 2 oraciones de por qué se recomienda o qué caracteriza esta rotación.
                - "evidencia": lista de 2 o 3 hechos concretos tomados de los datos.
                - "beneficios": lista de 2 o 3 beneficios agronómicos o económicos.
                """
                response = _groq_client.chat.completions.create(
                    model="openai/gpt-oss-20b",
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"},
                    temperature=0.2,
                )
                content = json.loads(response.choices[0].message.content)
                if "porque" in content and isinstance(content["porque"], str):
                    exp["porque"] = content["porque"]
                if "evidencia" in content and isinstance(content["evidencia"], list) and content["evidencia"]:
                    exp["evidencia"] = [str(x) for x in content["evidencia"][:3]]
                if "beneficios" in content and isinstance(content["beneficios"], list) and content["beneficios"]:
                    exp["beneficios"] = [str(x) for x in content["beneficios"][:3]]
            except Exception as exc:
                logger.info(f"Groq API no disponible o respuesta no válida ({exc}), usando explicación agronómica estándar.")

        results.append(
            ResultadoRotacion(
                id=r.id,
                etiqueta=r.etiqueta,
                secuencia=r.secuencia,
                es_actual=r.es_actual,
                puntajes=r.puntajes,
                porque=exp["porque"],
                evidencia=exp["evidencia"],
                beneficios=exp["beneficios"],
                faltantes=exp["faltantes"],
                riesgos=exp["riesgos"],
            )
        )

    return results


# Mantener compatibilidad hacia atrás con el código que escribió el compañero
def explain_recomendacion(cultivo, clima_puntaje, suelo_puntaje, mercado_puntaje):
    if _groq_client:
        prompt = f"""
        Clima puntaje: {clima_puntaje}
        Suelo puntaje: {suelo_puntaje}
        Mercado puntaje: {mercado_puntaje}
        Cultivo recomendado: {cultivo}
        Explica en 5 viñetas. No inventes hechos. Usa solo los datos proporcionados.
        """
        response = _groq_client.chat.completions.create(
            model="openai/gpt-oss-20b",
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content
    return f"Recomendación para {cultivo}: puntaje clima {clima_puntaje}, suelo {suelo_puntaje}, mercado {mercado_puntaje}."
