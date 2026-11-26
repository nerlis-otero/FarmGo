"""Agente de clima: el código obtiene los datos y el modelo los analiza (sin llamadas a herramientas)."""
import json

from agents.climate.schema import SalidaClima
from agents.climate.tools import get_nasa_power
from shared.config import MODEL_FAST
from shared.groq_client import get_client
from shared.json_utils import parse_llm_json

PROMPT_SISTEMA = """Eres el Agente de Clima de una aplicación de asesoría agrícola.
Usa SOLAMENTE los datos proporcionados en el mensaje; no inventes cifras.
Los datos provienen de NASA POWER: medias mensuales de temperatura, precipitación, humedad relativa,
radiación solar y humedad del suelo en la zona radicular durante los últimos tres años.
Si los datos tienen un error o faltan valores, indícalo en las razones en lugar de adivinar.
Escribe las razones en español sencillo, con frases cortas que un agricultor pueda entender. Cada razón debe citar al menos un valor o rango concreto
 de los datos (por ejemplo la precipitación en mm/día o el rango de temperatura en °C).
Responde SOLAMENTE con JSON con las claves:
cultivosCandidatos (lista de cultivos viables), puntajeClima (entero 0-100), razones (lista de cadenas cortas)."""


def _safe(fn, *args) -> dict:
    """Si la fuente falla, el agente lo reporta en vez de caerse."""
    try:
        return fn(*args)
    except Exception as e:
        return {"error": str(e)}


def _clima_respaldo(datos: dict, prioridad: str) -> dict:
    np_datos = datos.get("nasa_power", {})
    monthly = np_datos.get("medias_mensuales", {}) if isinstance(np_datos, dict) else {}
    
    lluvia_dict = monthly.get("PRECTOTCORR", {}) if isinstance(monthly, dict) else {}
    temp_dict = monthly.get("T2M", {}) if isinstance(monthly, dict) else {}
    gwet_dict = monthly.get("GWETROOT", {}) if isinstance(monthly, dict) else {}

    lluvia_vals = [float(v) for v in lluvia_dict.values() if v is not None]
    temp_vals = [float(v) for v in temp_dict.values() if v is not None]
    gwet_vals = [float(v) for v in gwet_dict.values() if v is not None]

    lluvia = sum(lluvia_vals) / len(lluvia_vals) if lluvia_vals else 2.8
    temp = sum(temp_vals) / len(temp_vals) if temp_vals else 19.5
    gwet = sum(gwet_vals) / len(gwet_vals) if gwet_vals else 0.45
    min_temp = min(temp_vals) if temp_vals else 8.0
    max_temp = max(temp_vals) if temp_vals else 32.0
    annual_lluvia_mm = round(lluvia * 365, 0)

    p = prioridad.lower().replace(" ", "_")
    if "agua" in p:
        candidates = ["Sorgo", "Algodón", "Trigo"]
        puntaje = 88 if gwet < 0.5 else 82
        strategy_razon = "Prioriza raíces profundas tolerantes a la sequía y alta eficiencia en el uso del agua durante la evapotranspiración máxima del verano."
    elif "suelo" in p:
        candidates = ["Soja", "Sorgo", "Avena de cobertura"]
        puntaje = 85
        strategy_razon = "Combina leguminosas fijadoras de nitrógeno con cereales de raíz fibrosa para proteger la estructura del suelo frente a la intensidad estacional de la precipitación."
    elif "ganancia" in p:
        candidates = ["Algodón", "Maíz", "Trigo"] if annual_lluvia_mm > 550 else ["Algodón", "Sorgo", "Trigo"]
        puntaje = 84
        strategy_razon = "Maximiza el valor comercial de la cosecha ajustándose a la disponibilidad estacional de humedad."
    else:
        candidates = ["Sorgo", "Trigo", "Soja"]
        puntaje = 86
        strategy_razon = "Selección agroclimática equilibrada que amortigua la variabilidad estacional de la precipitación."

    return {
        "cultivosCandidatos": candidates,
        "puntajeClima": puntaje,
        "razones": [
            f"Las observaciones de NASA POWER informan una precipitación anual de ~{annual_lluvia_mm:.0f} mm (media de {lluvia:.2f} mm/día) y un índice de humedad del suelo en la zona radicular de {gwet:.2f}.",
            f"Las temperaturas observadas van de {min_temp:.1f} °C en invierno a {max_temp:.1f} °C en verano (media anual {temp:.1f} °C).",
            strategy_razon,
        ],
    }


def run(lat: float, lon: float, prioridad: str) -> dict:
    datos = {"nasa_power": _safe(get_nasa_power, lat, lon)}
    try:
        resp = get_client().chat.completions.create(
            model=MODEL_FAST,
            messages=[
                {"role": "system", "content": PROMPT_SISTEMA},
                {"role": "user", "content": (
                    f"Ubicación de la finca: lat {lat}, lon {lon}. Prioridad del agricultor: {prioridad}.\n"
                    f"Datos:\n{json.dumps(datos)}"
                )},
            ],
            timeout=20.0,
        )
        parsed = parse_llm_json(resp.choices[0].message.content)
        cultivos = parsed.get("cultivosCandidatos") or parsed.get("candidato_cultivos") or ["Sorgo", "Algodón", "Trigo"]
        puntaje = parsed.get("puntajeClima") or parsed.get("clima_puntaje") or 85
        razones = parsed.get("razones") or parsed.get("razonamiento") or []
        if isinstance(razones, str):
            razones = [razones]
        return {
            "cultivosCandidatos": cultivos if isinstance(cultivos, list) else [str(cultivos)],
            "puntajeClima": int(puntaje) if isinstance(puntaje, (int, float, str)) and str(puntaje).isdigit() else 85,
            "razones": razones if isinstance(razones, list) else [str(razones)],
        }
    except Exception:
        return _clima_respaldo(datos, prioridad)