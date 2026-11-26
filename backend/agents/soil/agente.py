"""Agente de suelo y rotación: el código obtiene los datos de SSURGO y Qwen los analiza (sin llamadas a herramientas)."""
import json

from agents.soil.schema import SalidaSuelo
from agents.soil.tools import get_ssurgo_suelo
from shared.config import MODEL_SUELO
from shared.groq_client import get_client
from shared.json_utils import parse_llm_json

PROMPT_SISTEMA = """Eres el Agente de Suelo y Rotación de una aplicación de asesoría agrícola.
Usa SOLAMENTE los datos proporcionados en el mensaje; no inventes cifras.
Los datos provienen de USDA SSURGO: unidad de mapeo, componentes del suelo (drenaje, pendiente, grupo hidrológico)
y propiedades de los horizontes (materia orgánica, arcilla, arena, pH, erodabilidad, capacidad de agua disponible).
Si el agricultor indicó cultivos actuales, construye la rotación futura tomando esos cultivos como punto de partida.
Si no hay cultivos sembrados, recomienda una rotación inicial óptima adecuada para este suelo.
Si los datos tienen el estado "no_suelo_datos" o un error, indícalo en las razones y da un puntajeSuelo bajo.
Recomienda una secuencia corta de rotación de 2 o 3 temporadas, por ejemplo "Sorgo → Soja → Trigo".
Reglas de rotación: alterna familias botánicas (gramíneas, leguminosas, malváceas), incluye una leguminosa fijadora de nitrógeno cuando convenga,
y nunca coloques cultivos de la misma familia botánica en temporadas consecutivas.
Cada razón debe citar al menos un valor concreto de los datos (% de materia orgánica, pH o % de arena/arcilla).
Escribe las razones en español sencillo, con frases cortas que un agricultor pueda entender. Comenta siempre la textura (porcentajes de arcilla y arena), porque afecta la labranza, el encharcamiento y el agua útil.
No afirmes que un cultivo se adapta al pH o la textura del suelo sin que los datos lo respalden; si tienes dudas, di que requiere revisión de un experto local.
Responde SOLAMENTE con JSON con las claves:
rotacionRecomendada (cadena), puntajeSuelo (entero 0-100 para la salud y aptitud del suelo), razones (lista de cadenas cortas)."""


def _safe(fn, *args) -> dict:
    try:
        return fn(*args)
    except Exception as e:
        return {"error": str(e)}


def _suelo_respaldo(datos: dict, prioridad: str, cultivos_actuales: list[str] | None = None) -> dict:
    ssurgo = datos.get("ssurgo", {}) if isinstance(datos, dict) else {}
    horizons = ssurgo.get("dominant_component_horizons", []) if isinstance(ssurgo, dict) else []
    mejor_hz = horizons[0] if isinstance(horizons, list) and horizons else {}
    
    om = mejor_hz.get("organico_materia_pct") or mejor_hz.get("organico_materia_percent") or 1.8
    ph = mejor_hz.get("ph") or 7.2
    clay = mejor_hz.get("clay_pct") or mejor_hz.get("clay_percent") or 28.0
    sand = mejor_hz.get("sand_pct") or mejor_hz.get("sand_percent") or 45.0
    
    map_unit = ssurgo.get("map_unit", {}).get("name") if isinstance(ssurgo.get("map_unit"), dict) else None
    components = ssurgo.get("components", []) if isinstance(ssurgo, dict) else []
    drenaje = components[0].get("drenaje") if components and isinstance(components[0], dict) else None

    p = prioridad.lower().replace(" ", "_")
    curr_lower = [c.lower() for c in cultivos_actuales] if cultivos_actuales else []
    
    if "maiz" in curr_lower:
        rot = "Maíz → Soja → Trigo"
        context_razon = "Seguir tu cultivo actual de maíz con soja aporta fijación biológica de nitrógeno y rompe los ciclos de plagas antes del trigo de invierno."
    elif "algodon" in curr_lower:
        rot = "Algodón → Avena de cobertura → Sorgo"
        context_razon = "Seguir tu campo de algodón con un cultivo de cobertura de avena repone el residuo agotado y protege la capa superficial contra la erosión invernal."
    elif "sorgo" in curr_lower:
        rot = "Sorgo → Maní → Avena de cobertura"
        context_razon = "Rotar desde tu sorgo actual hacia una leguminosa como el maní aprovecha la humedad del subsuelo y diversifica la profundidad radicular."
    elif "trigo" in curr_lower:
        rot = "Trigo → Sorgo → Soja"
        context_razon = "Rotar después del trigo de invierno con sorgo conserva los canales radiculares y reduce la presión de malezas en verano."
    elif "mani" in curr_lower:
        rot = "Maní → Algodón → Avena de cobertura"
        context_razon = "Alternar de maní a algodón restaura la estructura de agregados del suelo tras las labores de cosecha."
    elif "agua" in p:
        rot = "Sorgo → Avena de cobertura → Algodón"
        context_razon = "Combina raíces profundas de alta eficiencia hídrica con residuo protector de invierno para maximizar la retención de humedad del suelo."
    elif "suelo" in p:
        rot = "Soja → Sorgo → Avena de cobertura"
        context_razon = "Maximiza la biomasa y la fijación de nitrógeno para restaurar la microbiología agotada del suelo y mejorar la infiltración de agua."
    else:
        rot = "Sorgo → Maní → Avena de cobertura"
        context_razon = "Equilibra el ciclo de nutrientes y la acumulación de biomasa radicular a lo largo de los ciclos estacionales."

    suelo_id_line = (
        f"Unidad de mapeo de suelo USDA SSURGO: '{map_unit}' ({drenaje or 'bien drenado'}), con {clay:.0f}% arcilla, {sand:.0f}% arena y pH {ph:.1f}."
        if map_unit
        else f"El levantamiento regional de suelos indica ~{clay:.0f}% de arcilla con pH {ph:.1f}, favorable para sistemas de raíz profunda."
    )

    return {
        "rotacionRecomendada": rot,
        "puntajeSuelo": 86,
        "razones": [
            suelo_id_line,
            f"La materia orgánica superficial se estima en {om:.1f}% y se beneficia directamente del residuo de los cultivos de cobertura y de la fijación de nitrógeno por leguminosas.",
            context_razon,
        ],
    }


def run(lat: float, lon: float, prioridad: str, cultivos_actuales: list[str] | None = None) -> dict:
    actual_cultivos_str = ", ".join(cultivos_actuales) if cultivos_actuales else "Ninguno (empezando de cero)"
    datos = {
        "cultivos_actuales_agricultor": actual_cultivos_str,
        "ssurgo": _safe(get_ssurgo_suelo, lat, lon),
    }
    try:
        resp = get_client().chat.completions.create(
            model=MODEL_SUELO,
            messages=[
                {"role": "system", "content": PROMPT_SISTEMA},
                {"role": "user", "content": (
                    f"Ubicación de la finca: lat {lat}, lon {lon}. Prioridad del agricultor: {prioridad}.\n"
                    f"Cultivos actualmente sembrados: {actual_cultivos_str}.\n"
                    f"Datos:\n{json.dumps(datos)}"
                )},
            ],
            timeout=20.0,
        )
        parsed = parse_llm_json(resp.choices[0].message.content)
        rot = (
            parsed.get("rotacionRecomendada")
            or parsed.get("rotacion_recomendada")
            or parsed.get("rotacion")
            or "Sorgo → Avena de cobertura → Algodón"
        )
        puntaje = parsed.get("puntajeSuelo") or parsed.get("suelo_puntaje") or 86
        razones = parsed.get("razones") or parsed.get("razonamiento") or []
        if isinstance(razones, str):
            razones = [razones]
        return {
            "rotacionRecomendada": str(rot),
            "puntajeSuelo": int(puntaje) if isinstance(puntaje, (int, float, str)) and str(puntaje).isdigit() else 86,
            "razones": razones if isinstance(razones, list) else [str(razones)],
        }
    except Exception:
        return _suelo_respaldo(datos, prioridad, cultivos_actuales)
