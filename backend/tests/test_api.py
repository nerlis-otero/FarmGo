"""Prueba el API con mocks. Correr desde la raiz del repo: python -m pytest backend/tests"""
import sys
import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.contracts import (  # noqa: E402
    ResumenAnalisisAgente,
    VeredictoAgricultor,
    InformeMultiAgente,
    RespuestaRecomendacion,
)
from app.main import app  # noqa: E402

client = TestClient(app)


def cargar_simulacion():
    return json.loads((ROOT / "data" / "mocks" / "recommend_farm_1.json").read_text())


def test_salud():
    r = client.get("/salud")
    assert r.status_code == 200
    assert r.json() == {"status": "regular"}


def test_fincas():
    r = client.get("/fincas")
    assert r.status_code == 200
    assert {f["id_finca"] for f in r.json()} == {"finca_1", "finca_2", "finca_3"}


def test_recomendar_returns_three_rotaciones():
    r = client.post("/recomendar", json={"id_finca": "finca_1", "prioridad": "Ahorro de agua"})
    assert r.status_code == 200
    datos = r.json()
    assert len(datos["rotaciones"]) == 3
    assert sum(x["es_actual"] for x in datos["rotaciones"]) == 1
    assert datos["id_mejor_rotacion"] in {x["id"] for x in datos["rotaciones"]}
    actual = next(rotacion for rotacion in datos["rotaciones"] if rotacion["es_actual"])
    assert actual["secuencia"] == []
    assert actual["puntajes"]["total"] == 0
    assert datos["id_mejor_rotacion"] != actual["id"]


def test_actual_cultivos_update_ejemplo_baseline_without_claiming_a_puntaje():
    response = client.post(
        "/recomendar",
        json={"id_finca": "finca_1", "prioridad": "Equilibrado", "cultivos_actuales": ["algodon"]},
    )
    assert response.status_code == 200
    actual = next(rotacion for rotacion in response.json()["rotaciones"] if rotacion["es_actual"])
    assert actual["secuencia"] == ["algodon"]
    assert actual["puntajes"]["total"] == 0
    assert "no los puntúa" in actual["porque"]


def test_prioridad_changes_totals():
    a = client.post("/recomendar", json={"id_finca": "finca_1", "prioridad": "Ganancia"}).json()
    b = client.post("/recomendar", json={"id_finca": "finca_1", "prioridad": "Salud del suelo"}).json()
    assert a["prioridad"] == "Ganancia" and b["prioridad"] == "Salud del suelo"
    assert [x["puntajes"]["total"] for x in a["rotaciones"]] != [x["puntajes"]["total"] for x in b["rotaciones"]]


def test_recomendar_with_point():
    informe_agente = InformeMultiAgente(
        clima=ResumenAnalisisAgente(status="completo", puntaje=80, recomendacion="Sorgo"),
        suelo=ResumenAnalisisAgente(status="completo", puntaje=75, recomendacion="Sorgo → Soja"),
        mercado=ResumenAnalisisAgente(status="completo", puntaje=65, recomendacion="Algodon"),
        discusion={},
        veredicto=VeredictoAgricultor(
            mejor_cultivo_para_sembrar="Sorgo",
            mejor_cultivo_para_vender="Algodon",
            rotacion_recomendada="Sorgo → Soja",
            razonamiento="El sorgo se ajusta a los resultados climáticos. Revisa las condiciones locales del suelo antes de sembrar.",
            confianza="medio",
            cosas_a_considerar=["Confirma las condiciones locales del suelo."],
            faltantes=[],
            juez_usado=True,
        ),
    )
    with patch(
        "app.main.recomendar_para_ubicacion",
        return_value=RespuestaRecomendacion(**cargar_simulacion()),
    ) as recomendar_ubicacion:
        with patch("app.main.ejecutar_flujo", new_callable=AsyncMock, return_value=informe_agente):
            r = client.post(
                "/recomendar",
                json={
                    "lat": 33.5,
                    "lon": -101.8,
                    "prioridad": "Equilibrado",
                    "cultivos_actuales": ["algodon"],
                },
            )
    assert r.status_code == 200
    recomendar_ubicacion.assert_called_once()
    assert recomendar_ubicacion.call_args.args == (
        33.5,
        -101.8,
        "Equilibrado",
        ["algodon"],
    )
    assert r.json()["informe_agente"]["veredicto"]["mejor_cultivo_para_sembrar"] == "Sorgo"
    assert r.json()["informe_agente"]["veredicto"]["cosas_a_considerar"] == [
        "Confirma las condiciones locales del suelo."
    ]


def test_ubicacion_datos_failure_returns_service_no_disponible():
    with patch("app.main.recomendar_para_ubicacion", side_effect=ValueError("NASA no está disponible")):
        r = client.post("/recomendar", json={"lat": 33.5, "lon": -101.8, "prioridad": "Equilibrado"})
    assert r.status_code == 503
    assert "datos climáticos basados en la ubicación" in r.json()["detail"]


def test_unknown_finca_is_404():
    r = client.post("/recomendar", json={"id_finca": "finca_99", "prioridad": "Equilibrado"})
    assert r.status_code == 404


def test_missing_finca_and_point_is_422():
    r = client.post("/recomendar", json={"prioridad": "Equilibrado"})
    assert r.status_code == 422

def test_mercado_default_returns_all_cultivos_with_datos():
    r = client.get("/mercado")
    assert r.status_code == 200
    body = r.json()
    assert set(body["cultivos"]) == {
        "maiz", "algodon", "sorgo", "soja", "trigo", "mani", "avena_cobertura"
    }
    assert all(c["ingreso_por_acre"] > 0 for c in body["cultivos"].values())
