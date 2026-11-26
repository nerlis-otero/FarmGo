try:
    from dotenv import find_dotenv, load_dotenv
    load_dotenv(find_dotenv(usecwd=True))
except ImportError:
    pass

from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from orchestrator.pipeline import ejecutar_flujo
from chatbot import router as chat_router

app = FastAPI(title="Cambio de campo - Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # frontend en desarrollo
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat_router)


class SolicitudRecomendacion(BaseModel):
    lat: float
    lon: float
    prioridad: Literal["ganancia", "agua_ahorro", "suelo_salud", "equilibrado"] = "equilibrado"


@app.get("/salud")
def salud():
    return {"status": "regular"}


@app.post("/recomendar")
async def recomendar_endpoint(req: SolicitudRecomendacion):
    try:
        return await ejecutar_flujo(req.lat, req.lon, req.prioridad)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))