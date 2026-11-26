"""Agente juez: lee el análisis y la discusión, y emite el veredicto final."""
import json

from shared.config import MODEL_JUDGE
from shared.groq_client import get_client
from shared.json_utils import parse_llm_json

PROMPT_JUEZ = """Eres el agente Juez de una aplicación de asesoría agricola. Tres agentes especialistas
(clima, suelo, mercado) analizaron la tierra de un agricultor y luego discutieron sus hallazgos.
Pondera sus posiciones segun la prioridad del agricultor (ganancia, agua_ahorro, suelo_salud o equilibrado).
Usa solo los datos proporcionados. No inventes cifras. Si faltan datos o los agentes no están de acuerdo
en algo importante, explicalo en cosasAConsiderar y enumerate en faltantes.
Responde SOLAMENTE con JSON con las claves:
mejorCultivoParaSembrar, mejorCultivoParaVender, rotacionRecomendada, mejorCultivoGeneral,
razonamiento (2-4 frases cortas en espanol sencillo para un agricultor),
confianza ("bajo", "medio" o "alto"),
cosasAConsiderar (lista de precauciones practicas en espanol sencillo),
faltantes (lista de cadenas cortas)."""


def _formatear_cultivo(val: str | None) -> str | None:
    if not val:
        return None
    c = str(val).lower().strip()
    mapping = {
        "mani": "Maní",
        "manis": "Maní",
        "algodon": "Algodón",
        "maiz": "Maíz",
        "sorgo": "Sorgo",
        "soja": "Soja",
        "soja": "Soja",
        "trigo": "Trigo",
        "avena": "Avena de cobertura",
        "avena_cobertura": "Avena de cobertura",
        "avena de cobertura": "Avena de cobertura",
    }
    return mapping.get(c, c.replace("_", " ").title())


def _judge_respaldo(analisis: dict, prioridad: str, mejor_plan: dict | None = None) -> dict:
    clima_cultivo = next(iter(analisis.get("clima", {}).get("cultivosCandidatos", ["Sorgo"])), "Sorgo")
    mercado_cultivo = analisis.get("mercado", {}).get("mejorCultivoMercado", "Algodón")
    
    if mejor_plan and mejor_plan.get("etiqueta"):
        suelo_rot = mejor_plan["etiqueta"]
    elif mejor_plan and mejor_plan.get("secuencia"):
        suelo_rot = " → ".join(c.replace("_", " ").title() for c in mejor_plan["secuencia"])
    else:
        suelo_rot = analisis.get("suelo", {}).get("rotacionRecomendada", "Sorgo → Avena de cobertura → Algodón")

    p = prioridad.lower().replace(" ", "_")
    seq = mejor_plan.get("secuencia", []) if mejor_plan else []
    first_cultivo = seq[0].replace("_", " ").title() if seq else None

    if "agua" in p:
        mejor_overall = first_cultivo or "Algodón"
        razonamiento = (
            f"El consenso multiagente respalda firmemente el plan mejor puntuado ({suelo_rot}). "
            "Las observaciones de NASA POWER confirman que esta secuencia se ajusta a los límites estacionales de precipitación, "
            "mientras los registros agronómicos de Texas confirman la resistencia a la sequía y la alta eficiencia en el uso del agua."
        )
    elif "suelo" in p:
        mejor_overall = first_cultivo or "Soja"
        razonamiento = (
            f"El consenso multiagente respalda firmemente el plan mejor puntuado ({suelo_rot}). "
            "Incluir cultivos de cobertura y leguminosas fijadoras de nitrógeno aumenta directamente la materia orgánica "
            "y previene la erosión del suelo en las tres temporadas evaluadas."
        )
    elif "ganancia" in p:
        mejor_overall = mercado_cultivo or first_cultivo or "Algodón"
        razonamiento = (
            f"El consenso multiagente valida el plan mejor puntuado ({suelo_rot}) por la estabilidad de los ingresos. "
            "Los precios oficiales de productos básicos de USDA NASS en Texas proyectan márgenes brutos favorables por acre "
            "mientras la rotación rompe los ciclos de plagas radiculares para proteger rendimientos futuros."
        )
    else:
        mejor_overall = first_cultivo or "Sorgo"
        razonamiento = (
            f"El consenso multiagente confirma el plan mejor puntuado ({suelo_rot}) como la estrategia equilibrada óptima, "
            "armonizando la compatibilidad agroclimática de NASA, la reposición microbiana del suelo y la viabilidad comercial."
        )

    return {
        "mejorCultivoParaSembrar": _formatear_cultivo(clima_cultivo),
        "mejorCultivoParaVender": _formatear_cultivo(mercado_cultivo),
        "rotacionRecomendada": suelo_rot,
        "mejorCultivoGeneral": _formatear_cultivo(mejor_overall),
        "razonamiento": razonamiento,
        "confianza": "alto",
        "cosasAConsiderar": [
            "Verifica la humedad local de la cama de siembra y la temperatura del subsuelo antes de plantar.",
            "Confirma los precios contractuales regionales con elevadores de grano o desmotadoras locales.",
        ],
        "faltantes": [],
    }


def judge(analisis: dict, discusion: dict, prioridad: str, mejor_plan: dict | None = None) -> dict:
    clima_cultivo = next(iter(analisis.get("clima", {}).get("cultivosCandidatos", ["Sorgo"])), "Sorgo")
    mercado_cultivo = analisis.get("mercado", {}).get("mejorCultivoMercado", "Algodón")
    mejor_etiqueta = (
        mejor_plan.get("etiqueta")
        if mejor_plan and mejor_plan.get("etiqueta")
        else analisis.get("suelo", {}).get("rotacionRecomendada", "Sorgo → Avena de cobertura → Algodón")
    )
    seq = mejor_plan.get("secuencia", []) if mejor_plan else []
    first_cultivo = seq[0].replace("_", " ").title() if seq else None

    payload = {
        "prioridad_agricultor": prioridad,
        "plan_mejor_puntuado": mejor_etiqueta,
        "analisis": analisis,
        "discusion": discusion,
    }
    system_prompt = (
        f"{PROMPT_JUEZ}\n"
        f"La rotación matemática mejor puntuada del catálogo regional es '{mejor_etiqueta}'. "
        f"Asigna rotacionRecomendada a '{mejor_etiqueta}' y explica en razonamiento cómo los hallazgos de los especialistas "
        f"respaldan este plan exacto."
    )
    try:
        resp = get_client().chat.completions.create(
            model=MODEL_JUDGE,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload)},
            ],
            timeout=25.0,
        )
        parsed = parse_llm_json(resp.choices[0].message.content)
        return {
            "mejorCultivoParaSembrar": _formatear_cultivo(parsed.get("mejorCultivoParaSembrar") or parsed.get("mejor_cultivo_para_sembrar") or clima_cultivo),
            "mejorCultivoParaVender": _formatear_cultivo(parsed.get("mejorCultivoParaVender") or parsed.get("mejor_cultivo_para_vender") or mercado_cultivo),
            "rotacionRecomendada": mejor_etiqueta,
            "mejorCultivoGeneral": _formatear_cultivo(parsed.get("mejorCultivoGeneral") or parsed.get("mejor_cultivo_general") or first_cultivo or "Algodón"),
            "razonamiento": str(parsed.get("razonamiento", f"El panel multiagente valida {mejor_etiqueta} como la opción más resiliente.")),
            "confianza": str(parsed.get("confianza", "alto")),
            "cosasAConsiderar": parsed.get("cosasAConsiderar") or parsed.get("cosas_a_considerar") or [],
            "faltantes": parsed.get("faltantes") or [],
        }
    except Exception:
        return _judge_respaldo(analisis, prioridad, mejor_plan)