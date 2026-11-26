import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.contracts import (
    MetricasClima,
    IdCultivo,
    CultivoMercado,
    MetricasMercado,
    Prioridad,
    RotacionPuntuada,
)
from app.services.scoring_service import puntaje_rotaciones
from app.services.soil_service import obtener_metricas_rotacion_suelo


def _ejemplo_clima() -> MetricasClima:
    return MetricasClima(
        county_fips="48303",
        period_start_year=2021,
        period_end_year=2024,
        seasonal_lluvia_mm={"winter": 60.0, "spring": 140.0, "summer": 180.0, "fall": 90.0},
        mean_temp_c_by_mes=[6.2, 8.5, 13.1, 17.8, 22.4, 26.8, 28.5, 27.9, 23.5, 17.2, 11.0, 6.8],
        seco_meses=5,
    )


def _ejemplo_mercado() -> MetricasMercado:
    return MetricasMercado(
        cultivos={
            IdCultivo.maiz: CultivoMercado(precio=4.8, typical_rendimiento=130.0, ingreso_por_acre=624.0, precio_tendencia="estable"),
            IdCultivo.algodon: CultivoMercado(precio=0.72, typical_rendimiento=650.0, ingreso_por_acre=468.0, precio_tendencia="baja"),
            IdCultivo.sorgo: CultivoMercado(precio=9.2, typical_rendimiento=60.0, ingreso_por_acre=309.0, precio_tendencia="alza"),
            IdCultivo.soja: CultivoMercado(precio=11.5, typical_rendimiento=35.0, ingreso_por_acre=402.5, precio_tendencia="alza"),
            IdCultivo.trigo: CultivoMercado(precio=6.1, typical_rendimiento=38.0, ingreso_por_acre=231.8, precio_tendencia="estable"),
            IdCultivo.mani: CultivoMercado(precio=0.28, typical_rendimiento=3200.0, ingreso_por_acre=896.0, precio_tendencia="alza"),
            IdCultivo.avena_cobertura: CultivoMercado(),
            IdCultivo.pasto_forraje: CultivoMercado(),
        }
    )


def test_puntaje_rotaciones_returns_exactly_three():
    suelo = obtener_metricas_rotacion_suelo(33.5779, -101.8552)
    clima = _ejemplo_clima()
    mercado = _ejemplo_mercado()

    rotaciones = puntaje_rotaciones(Prioridad.agua_ahorro, clima, suelo, mercado)

    assert len(rotaciones) == 3
    for r in rotaciones:
        assert isinstance(r, RotacionPuntuada)
        assert len(r.secuencia) == 3
        assert 0.0 <= r.puntajes.total <= 100.0
        assert 0.0 <= r.puntajes.clima <= 100.0
        assert 0.0 <= r.puntajes.suelo <= 100.0
        assert 0.0 <= r.puntajes.mercado <= 100.0
        assert len(r.hechos) > 0

    # Primera debe ser la actual
    assert rotaciones[0].id == "actual"
    assert rotaciones[0].es_actual is True

    # Siguientes dos deben ser sugerencias
    assert rotaciones[1].id == "rot_01"
    assert rotaciones[1].es_actual is False
    assert rotaciones[2].id == "rot_02"
    assert rotaciones[2].es_actual is False


def test_prioridad_weights_change_ranking_and_puntajes():
    suelo = obtener_metricas_rotacion_suelo(33.5779, -101.8552)
    clima = _ejemplo_clima()
    mercado = _ejemplo_mercado()

    res_agua = puntaje_rotaciones(Prioridad.agua_ahorro, clima, suelo, mercado)
    res_ganancia = puntaje_rotaciones(Prioridad.ganancia, clima, suelo, mercado)

    # Los totales calculados cambian según los pesos de la prioridad
    agua_sug_total = res_agua[1].puntajes.total
    ganancia_sug_total = res_ganancia[1].puntajes.total
    assert agua_sug_total != ganancia_sug_total
