import asyncio
from pathlib import Path
import sys
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from orchestrator.pipeline import ejecutar_flujo  # noqa: E402


def test_pipeline_returns_agente_analisis_discusion_and_final_veredicto():
    clima = {"cultivosCandidatos": ["Sorgo"], "puntajeClima": 82, "razones": ["Veranos secos"]}
    suelo = {
        "rotacionRecomendada": "Sorgo → Soja",
        "puntajeSuelo": 76,
        "razones": ["Incluye una leguminosa"],
    }
    mercado = {"mejorCultivoMercado": "Algodón", "puntajeMercado": 68, "razones": ["Datos de todo Texas"]}
    discusion = {
        name: {
            "agrees_with": ["Revisar las necesidades de agua"],
            "disagreements": [],
            "final_position": "El sorgo es una opción razonable.",
        }
        for name in ("clima", "suelo", "mercado")
    }
    judge = {
        "mejorCultivoParaSembrar": "Sorgo",
        "mejorCultivoParaVender": "Algodón",
        "rotacionRecomendada": "Sorgo → Soja",
        "mejorCultivoGeneral": "Sorgo",
        "razonamiento": "El sorgo se ajusta a los resultados climáticos. Revisa el suelo local antes de sembrar.",
        "confianza": "medio",
        "cosasAConsiderar": ["Confirma las condiciones locales del suelo."],
        "faltantes": [],
    }

    with (
        patch("agents.climate.agente.run", return_value=clima),
        patch("agents.soil.agente.run", return_value=suelo),
        patch("agents.market.agente.run", return_value=mercado),
        patch("orchestrator.pipeline.discuss", new_callable=AsyncMock, return_value=discusion),
        patch("orchestrator.pipeline.judge", return_value=judge),
    ):
        informe = asyncio.run(ejecutar_flujo(33.543, -101.843, "Ahorro de agua"))

    assert informe.clima.recomendacion == "Sorgo"
    assert informe.suelo.puntaje == 76
    assert informe.mercado.recomendacion == "Algodón"
    assert informe.discusion["clima"].position == "El sorgo es una opción razonable."
    assert informe.veredicto.mejor_cultivo_para_sembrar == "Sorgo"
    assert informe.veredicto.cosas_a_considerar == ["Confirma las condiciones locales del suelo."]
    assert informe.veredicto.juez_usado is True


def test_pipeline_marks_respaldo_veredicto_bajo_confianza():
    clima = {"cultivosCandidatos": ["Sorgo"], "puntajeClima": 82, "razones": []}
    suelo = {"rotacionRecomendada": "Sorgo → Soja", "puntajeSuelo": 76, "razones": []}
    mercado = {"mejorCultivoMercado": "Algodón", "puntajeMercado": 68, "razones": []}

    with (
        patch("agents.climate.agente.run", return_value=clima),
        patch("agents.soil.agente.run", return_value=suelo),
        patch("agents.market.agente.run", return_value=mercado),
        patch("orchestrator.pipeline.discuss", new_callable=AsyncMock, return_value={}),
        patch("orchestrator.pipeline.judge", side_effect=RuntimeError("juez no disponible")),
    ):
        informe = asyncio.run(ejecutar_flujo(33.5, -101.8, "Equilibrado"))

    assert informe.veredicto.juez_usado is False
    assert informe.veredicto.confianza == "bajo"
    assert "El juez final no pudo completar su revisión." in informe.veredicto.faltantes
