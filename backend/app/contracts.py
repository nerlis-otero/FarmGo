"""
FarmGo: contratos de datos (fuente de verdad en código).

Reglas:
- Todos los módulos reciben y devuelven EXACTAMENTE estos modelos.
- Si necesitas cambiar un campo, avisa al integrante 1 y actualiza este archivo,
  frontend/src/types/contracts.ts y docs/contracts.md en el mismo PR.
- Los datos que falten NO se inventan: se dejan en None y se anotan en `faltantes`.
"""
from __future__ import annotations

from enum import Enum
from typing import Literal, Optional, Protocol

from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Identificadores fijos
# ---------------------------------------------------------------------------
class IdCultivo(str, Enum):
    maiz = "maiz"
    algodon = "algodon"
    sorgo = "sorgo"
    soja = "soja"
    trigo = "trigo"
    mani = "mani"
    avena_cobertura = "avena_cobertura"
    pasto_forraje = "pasto_forraje"


class Prioridad(str, Enum):
    ganancia = "Ganancia"
    agua_ahorro = "Ahorro de agua"
    suelo_salud = "Salud del suelo"
    equilibrado = "Equilibrado"


# Pesos por prioridad (propuesta inicial; ajustar en la reunión de arranque).
# Cada fila debe sumar 1.0.
PESOS_PRIORIDAD: dict[Prioridad, dict[str, float]] = {
    Prioridad.ganancia:       {"clima": 0.25, "suelo": 0.15, "mercado": 0.60},
    # agua_ahorro: clima pesa 0.65 — sustentado por USDA-NRCS y FAO:
    # en regiones con < 500 mm/año la tolerancia hídrica debe primar
    # sobre la salud de suelo y el mercado en la selección de cultivos.
    Prioridad.agua_ahorro: {"clima": 0.65, "suelo": 0.20, "mercado": 0.15},
    Prioridad.suelo_salud:  {"clima": 0.20, "suelo": 0.60, "mercado": 0.20},
    Prioridad.equilibrado:     {"clima": 0.35, "suelo": 0.35, "mercado": 0.30},
}


# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------
class Finca(BaseModel):
    id_finca: str                       # finca_1, finca_2, finca_3 (o "personalizado")
    lat: float
    lon: float
    county_fips: str = Field(min_length=5, max_length=5)  # llave del clima


class SolicitudRecomendacion(BaseModel):
    """POST /recomendar. Se envía id_finca O (lat y lon)."""
    id_finca: Optional[str] = None
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lon: Optional[float] = Field(default=None, ge=-180, le=180)
    prioridad: Prioridad
    cultivos_actuales: list[IdCultivo] = Field(default_factory=list)

    @model_validator(mode="after")
    def _finca_or_point(self):
        if not self.id_finca and (self.lat is None or self.lon is None):
            raise ValueError("Envía id_finca o lat y lon")
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Envía lat y lon juntos")
        return self


# ---------------------------------------------------------------------------
# Salidas de los módulos de datos
# ---------------------------------------------------------------------------
class MetricasClima(BaseModel):
    """Módulo del integrante 2. Fuentes: NASA POWER + NDVI de MODIS."""
    county_fips: str
    period_start_year: int
    period_end_year: int
    seasonal_lluvia_mm: dict[Literal["winter", "spring", "summer", "fall"], float]
    mean_temp_c_by_mes: list[float] = Field(min_length=12, max_length=12)
    seco_meses: int = Field(ge=0, le=12)
    # Humedad del suelo de POWER: MODELADA, no observada por satélite.
    suelo_humedad_modeled_by_mes: Optional[list[float]] = Field(default=None, min_length=12, max_length=12)
    ndvi_monthly: Optional[list[Optional[float]]] = Field(default=None, min_length=12, max_length=12)
    bare_campo_meses: list[int] = Field(default_factory=list)  # meses 1-12 con NDVI bajo
    faltantes: list[str] = Field(default_factory=list)


class MetricasSuelo(BaseModel):
    """Fuente: SSURGO (Suelo Datos Access)."""
    textura: Optional[str] = None
    drenaje_class: Optional[str] = None
    organico_materia_pct: Optional[float] = None
    pendiente_pct: Optional[float] = None
    erodabilidad_k: Optional[float] = None


class CultivoHistorialItem(BaseModel):
    year: int
    id_cultivo: Optional[IdCultivo] = None   # None si el cultivo no está en nuestra lista
    cdl_name: str                      # nombre original de CropScape


class MetricasRotacionSuelo(BaseModel):
    """Módulo del integrante 3. Fuentes: SSURGO + CropScape."""
    suelo: MetricasSuelo
    historial_cultivos: list[CultivoHistorialItem] = Field(default_factory=list)
    actual_rotacion: Optional[list[IdCultivo]] = None  # deducida del historial
    faltantes: list[str] = Field(default_factory=list)


class CultivoMercado(BaseModel):
    precio: Optional[float] = None
    precio_unit: Optional[str] = None          # ej. "USD/bushel"
    typical_rendimiento: Optional[float] = None
    rendimiento_unit: Optional[str] = None          # ej. "bushels/acre"
    precio_tendencia: Optional[Literal["alza", "estable", "baja"]] = None
    ingreso_por_acre: Optional[float] = None  # USD/acre, ingreso bruto estimado


class MetricasMercado(BaseModel):
    """Módulo del integrante 4. Fuente: USDA NASS QuickStats."""
    cultivos: dict[IdCultivo, CultivoMercado]
    faltantes: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Motor de puntuación (código, integrante 3) y modelo de lenguaje (integrante 1)
# ---------------------------------------------------------------------------
class PuntajesDimension(BaseModel):
    clima: float = Field(ge=0, le=100)
    suelo: float = Field(ge=0, le=100)
    mercado: float = Field(ge=0, le=100)
    total: float = Field(ge=0, le=100)  # suma ponderada según PESOS_PRIORIDAD


class RotacionPuntuada(BaseModel):
    """Salida del motor de puntuación. El modelo de lenguaje NO calcula esto."""
    id: str                            # "actual", "rot_01", "rot_02"...
    etiqueta: str
    secuencia: list[IdCultivo] = Field(min_length=1)  # 3 temporadas
    es_actual: bool
    puntajes: PuntajesDimension
    reglas_aplicadas: list[str] = Field(default_factory=list)  # ej. "legume_after_cereal"
    hechos: list[str] = Field(default_factory=list)          # hechos con cifras, citables


class ExplicacionRotacionLLM(BaseModel):
    """Lo único que devuelve el modelo de lenguaje, por rotación."""
    rotacion_id: str
    porque: str
    evidencia: list[str]
    beneficios: list[str]
    faltantes: list[str]
    riesgos: list[str]


class SalidaLLM(BaseModel):
    explanations: list[ExplicacionRotacionLLM]


# ---------------------------------------------------------------------------
# Salida final de POST /recomendar
# ---------------------------------------------------------------------------
class ResultadoRotacion(BaseModel):
    id: str
    etiqueta: str
    secuencia: list[IdCultivo]
    es_actual: bool
    puntajes: PuntajesDimension
    porque: str
    evidencia: list[str]
    beneficios: list[str]
    faltantes: list[str]
    riesgos: list[str]


class ResumenAnalisisAgente(BaseModel):
    status: Literal["completo", "no_disponible"]
    puntaje: Optional[float] = Field(default=None, ge=0, le=100)
    recomendacion: Optional[str] = None
    alternatives: list[str] = Field(default_factory=list)
    razones: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ResumenDiscusionAgente(BaseModel):
    agreements: list[str] = Field(default_factory=list)
    disagreements: list[str] = Field(default_factory=list)
    position: Optional[str] = None
    error: Optional[str] = None


class VeredictoAgricultor(BaseModel):
    mejor_cultivo_para_sembrar: Optional[str] = None
    mejor_cultivo_para_vender: Optional[str] = None
    rotacion_recomendada: Optional[str] = None
    mejor_cultivo_general: Optional[str] = None
    razonamiento: str
    confianza: Literal["bajo", "medio", "alto"]
    cosas_a_considerar: list[str] = Field(default_factory=list)
    faltantes: list[str] = Field(default_factory=list)
    juez_usado: bool


class InformeMultiAgente(BaseModel):
    clima: ResumenAnalisisAgente
    suelo: ResumenAnalisisAgente
    mercado: ResumenAnalisisAgente
    discusion: dict[str, ResumenDiscusionAgente]
    veredicto: VeredictoAgricultor


class RespuestaRecomendacion(BaseModel):
    id_finca: str
    prioridad: Prioridad
    id_mejor_rotacion: str
    rotaciones: list[ResultadoRotacion] = Field(min_length=3, max_length=3)
    notas_datos: list[str] = Field(default_factory=list)  # ej. "Humedad del suelo modelada"
    disclaimer: str
    informe_agente: Optional[InformeMultiAgente] = None


# ---------------------------------------------------------------------------
# Firmas de funciones (cada módulo implementa la suya)
# ---------------------------------------------------------------------------
class ModuloClima(Protocol):          # integrante 2
    def obtener_metricas_clima(self, lat: float, lon: float, county_fips: str) -> MetricasClima: ...


class ModuloRotacionSuelo(Protocol):     # integrante 3
    def obtener_metricas_rotacion_suelo(self, lat: float, lon: float) -> MetricasRotacionSuelo: ...


class ModuloMercado(Protocol):           # integrante 4
    def obtener_metricas_mercado(self, cultivo_ids: list[IdCultivo]) -> MetricasMercado: ...


class MotorPuntuacion(Protocol):          # integrante 3
    def puntaje_rotaciones(
        self,
        prioridad: Prioridad,
        clima: MetricasClima,
        suelo: MetricasRotacionSuelo,
        mercado: MetricasMercado,
    ) -> list[RotacionPuntuada]: ...      # siempre 3: la actual + 2 sugeridas


class Explicador(Protocol):              # integrante 1
    def explain_rotaciones(
        self, prioridad: Prioridad, rotaciones: list[RotacionPuntuada]
    ) -> SalidaLLM: ...
