import type { IdCultivo, Prioridad } from "@/types/recommendation";

export const NOMBRES_CULTIVOS: Record<string, string> = {
  maiz: "Maíz",
  algodon: "Algodón",
  sorgo: "Sorgo",
  soja: "Soya",
  trigo: "Trigo",
  mani: "Maní",
  avena_cobertura: "Avena de cobertura",
  pasto_forraje: "Pasto forrajero",
};

export function nombreRotacion(cultivos: IdCultivo[]): string {
  return cultivos.map((c) => NOMBRES_CULTIVOS[c] ?? c).join(" → ");
}

export const PRIORIDADES: { id: Prioridad; etiqueta: string; hint: string }[] = [
  { id: "Ahorro de agua", etiqueta: "Ahorrar agua", hint: "Prioriza cultivos que toleren la sequía" },
  { id: "Ganancia", etiqueta: "Mejorar los ingresos de la finca", hint: "Da más peso al potencial de mercado" },
  { id: "Salud del suelo", etiqueta: "Proteger el suelo", hint: "Prioriza la salud del suelo y la cobertura vegetal" },
  { id: "Equilibrado", etiqueta: "Equilibrar prioridades", hint: "Considera agua, suelo y mercado" },
];

export function etiquetaPrioridad(id: Prioridad): string {
  return PRIORIDADES.find((p) => p.id === id)?.etiqueta ?? id;
}

export function parsearPrioridad(value: string | null): Prioridad {
  const legacyValues: Record<string, Prioridad> = {
    ganancia: "Ganancia",
    agua_ahorro: "Ahorro de agua",
    suelo_salud: "Salud del suelo",
    equilibrado: "Equilibrado",
  };
  return PRIORIDADES.find((item) => item.id === value)?.id ?? legacyValues[value ?? ""] ?? "Equilibrado";
}

// Muestra los puntajes como palabras y colores en lugar de solo numeros.
export type Rating = "bueno" | "regular" | "bajo";

export function calificacion(puntaje: number): Rating {
  if (puntaje >= 75) return "bueno";
  if (puntaje >= 55) return "regular";
  return "bajo";
}

export const PALABRAS_CALIFICACION: Record<Rating, string> = {
  bueno: "Strong",
  regular: "Fair",
  bajo: "Bajo",
};

export const PALABRAS_GENERALES: Record<Rating, string> = {
  bueno: "Muy adecuado",
  regular: "Adecuado",
  bajo: "Menos adecuado",
};

export const PUNTO_CALIFICACION: Record<Rating, string> = {
  bueno: "bg-fern",
  regular: "bg-ok",
  bajo: "bg-low",
};
