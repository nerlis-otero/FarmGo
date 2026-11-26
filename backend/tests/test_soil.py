import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.contracts import IdCultivo, MetricasRotacionSuelo
from app.services.soil_service import obtener_metricas_rotacion_suelo


def test_get_suelo_rotacion_metrics_finca_1():
    # Coordenadas de finca_1 (Lubbock)
    metrics = obtener_metricas_rotacion_suelo(33.5779, -101.8552)

    assert isinstance(metrics, MetricasRotacionSuelo)
    assert metrics.suelo.textura is not None
    assert metrics.suelo.drenaje_class is not None
    assert metrics.suelo.organico_materia_pct is not None
    assert metrics.suelo.erodabilidad_k is not None

    # Debe deducir una rotación actual de 3 cultivos válidos
    assert metrics.actual_rotacion is not None
    assert len(metrics.actual_rotacion) == 3
    for cultivo in metrics.actual_rotacion:
        assert isinstance(cultivo, IdCultivo)


def test_get_suelo_rotacion_metrics_custom_point():
    # Coordenadas arbitrarias dentro de Texas
    metrics = obtener_metricas_rotacion_suelo(30.2672, -97.7431)

    assert isinstance(metrics, MetricasRotacionSuelo)
    assert metrics.suelo.textura is not None
    assert len(metrics.actual_rotacion) == 3
