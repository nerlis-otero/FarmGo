import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.contracts import IdCultivo  # noqa: E402
from app.services import mercado_service  # noqa: E402
from app.services.mercado_service import obtener_metricas_mercado  # noqa: E402

NEW_CULTIVOS = [IdCultivo.soja, IdCultivo.trigo, IdCultivo.mani, IdCultivo.avena_cobertura]


def test_mercado_three_cultivos():
    m = obtener_metricas_mercado([IdCultivo.maiz, IdCultivo.algodon, IdCultivo.sorgo])
    assert m.cultivos[IdCultivo.maiz].precio == 4.6
    assert m.cultivos[IdCultivo.algodon].precio_unit == "$ / LB"
    assert m.cultivos[IdCultivo.sorgo].ingreso_por_acre > 0


def test_mercado_new_cultivos_have_completo_datos():
    m = obtener_metricas_mercado(NEW_CULTIVOS)
    for cultivo in NEW_CULTIVOS:
        info = m.cultivos[cultivo]
        assert info.precio is not None and info.typical_rendimiento is not None, cultivo
        assert info.ingreso_por_acre > 0, cultivo
        assert info.precio_tendencia in {"alza", "estable", "baja"}, cultivo


def test_mercado_new_cultivos_values_and_units():
    m = obtener_metricas_mercado(NEW_CULTIVOS)
    soy, trigo, mani, avena = (m.cultivos[c] for c in NEW_CULTIVOS)

    assert (soy.precio, soy.precio_unit, soy.rendimiento_unit) == (9.65, "$ / BU", "BU / ACRE")
    assert (trigo.precio, trigo.typical_rendimiento) == (4.84, 33.7)
    # Maní: precio en $/LB y rendimiento en LB/ACRE (NASS escribe "2,490" con coma)
    assert (mani.precio, mani.precio_unit, mani.rendimiento_unit) == (0.3, "$ / LB", "LB / ACRE")
    assert mani.typical_rendimiento == 2891.7
    assert mani.ingreso_por_acre == round(0.3 * 17350 / 6, 2)
    # Avena: NASS no publicó el precio 2025 -> se usa 2024
    assert avena.precio == 6.21


def test_oats_faltantes_explain_missing_2025_precio_and_grain_vs_cover():
    faltantes = obtener_metricas_mercado([IdCultivo.avena_cobertura]).faltantes
    assert any("avena_cobertura" in g and "2025" in g and "2024" in g for g in faltantes)
    assert any("cobertura" in g for g in faltantes)


def test_completo_cultivos_add_no_extra_faltantes():
    base = obtener_metricas_mercado([IdCultivo.maiz]).faltantes
    assert obtener_metricas_mercado([IdCultivo.soja, IdCultivo.trigo, IdCultivo.mani]).faltantes == base


def test_missing_cultivo_goes_to_faltantes():
    # pasto_forraje es el único cultivo del contrato sin archivos NASS
    m = obtener_metricas_mercado([IdCultivo.pasto_forraje])
    assert m.cultivos[IdCultivo.pasto_forraje].precio is None
    assert any("pasto_forraje" in g for g in m.faltantes)


def test_csv_respaldo_matches_pandas(monkeypatch):
    cultivos = [IdCultivo.maiz, IdCultivo.algodon, IdCultivo.sorgo, *NEW_CULTIVOS]
    with_pandas = obtener_metricas_mercado(cultivos)
    monkeypatch.setattr(mercado_service, "HAS_PANDAS", False)
    assert obtener_metricas_mercado(cultivos) == with_pandas
