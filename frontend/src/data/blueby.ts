import type { Recomendacion } from "@/types/recommendation";
import { nombreRotacion } from "@/data/labels";

export function resumenBlueby(rec: Recomendacion): string {
  const mejor = rec.rotaciones.find((rotacion) => rotacion.id === rec.id_mejor_rotacion);
  if (!mejor) return "Aún no hay un plan de cultivos disponible.";
  const name = nombreRotacion(mejor.secuencia);
  return `Mejor plan para tu objetivo: ${name}.`;
}
