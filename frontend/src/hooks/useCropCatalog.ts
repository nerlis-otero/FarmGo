"use client";

import { useCallback, useEffect, useState } from "react";
import type { CultivoOption } from "@/types/crops";

type State = {
  cultivos: CultivoOption[];
  error: string | null;
  loading: boolean;
};

export function useCatalogoCultivos() {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<State>({
    cultivos: [],
    error: null,
    loading: true,
  });

  useEffect(() => {
    const controller = new AbortController();

    async function loadCultivos() {
      try {
        const response = await fetch("/api/cultivos", { signal: controller.signal });
        if (!response.ok) {
          throw new Error(`El catálogo de cultivos devolvió un error (${response.status}).`);
        }
        const cultivos = (await response.json()) as CultivoOption[];
        setState({ cultivos, error: null, loading: false });
      } catch (error) {
        if (controller.signal.aborted) return;
        setState({
          cultivos: [],
          error:
            error instanceof Error
              ? error.message
              : "No se pudo cargar el catálogo de cultivos.",
          loading: false,
        });
      }
    }

    void loadCultivos();
    return () => controller.abort();
  }, [attempt]);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);
  return { ...state, retry };
}
