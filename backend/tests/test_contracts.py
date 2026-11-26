"""Verifica que los mocks cumplen el contrato. Correr: pytest backend/tests"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "app"))

from contracts import PESOS_PRIORIDAD, SolicitudRecomendacion, RespuestaRecomendacion  # noqa: E402


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_weights_sum_to_one():
    for prioridad, w in PESOS_PRIORIDAD.items():
        assert abs(sum(w.values()) - 1.0) < 1e-9, prioridad


def test_mock_response_is_valid():
    resp = RespuestaRecomendacion(**load("data/mocks/recommend_farm_1.json"))
    assert len(resp.rotaciones) == 3
    assert sum(r.es_actual for r in resp.rotaciones) == 1
    assert resp.id_mejor_rotacion in {r.id for r in resp.rotaciones}


def test_mock_totals_match_weights():
    resp = RespuestaRecomendacion(**load("data/mocks/recommend_farm_1.json"))
    w = PESOS_PRIORIDAD[resp.prioridad]
    for r in resp.rotaciones:
        expected = r.puntajes.clima * w["clima"] + r.puntajes.suelo * w["suelo"] + r.puntajes.mercado * w["mercado"]
        assert abs(r.puntajes.total - expected) <= 0.15, r.id


def test_mock_request_is_valid():
    SolicitudRecomendacion(**load("data/mocks/recommend_request.json"))


def test_request_needs_finca_or_point():
    with pytest.raises(ValueError):
        SolicitudRecomendacion(prioridad="Equilibrado")
