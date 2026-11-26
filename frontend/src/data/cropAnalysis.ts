import type { IdCultivo, RespuestaRecomendacion, ResultadoRotacion } from "@/types/contracts";
import type { CultivoOption } from "@/types/crops";

export interface CultivoSuggestion {
  cultivo: CultivoOption | null;
  rotacion: ResultadoRotacion;
  razon: "all-example-crops-already-grown" | "no-different-family-option" | null;
}

function rotacionesSugeridas(recomendacion: RespuestaRecomendacion) {
  return recomendacion.rotaciones
    .filter((rotacion) => !rotacion.es_actual)
    .sort((first, second) => second.puntajes.total - first.puntajes.total);
}

export function analizarEleccionCultivo(
  recomendacion: RespuestaRecomendacion,
  catalogoCultivos: CultivoOption[],
  tieneCultivosActuales: boolean,
  actualCultivos: IdCultivo[],
): CultivoSuggestion {
  const rotaciones = rotacionesSugeridas(recomendacion);
  const mejorRotacion = rotaciones[0] ?? recomendacion.rotaciones[0];

  if (!tieneCultivosActuales) {
    const cultivo = mejorRotacion.secuencia[0];
    return {
      cultivo: catalogoCultivos.find((option) => option.id_cultivo === cultivo) ?? null,
      rotacion: mejorRotacion,
      razon: null,
    };
  }

  const familiasActuales = new Set(
    actualCultivos
      .map((cultivoId) => catalogoCultivos.find((option) => option.id_cultivo === cultivoId)?.family)
      .filter((family): family is string => family !== undefined),
  );
  const nuevosCultivos = rotaciones.flatMap((rotacion) =>
    rotacion.secuencia
      .filter((cultivoId) => !actualCultivos.includes(cultivoId))
      .map((cultivoId) => ({
        cultivo: catalogoCultivos.find((option) => option.id_cultivo === cultivoId),
        rotacion,
      }))
      .filter((suggestion) => suggestion.cultivo !== undefined),
  );

  const opcionFamiliaDiferente = nuevosCultivos.find(
    ({ cultivo }) => cultivo && !familiasActuales.has(cultivo.family),
  );
  if (opcionFamiliaDiferente?.cultivo) {
    return {
      cultivo: opcionFamiliaDiferente.cultivo,
      rotacion: opcionFamiliaDiferente.rotacion,
      razon: null,
    };
  }

  if (nuevosCultivos.length === 0) {
    return { cultivo: null, rotacion: mejorRotacion, razon: "all-example-crops-already-grown" };
  }

  return {
    cultivo: null,
    rotacion: nuevosCultivos[0].rotacion,
    razon: "no-different-family-option",
  };
}
