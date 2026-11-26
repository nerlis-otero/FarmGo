# Frontend de FarmGo

Una interfaz en español para comparar rotaciones de cultivos en fincas de Texas. La aplicación usa el
endpoint del backend `POST /recomendar` y sigue el contrato real de recomendación. Una ubicación marcada
se envía a NASA POWER para obtener datos climáticos históricos; si ese servicio no está disponible, el
frontend usa la respuesta guardada de la demostración de Lubbock y la etiqueta como respaldo.

## Ejecutar en local

```bash
# Instalar las dependencias del backend desde la raíz del repositorio
python -m pip install -r backend/requirements.txt

# Terminal 1, desde la raíz del repositorio
python -m uvicorn app.main:app --reload --port 8000 --app-dir backend

# Terminal 2, desde frontend/
npm install
npm run dev
```

Abre [http://localhost:3000](http://localhost:3000), marca una ubicación y elige un objetivo. El backend
usa tres años de historial de NASA POWER para las coordenadas seleccionadas y recalcula las puntuaciones de
rotación según la prioridad elegida. La pregunta sobre cultivos carga sus opciones desde `data/crops.csv`. Si el agricultor
ya cultiva otros, esos identificadores se envían con la solicitud de recomendación y se usan como
referencia de cultivos actuales; la aplicación busca entonces un cultivo de una familia vegetal distinta
para rotar.

Las puntuaciones de suelo usan rasgos preliminares de rotación de cultivos, no mediciones del campo
seleccionado. Las puntuaciones de mercado usan datos de USDA NASS de todo Texas cuando están disponibles
y no incluyen costos de producción. Si NASA POWER no está disponible, la aplicación recurre
claramente a los ejemplos guardados de Lubbock. Los perfiles de cultivos siguen siendo preliminares,
por lo que los resultados no constituyen asesoramiento agronómico específico para una finca. El servidor
de Next.js actúa como proxy de las solicitudes a la API, así que el navegador no necesita acceso directo
al backend. Configura `FARMGO_API_URL` si el backend se ejecuta en otra dirección; el valor predeterminado
es `http://127.0.0.1:8000`.

## Validación

```bash
npm run lint
npm run build
```
