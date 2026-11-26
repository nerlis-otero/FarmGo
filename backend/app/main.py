"""
FarmGo - API minima (integrante 1).

Las ubicaciones marcadas usan clima de NASA POWER y los datos de cultivo del repositorio.
Las fincas de ejemplo mantienen el mock contractual.

Correr desde la carpeta backend/:
    python -m uvicorn app.main:app --reload --port 8000
"""
import json
import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
try:
    import requests
    RequestException = requests.RequestException
except ImportError:
    class RequestException(Exception):
        pass

from app.contracts import (
    PESOS_PRIORIDAD,
    IdCultivo,
    MetricasMercado,
    SolicitudRecomendacion,
    RespuestaRecomendacion,
)
from app.location_analysis import recomendar_para_ubicacion
from app.services.mercado_service import obtener_metricas_mercado
from orchestrator.pipeline import ejecutar_flujo

ROOT = Path(__file__).resolve().parents[2]  # raiz del repo
RUTA_SIMULACION = ROOT / "data" / "mocks" / "recommend_farm_1.json"
RUTA_FINCAS = ROOT / "data" / "farms.json"

app = FastAPI(title="FarmGo", version="0.1.0")
logger = logging.getLogger(__name__)

try:
    from chatbot import router as chat_router
    app.include_router(chat_router)
except Exception as e:
    logger.warning("No se pudo montar el enrutador del chatbot: %s", e)

# Permite que el frontend (Next.js local o en Vercel) llame al API sin bloqueos de CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def cargar_fincas() -> list[dict]:
    return json.loads(RUTA_FINCAS.read_text(encoding="utf-8"))["fincas"]


def cargar_simulacion() -> RespuestaRecomendacion:
    return RespuestaRecomendacion(**json.loads(RUTA_SIMULACION.read_text(encoding="utf-8")))


@app.get("/salud")
def salud() -> dict:
    return {"status": "regular"}


@app.get("/fincas")
def fincas() -> list[dict]:
    """Fincas de ejemplo (para los botones del frontend)."""
    return cargar_fincas()


NOMBRES_MUESTRA_CULTIVOS = {
    "maiz": "Maíz",
    "algodon": "Algodón",
    "sorgo": "Sorgo",
    "soja": "Soya",
    "trigo": "Trigo",
    "mani": "Maní",
    "avena_cobertura": "Avena de cobertura",
    "pasto_forraje": "Pasto forrajero",
}


def formatear_secuencia_cultivos(seq: list) -> str:
    parts = []
    for c in seq:
        val = c.value if hasattr(c, "value") else str(c)
        parts.append(NOMBRES_MUESTRA_CULTIVOS.get(val, val.replace("_", " ").title()))
    return " → ".join(parts)


@app.post("/recomendar", response_model=RespuestaRecomendacion, responses={404: {"description": "Finca desconocida"}})
async def recomendar(req: SolicitudRecomendacion) -> RespuestaRecomendacion:
    if req.lat is not None and req.lon is not None:
        try:
            response = recomendar_para_ubicacion(
                req.lat,
                req.lon,
                req.prioridad,
                req.cultivos_actuales,
            )
            cultivos_list = [c.value if hasattr(c, "value") else str(c) for c in req.cultivos_actuales]
            mejor_rot = next((r for r in response.rotaciones if r.id == response.id_mejor_rotacion), None)
            mejor_seq_formatted = (
                formatear_secuencia_cultivos(mejor_rot.secuencia)
                if mejor_rot and mejor_rot.secuencia
                else (mejor_rot.etiqueta if mejor_rot else "Rotación de cultivos óptima")
            )
            mejor_plan_dict = {
                "id": mejor_rot.id,
                "etiqueta": mejor_seq_formatted,
                "secuencia": [c.value if hasattr(c, "value") else str(c) for c in mejor_rot.secuencia],
                "puntajes": mejor_rot.puntajes.model_dump(),
                "beneficios": mejor_rot.beneficios,
            } if mejor_rot else None
            response.informe_agente = await ejecutar_flujo(
                req.lat, req.lon, req.prioridad.value, cultivos_list, mejor_plan=mejor_plan_dict
            )
            return response
        except (RequestException, OSError, ValueError) as error:
            logger.warning(
                "No se pudo construir una recomendación para las coordenadas %.4f, %.4f: %s",
                req.lat,
                req.lon,
                error,
            )
            raise HTTPException(
                status_code=503,
                detail=(
                    "Los datos climáticos basados en la ubicación no están disponibles temporalmente. "
                    "Inténtalo de nuevo más tarde o usa los resultados de demostración guardados."
                ),
            ) from error

    if req.id_finca and req.id_finca not in {f["id_finca"] for f in cargar_fincas()}:
        raise HTTPException(status_code=404, detail=f"Finca desconocida: {req.id_finca}")

    resp = cargar_simulacion()

    # Recalcula el total segun la prioridad pedida, para que el selector del frontend
    # cambie los resultados aunque los datos sean de prueba.
    w = PESOS_PRIORIDAD[req.prioridad]
    rotaciones = []
    for r in resp.rotaciones:
        s = r.puntajes
        total = round(s.clima * w["clima"] + s.suelo * w["suelo"] + s.mercado * w["mercado"], 1)
        if r.es_actual:
            baseline_matches = r.secuencia == req.cultivos_actuales
            baseline_puntajes = (
                s.model_copy(update={"total": total})
                if baseline_matches
                else s.model_copy(update={"clima": 0, "suelo": 0, "mercado": 0, "total": 0})
            )
            rotaciones.append(
                r.model_copy(
                    update={
                        "secuencia": req.cultivos_actuales,
                        "etiqueta": "Tus cultivos actuales" if req.cultivos_actuales else "Aún no hay cultivos sembrados",
                        "porque": (
                            "Esta es la línea base de ejemplo guardada para los cultivos que seleccionaste."
                            if baseline_matches
                            else "Tus cultivos seleccionados se muestran como línea base actual; este ejemplo no los puntúa."
                        ),
                        "faltantes": (
                            r.faltantes
                            if baseline_matches
                            else [*r.faltantes, "La línea base de cultivos seleccionados no es puntuada por los datos de ejemplo guardados."]
                        ),
                        "puntajes": baseline_puntajes,
                    }
                )
            )
        else:
            rotaciones.append(r.model_copy(update={"puntajes": s.model_copy(update={"total": total})}))

    mejor = max((r for r in rotaciones if not r.es_actual), key=lambda r: r.puntajes.total)
    return resp.model_copy(
        update={
            "id_finca": req.id_finca or "personalizado",
            "prioridad": req.prioridad,
            "rotaciones": rotaciones,
            "id_mejor_rotacion": mejor.id,
        }
    )

@app.get("/mercado", response_model=MetricasMercado)
def mercado(cultivos: str = "maiz,algodon,sorgo,soja,trigo,mani,avena_cobertura") -> MetricasMercado:
    try:
        ids = [IdCultivo(c.strip()) for c in cultivos.split(",")]
    except ValueError:
        raise HTTPException(status_code=422, detail="Cultivo desconocido")
    return obtener_metricas_mercado(ids)
