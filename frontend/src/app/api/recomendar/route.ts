import { NextResponse } from "next/server";
import demostracionResponse from "../../../../../data/mocks/recommend_farm_1.json";
import fincasDatos from "../../../../../data/farms.json";
import {
  IDS_CULTIVOS,
  PRIORIDADES,
  PESOS_PRIORIDAD,
  type Prioridad,
  type SolicitudRecomendacion,
  type RespuestaRecomendacion,
} from "@/types/contracts";

const fincaIds = new Set(fincasDatos.fincas.map((finca) => finca.id_finca));

type RequestValidation =
  | { request: SolicitudRecomendacion }
  | { error: string; status: number };

function isPrioridad(value: unknown): value is Prioridad {
  return typeof value === "string" && PRIORIDADES.includes(value as Prioridad);
}

function validateRequest(value: unknown): RequestValidation {
  if (!value || typeof value !== "object") {
    return { error: "Envía una solicitud de recomendación válida.", status: 400 };
  }

  const body = value as Record<string, unknown>;
  if (!isPrioridad(body.prioridad)) {
    return { error: "Elige un objetivo agrícola válido.", status: 400 };
  }
  const actualCultivos = body.cultivos_actuales ?? [];
  if (
    !Array.isArray(actualCultivos) ||
    !actualCultivos.every(
      (cultivo) => typeof cultivo === "string" && IDS_CULTIVOS.includes(cultivo as (typeof IDS_CULTIVOS)[number]),
    )
  ) {
    return { error: "Elige cultivos del catálogo de cultivos de la finca.", status: 400 };
  }

  if (typeof body.id_finca === "string" && body.id_finca.length > 0) {
    if (!fincaIds.has(body.id_finca)) {
      return { error: "We couldn't find that ejemplo finca.", status: 404 };
    }
    return {
      request: {
        id_finca: body.id_finca,
        prioridad: body.prioridad,
        cultivos_actuales: actualCultivos,
      },
    };
  }

  if (
    typeof body.lat === "number" &&
    Number.isFinite(body.lat) &&
    body.lat >= -90 &&
    body.lat <= 90 &&
    typeof body.lon === "number" &&
    Number.isFinite(body.lon) &&
    body.lon >= -180 &&
    body.lon <= 180
  ) {
    return {
      request: {
        lat: body.lat,
        lon: body.lon,
        prioridad: body.prioridad,
        cultivos_actuales: actualCultivos,
      },
    };
  }

  return {
    error: "Envía un identificador de finca de ejemplo o una latitud y longitud válidas.",
    status: 400,
  };
}

function guardadoDemostracion(request: SolicitudRecomendacion, razon: string) {
  const response = structuredClone(demostracionResponse) as RespuestaRecomendacion;
  const prioridad = request.prioridad;
  const weights = PESOS_PRIORIDAD[prioridad];

  response.id_finca = request.id_finca ?? "personalizado";
  response.prioridad = prioridad;
  response.informe_agente = null;
  const actualRotacion = response.rotaciones.find((rotacion) => rotacion.es_actual);
  if (actualRotacion) {
    actualRotacion.secuencia = request.cultivos_actuales ?? [];
    actualRotacion.etiqueta = actualRotacion.secuencia.length
      ? "Tus cultivos actuales"
      : "Aún no hay cultivos sembrados";
    actualRotacion.puntajes = { clima: 0, suelo: 0, mercado: 0, total: 0 };
    actualRotacion.porque = actualRotacion.secuencia.length
      ? "Tus cultivos seleccionados se muestran como línea base actual; este ejemplo guardado no los puntúa."
      : "No se seleccionaron cultivos actuales, por lo que esta es una línea base vacía.";
    actualRotacion.faltantes = [
      ...actualRotacion.faltantes,
      "La línea base de cultivos actuales no es puntuada por los datos de ejemplo guardados.",
    ];
  }
  response.rotaciones = response.rotaciones.map((rotacion) => {
    if (rotacion.es_actual && rotacion.secuencia.length === 0) return rotacion;
    const { clima, suelo, mercado } = rotacion.puntajes;
    const weightedPuntaje =
      clima * weights.clima + suelo * weights.suelo + mercado * weights.mercado;
    const total = Number(weightedPuntaje.toFixed(1));
    return { ...rotacion, puntajes: { ...rotacion.puntajes, total } };
  }) as RespuestaRecomendacion["rotaciones"];
  response.id_mejor_rotacion = response.rotaciones
    .filter((rotacion) => !rotacion.es_actual)
    .reduce((mejor, rotacion) =>
    rotacion.puntajes.total > mejor.puntajes.total ? rotacion : mejor,
  ).id;
  response.notas_datos = [
    ...response.notas_datos,
    razon,
    "Los datos en vivo de clima, suelo, satélite y mercado local no están conectados para la ubicación seleccionada. Estos ejemplos guardados son de Lubbock.",
  ];

  return response;
}

export async function POST(request: Request) {
  let input: unknown;
  try {
    input = await request.json();
  } catch {
    return NextResponse.json({ detalle: "Envía una solicitud JSON válida." }, { status: 400 });
  }

  const validation = validateRequest(input);
  if ("error" in validation) {
    return NextResponse.json({ detalle: validation.error }, { status: validation.status });
  }
  const validatedRequest = validation.request;

  const backendUrl = (
    process.env.FARMGO_API_URL ??
    process.env.FARMFUTURE_API_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://127.0.0.1:8000"
  ).replace(/\/+$/, "");

  try {
    const upstream = await fetch(`${backendUrl}/recomendar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(validatedRequest),
      cache: "no-store",
    });

    if (!upstream.ok) {
      const body = await upstream.json().catch(() => ({}));
      if (upstream.status === 503 && validatedRequest.lat !== undefined) {
        const detalle =
          typeof body === "object" && body && "detail" in body && typeof body.detail === "string"
            ? body.detail
            : "Los datos climáticos basados en la ubicación no están disponibles temporalmente.";
        return NextResponse.json(
          guardadoDemostracion(
            validatedRequest,
            `${detalle} Se muestran en su lugar los resultados guardados de la demostración de Lubbock; no usan las coordenadas marcadas.`,
          ),
          { headers: { "x-farmgo-data-source": "demostracion-guardado", "x-farmfuture-data-source": "demostracion-guardado" } },
        );
      }
      return NextResponse.json(body, { status: upstream.status });
    }

    const recomendacion = (await upstream.json()) as RespuestaRecomendacion;
    return NextResponse.json(recomendacion, {
      headers: { "x-farmgo-data-source": "backend", "x-farmfuture-data-source": "backend" },
    });
  } catch (error) {
    if (!(error instanceof TypeError)) {
      return NextResponse.json(
        { detalle: "El servicio de recomendación devolvió una respuesta inesperada." },
        { status: 502 },
      );
    }

    return NextResponse.json(
      guardadoDemostracion(
        validatedRequest,
        "La API de recomendación no está disponible. Se muestran resultados guardados del ejemplo de Lubbock.",
      ),
      {
      headers: { "x-farmgo-data-source": "demostracion-guardado", "x-farmfuture-data-source": "demostracion-guardado" },
      },
    );
  }
}
