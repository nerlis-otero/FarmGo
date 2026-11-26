"use client";

import { useEffect, useState } from "react";
import {
  IDS_CULTIVOS,
  type IdCultivo,
  type Prioridad,
  type SolicitudRecomendacion,
  type RespuestaRecomendacion,
} from "@/types/contracts";

type State = {
  requestKey: string;
  recomendacion: RespuestaRecomendacion | null;
  fuente: "backend" | "demostracion-guardado" | null;
  error: string | null;
  loading: boolean;
};

export function useRecomendacion(
  fincaId: string,
  prioridad: Prioridad,
  lat: number | null,
  lon: number | null,
  actualCultivos: IdCultivo[] = [],
) {
  const [attempt, setAttempt] = useState(0);
  const actualCultivosKey = actualCultivos.join(",");
  const requestKey = JSON.stringify([fincaId, prioridad, lat, lon, actualCultivosKey, attempt]);
  const invalidUbicacion =
    fincaId === "personalizado" &&
    (lat === null || lon === null || !Number.isFinite(lat) || !Number.isFinite(lon));
  const [state, setState] = useState<State>({
    requestKey: "",
    recomendacion: null,
    fuente: null,
    error: null,
    loading: true,
  });

  useEffect(() => {
    const controller = new AbortController();
    if (invalidUbicacion) return () => controller.abort();

    async function loadRecomendacion() {
      let request: SolicitudRecomendacion;
      const selectedCultivoIds = actualCultivosKey
        .split(",")
        .filter((cultivo): cultivo is IdCultivo => IDS_CULTIVOS.includes(cultivo as IdCultivo));
      if (fincaId === "personalizado") {
        if (lat === null || lon === null) return;
        request = { lat, lon, prioridad, cultivos_actuales: selectedCultivoIds };
      } else {
        request = { id_finca: fincaId || "finca_1", prioridad, cultivos_actuales: selectedCultivoIds };
      }

      try {
        const response = await fetch("/api/recomendar", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request),
          signal: controller.signal,
        });
        if (!response.ok) {
          setState({
            requestKey,
            recomendacion: null,
            fuente: null,
            error: `El servicio de recomendación devolvió un error (${response.status}).`,
            loading: false,
          });
          return;
        }
        const recomendacion = (await response.json()) as RespuestaRecomendacion;
        const fuente =
          response.headers.get("x-farmgo-data-source") ??
          response.headers.get("x-farmfuture-data-source");
        setState({
          requestKey,
          recomendacion,
          fuente: fuente === "demostracion-guardado" ? "demostracion-guardado" : "backend",
          error: null,
          loading: false,
        });
      } catch {
        if (controller.signal.aborted) return;
        setState({
          requestKey,
          recomendacion: null,
          fuente: null,
          error: "No pudimos cargar los planes de cultivos. Revisa el servicio e inténtalo de nuevo.",
          loading: false,
        });
      }
    }

    void loadRecomendacion();
    return () => controller.abort();
  }, [fincaId, prioridad, lat, lon, actualCultivosKey, invalidUbicacion, requestKey]);

  const hasActualResult = state.requestKey === requestKey;
  return {
    recomendacion: hasActualResult ? state.recomendacion : null,
    fuente: hasActualResult ? state.fuente : null,
    error: invalidUbicacion
      ? "Falta la ubicación de la finca. Vuelve al mapa y márcala de nuevo."
      : hasActualResult
        ? state.error
        : null,
    loading: !invalidUbicacion && (!hasActualResult || state.loading),
    retry: () => setAttempt((value) => value + 1),
  };
}
