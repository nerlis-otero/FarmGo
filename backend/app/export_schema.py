"""Genera los JSON Schema a partir de contracts.py.

Uso (desde la raíz del repo):
    python backend/app/export_schema.py
"""
import json
from pathlib import Path

from contracts import (
    MetricasClima, SalidaLLM, MetricasMercado, SolicitudRecomendacion,
    RespuestaRecomendacion, RotacionPuntuada, MetricasRotacionSuelo,
)

OUT = Path(__file__).resolve().parents[2] / "docs" / "schemas"
OUT.mkdir(parents=True, exist_ok=True)

MODELS = {
    "recomendar_request": SolicitudRecomendacion,
    "recomendar_response": RespuestaRecomendacion,
    "clima_metrics": MetricasClima,
    "suelo_rotacion_metrics": MetricasRotacionSuelo,
    "mercado_metrics": MetricasMercado,
    "scored_rotacion": RotacionPuntuada,
    "llm_output": SalidaLLM,
}

for name, model in MODELS.items():
    (OUT / f"{name}.schema.json").write_text(
        json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("escrito", OUT / f"{name}.schema.json")
