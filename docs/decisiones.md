# Registro de Decisiones de FarmGo

Este documento registra los acuerdos técnicos y decisiones de diseño tomadas por el equipo para mantener sincronía sin colisiones.

---

### [2026-11-14] Conexión Integral del Pipeline Backend (/recomendar)
* **Responsable:** Integrante 3 (en apoyo a la integración completa del backend).
* **Decisiones adoptadas:**
  1. **Servicio de Clima (`clima_service.py`):**
     * Conecta con la extracción de NASA POWER de `agents/climate/tools.py` para devolver `MetricasClima`.
     * Incluye datos históricos de referencia de NASA POWER para las 3 fincas fijas y Texas en caso de que la API de NASA esté lenta o sin conexión.
  2. **Servicio de Suelo y CropScape (`suelo_service.py`):**
     * Integra SSURGO (Acceso a Datos de Suelo (SDA) del USDA) y el historial CDL de CropScape con respaldo local para `finca_1`, `finca_2`, `finca_3`.
  3. **Servicio de Mercado (`mercado_service.py`):**
     * Se añadió compatibilidad estándar (respaldo automático a `csv.DictReader` si `pandas` no está instalado en el entorno de ejecución) para garantizar que los tests y la API nunca fallen.
     * Cultivos con datos NASS (Texas, 2020-2025): `maiz`, `algodon`, `sorgo`, `soja`, `trigo`, `mani` y `avena_cobertura`. Solo `pasto_forraje` queda sin datos de mercado.
     * Los CSV crudos `datasets/nass_<cultivo>_tx_{precio,rendimiento}.csv` se depuran a `nass_precio_texas_limpio.csv` y `nass_rendimiento_texas_limpio.csv` con la regla: nivel STATE, fuente SURVEY, periodo ANNUAL (`MARKETING YEAR` para precio, `YEAR` para rendimiento), todas las prácticas, 2020-2025. Trigo usa la serie "todas las clases"; los valores `(D)` (no publicado) se descartan.
     * `avena_cobertura` usa precio y rendimiento de avena para grano (no mide su valor como cobertura) y su precio 2025 no está publicado, así que se usa 2024; ambos casos salen en `faltantes`. Se excluye del Mercado Agente porque no es un cultivo para vender.
  4. **Motor de Puntuación (`scoring_service.py`):**
     * Implementa las 6 reglas agronómicas de `docs/reglas_suelo.md` y pondera según `PESOS_PRIORIDAD[prioridad]`.
     * Retorna siempre exactamente 3 rotaciones evaluadas (`actual`, `rot_01`, `rot_02`).
  5. **Servicio de Explicaciones LLM (`llm_service.py`):**
     * Genera `ResultadoRotacion` completo con `porque`, `evidencia`, `beneficios`, `faltantes` y `riesgos`.
     * Extrae hechos numéricos de los `hechos` y reglas aplicadas sin inventar datos (Regla de oro de la NASA).
     * Soporta Groq API cuando `GROQ_API_KEY` está configurado.
  6. **Endpoint Principal (`main.py` -> `POST /recomendar`):**
     * Reemplazó los mocks estáticos por la llamada end-to-end real a los 4 módulos, manteniendo un mecanismo de respaldo ante contingencias.
