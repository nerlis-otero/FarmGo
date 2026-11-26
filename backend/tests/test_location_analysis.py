from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.contracts import IdCultivo, Prioridad  # noqa: E402
from app.location_analysis import recomendar_para_ubicacion  # noqa: E402


def weather(precipitation: float) -> dict:
    return {
        "period": "20230101-20251231",
        "medias_mensuales": {
            "T2M": {f"{mes:02}": 22.0 for mes in range(1, 13)},
            "PRECTOTCORR": {f"{mes:02}": precipitation for mes in range(1, 13)},
        },
    }


def test_marked_coordinates_change_clima_puntajes_and_are_reported():
    with patch("app.location_analysis.get_nasa_power", return_value=weather(0.1)) as nasa:
        seco = recomendar_para_ubicacion(33.5, -101.8, Prioridad.agua_ahorro, [IdCultivo.algodon])
    nasa.assert_called_once_with(33.5, -101.8)

    with patch("app.location_analysis.get_nasa_power", return_value=weather(3.0)):
        wet = recomendar_para_ubicacion(31.5, -97.1, Prioridad.agua_ahorro, [IdCultivo.algodon])

    assert seco.id_finca == wet.id_finca == "personalizado"
    assert seco.rotaciones[0].secuencia == [IdCultivo.algodon]
    assert seco.rotaciones[1].puntajes.clima != wet.rotaciones[1].puntajes.clima
    assert any("33.5000, -101.8000" in nota for nota in seco.notas_datos)
    assert len(seco.rotaciones) == 3


def test_nass_numbers_with_thousands_separator_are_parsed():
    # Maní: NASS publica "2,490" LB/ACRE; antes se descartaba y el puntaje usaba solo el precio.
    from app.location_analysis import _mercado_cultivo_puntaje, _number  # noqa: E402

    assert _number("2,490") == 2490.0
    assert _number(" (D)") is None  # dato no publicado
    puntaje, tendencia = _mercado_cultivo_puntaje(IdCultivo.mani)
    assert 0 <= puntaje <= 100 and tendencia in {"alza", "baja", "estable"}
    assert puntaje != 65.8  # 65.8 = puntaje con solo el precio (rendimiento ignorado)
