# FarmGo

> **Observaciones de la Tierra de NASA e inteligencia multiagente para rotaciones de cultivos y salud del suelo resilientes**
> Desarrollado para el **NASA Space Apps Challenge 2026** · Reto: *"Field Shift: Adaptando fincas con datos de NASA"*

---

## Resumen

Los agricultores de todo el mundo enfrentan temperaturas cambiantes, precipitaciones irregulares, calor extremo y una degradación creciente de la salud del suelo. Elegir la rotación de cultivos adecuada es fundamental para conservar el agua, restaurar nutrientes, interrumpir los ciclos de plagas y garantizar la resiliencia de la finca a largo plazo.

**FarmGo** es una plataforma de apoyo a decisiones diseñada para agricultores, agrónomos y servicios de extensión agrícola. Al combinar **observaciones de la Tierra de NASA**, **bases de datos de suelos del USDA**, **economía de mercado de NASS** y un **pipeline de debate multiagente con IA (impulsado por Groq)**, FarmGo evalúa escenarios de rotación plurianual adaptados a las prioridades del agricultor:

- **Ahorro de agua** — Optimiza cultivos resistentes a la sequía y reduce la demanda de riego estacional.
- **Salud del suelo** — Prioriza la fijación de nitrógeno por leguminosas, el aumento de materia orgánica y el control de la erosión.
- **Ganancia** — Equilibra cultivos de alto margen bruto con la gestión del riesgo de mercado.
- **Equilibrado** — Armoniza de forma integral la biología del suelo, los riesgos climáticos y la estabilidad de ingresos.

---

## Arquitectura del sistema

```
                   ┌────────────────────────────────────────────────────────┐
                   │            ENTRADA / INTERFAZ DEL AGRICULTOR           │
                   │   • Coordenadas marcadas (mapa)                        │
                   │   • Cultivos plantados actualmente                     │
                   │   • Prioridad (Agua / Suelo / Ganancia / Equilibrado)   │
                   └──────────────────────────┬─────────────────────────────┘
                                              │
                        ┌─────────────────────┴────────────────────┐
                        ▼                                          ▼
      ┌───────────────────────────────────┐      ┌───────────────────────────────────┐
      │  OBTENCIÓN DE DATOS NASA Y USDA   │      │   MOTOR DE PUNTUACIÓN DETERMINISTA│
      │  • NASA POWER (Sol/Temp/Lluvia)   │      │  • Puntuación agronómica multifactorial│
      │  • USDA SSURGO (API SDA de suelo) │      │  • Comparación de rotaciones de 3 temporadas│
      │  • USDA NASS (Rendimiento y precios)│     │  • Sistema de bonos y penalizaciones por regla│
      └─────────────────┬─────────────────┘      └─────────────────┬─────────────────┘
                        │                                          │
                        └─────────────────────┬────────────────────┘
                                              ▼
                  ┌────────────────────────────────────────────────────────┐
                  │      SISTEMA COLABORATIVO MULTIAGENTE CON GROQ        │
                  │                                                        │
                  │   Agente de clima (gpt-oss-20b)                        │
                  │      ↳ Evalúa estrés térmico, precipitación y riesgo   │
                  │        de sequía                                       │
                  │                                                        │
                  │   Agente de suelo y rotación (qwen3.8-27b)             │
                  │      ↳ Analiza profundidad radicular, fijación de      │
                  │        nitrógeno y textura                              │
                  │                                                        │
                  │   Agente de mercado (gpt-oss-20b)                      │
                  │      ↳ Proyecta precios de commodities, rendimientos   │
                  │        e ingresos                                      │
                  │                                                        │
                  │   Juez agronómico independiente (gpt-oss-120b)         │
                  │      ↳ Sintetiza los argumentos de los especialistas   │
                  │        en un veredicto                                 │
                  └───────────────────────────┬────────────────────────────┘
                                              ▼
                  ┌────────────────────────────────────────────────────────┐
                  │             SALIDA CENTRADA EN EL AGRICULTOR           │
                  │   • Mejor cultivo para sembrar y mejor cultivo para    │
                  │     vender                                             │
                  │   • Secuencia de rotación de cultivos recomendada de   │
                  │     3 temporadas                                       │
                  │   • Evidencia científica, beneficios y datos faltantes │
                  │   • Perfiles de cultivos verificados (USDA PLANTS y    │
                  │     AgriLife)                                          │
                  └────────────────────────────────────────────────────────┘
```

---

## Integración de datos científicos y de NASA

| Conjunto de datos / fuente | Parámetros y variables | Aplicación en FarmGo |
|---|---|---|
| **NASA POWER** *(Agroclimatología)* | `T2M`, `T2M_MAX`, `T2M_MIN`, `PRECTOTCORR`, `GWETROOT`, `ALLSKY_SFC_SW_DWN` | Tendencias de temperatura, eventos de calor extremo, precipitación estacional e indicadores de humedad del suelo en la zona radicular. |
| **USDA SSURGO SDA** *(Acceso a datos de suelo)* | Textura del suelo, clase de drenaje, pendiente %, materia orgánica %, factor de erodabilidad $K$ | Evalúa el riesgo de compactación, la capacidad de infiltración, la vulnerabilidad a la erosión y la capacidad de retención de nutrientes. |
| **Texas A&M AgriLife y USDA PLANTS** | Rasgos de cultivos verificados: tolerancia a la sequía, agua mínima/máxima (mm), profundidad radicular, fijación de nitrógeno | Envolventes fisiológicas validadas para algodón, sorgo, maíz, trigo, soja, maní y cultivos de cobertura. |
| **USDA NASS QuickStats** | Rendimientos históricos, precios regionales de commodities, tendencias de precios | Estimaciones de ingreso por acre y proyecciones de margen bruto bajo condiciones de mercado regionales. |

---

## Pipeline multiagente de IA

FarmGo va más allá de la puntuación estadística estática mediante un sistema autónomo de consulta multiagente:

1. **Agente especialista en clima:** Analiza las condiciones agroclimáticas usando observaciones satelitales de NASA POWER y penaliza los cultivos con alta demanda de agua durante meses de déficit previsto.
2. **Agente especialista en suelo y rotación:** Considera los cultivos actuales del agricultor, la reposición de materia orgánica y las secuencias de rotación leguminosa-cereal para romper los ciclos de plagas.
3. **Agente especialista en mercado:** Evalúa dinámicamente el ingreso bruto por acre y la volatilidad del mercado según la prioridad elegida por el agricultor.
4. **Juez agronómico independiente:** Media entre prioridades de especialistas en conflicto (por ejemplo, cultivos de alto ingreso que agotan el agua frente a cultivos de cobertura de bajo ingreso que restauran el suelo) para producir un veredicto consensuado y accionable.

---

## Stack tecnológico

- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind CSS, Leaflet (selector geoespacial interactivo), iconos de Lucide.
- **Backend:** FastAPI (Python 3.12+), Pydantic v2 (tipado estricto de contratos), Uvicorn.
- **Motor LLM:** API de Groq Cloud (`openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `openai/gpt-oss-120b`).
- **Pruebas:** Pytest (suite completa que cubre fórmulas de puntuación, contratos y seguridad del respaldo).

---

## Instalación y configuración local

### Requisitos previos
- Node.js 18+ y npm
- Python 3.11+
- Clave de API de Groq ([console.groq.com](https://console.groq.com))

### 1. Clonar el repositorio
```bash
git clone https://github.com/nerlis-otero/farmfuture-ai.git
cd farmfuture-ai
```

### 2. Configurar variables de entorno
Crea un archivo `.env` en el directorio raíz:
```env
GROQ_API_KEY=tu_clave_groq_aquí
```

### 3. Configuración del backend
```bash
# Crear y activar el entorno virtual
python -m venv venv

# Windows (PowerShell):
.\venv\Scripts\Activate.ps1
# Linux/macOS:
source venv/bin/activate

# Instalar dependencias
pip install -r backend/requirements.txt

# Ejecutar la suite de pruebas del backend
pytest backend/tests/test_soil.py backend/tests/test_scoring.py backend/tests/test_crops.py backend/tests/test_market.py backend/tests/test_contracts.py backend/tests/test_location_analysis.py -v

# Iniciar el servidor FastAPI (puerto 8000)
cd backend
python -m uvicorn app.main:app --reload --port 8000
```

### 4. Configuración del frontend
En una nueva terminal:
```bash
cd frontend
npm install
npm run dev
```
Abre **[http://localhost:3000](http://localhost:3000)** en tu navegador.

---

## Limitaciones y aviso de IA responsable

- **Herramienta de apoyo a decisiones:** FarmGo está diseñado como una herramienta de apoyo, **no** como un reemplazo del criterio del agricultor en el terreno, de análisis de laboratorio de suelos ni de la experiencia de los servicios locales de extensión agrícola.
- **Resolución de satélites y modelos:** Los productos satelitales (como los modelos de humedad del suelo en la zona radicular de NASA POWER) representan aproximaciones regionales (celdas de 0,5°) y pueden diferir de la microtopografía local.
- **Dinámica de mercado:** Los precios y rendimientos se basan en líneas de base estatales regionales de USDA NASS; los precios contractuales locales y los costos directos de insumos (fertilizante, semilla, diésel) deben verificarse localmente.

---

## Equipo y agradecimientos

**Equipo:**
- **Nerlis Otero**
- **Elian Daniel Perea Vanegas**
- **Josh Ortega**
- **Dayana Narváez**
- **Gabriel Gonzales**

*Universidad Tecnológica de Bolívar (UTB) — NASA Space Apps Challenge 2026*

**Agradecimientos especiales:**
- **NASA Earth Science Division** y el proyecto NASA POWER por las observaciones de la Tierra de acceso abierto.
- **USDA NRCS y USDA NASS** por los conjuntos de datos de suelos y agronómicos abiertos.
- **Texas A&M AgriLife Extension** por las guías de manejo de cultivos.
