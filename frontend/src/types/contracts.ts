/**
 * FarmGo datos contracts (mirrored from backend/app/contracts.py).
 * Keep the backend contract and docs/contracts.md in sync when changing these types.
 */

export type IdCultivo =
  | "maiz" | "algodon" | "sorgo" | "soja"
  | "trigo" | "mani" | "avena_cobertura" | "pasto_forraje";

export const IDS_CULTIVOS: IdCultivo[] = [
  "maiz",
  "algodon",
  "sorgo",
  "soja",
  "trigo",
  "mani",
  "avena_cobertura",
  "pasto_forraje",
];

export type Prioridad = "Ganancia" | "Ahorro de agua" | "Salud del suelo" | "Equilibrado";

export const PRIORIDADES: Prioridad[] = ["Ganancia", "Ahorro de agua", "Salud del suelo", "Equilibrado"];

export const PESOS_PRIORIDAD: Record<
  Prioridad,
  { clima: number; suelo: number; mercado: number }
> = {
  Ganancia: { clima: 0.25, suelo: 0.15, mercado: 0.6 },
  "Ahorro de agua": { clima: 0.55, suelo: 0.3, mercado: 0.15 },
  "Salud del suelo": { clima: 0.2, suelo: 0.6, mercado: 0.2 },
  Equilibrado: { clima: 0.35, suelo: 0.35, mercado: 0.3 },
};

/** POST /recomendar accepts either id_finca or a latitude/longitude pair. */
export interface SolicitudRecomendacion {
  id_finca?: string;
  lat?: number;
  lon?: number;
  prioridad: Prioridad;
  cultivos_actuales?: IdCultivo[];
}

export interface PuntajesDimension {
  clima: number; // 0-100
  suelo: number;    // 0-100
  mercado: number;  // 0-100
  total: number;   // Weighted sum for the selected prioridad
}

export interface ResultadoRotacion {
  id: string;            // "actual", "rot_01", "rot_02"
  etiqueta: string;
  secuencia: IdCultivo[];    // 3 temporadas
  es_actual: boolean;
  puntajes: PuntajesDimension;
  porque: string;
  evidencia: string[];
  beneficios: string[];
  faltantes: string[];
  riesgos: string[];
}

export interface ResumenAnalisisAgente {
  status: "completo" | "no_disponible";
  puntaje: number | null;
  recomendacion: string | null;
  alternatives: string[];
  razones: string[];
  error: string | null;
}

export interface ResumenDiscusionAgente {
  agreements: string[];
  disagreements: string[];
  position: string | null;
  error: string | null;
}

export interface VeredictoAgricultor {
  mejor_cultivo_para_sembrar: string | null;
  mejor_cultivo_para_vender: string | null;
  rotacion_recomendada: string | null;
  mejor_cultivo_general: string | null;
  razonamiento: string;
  confianza: "bajo" | "medio" | "alto";
  cosas_a_considerar: string[];
  faltantes: string[];
  juez_usado: boolean;
}

export interface InformeMultiAgente {
  clima: ResumenAnalisisAgente;
  suelo: ResumenAnalisisAgente;
  mercado: ResumenAnalisisAgente;
  discusion: Record<string, ResumenDiscusionAgente>;
  veredicto: VeredictoAgricultor;
}

export interface RespuestaRecomendacion {
  id_finca: string;
  prioridad: Prioridad;
  id_mejor_rotacion: string;
  rotaciones: [ResultadoRotacion, ResultadoRotacion, ResultadoRotacion]; // siempre 3, una es la actual
  notas_datos: string[];
  disclaimer: string;
  informe_agente: InformeMultiAgente | null;
}

export interface Finca {
  id_finca: string;
  name: string;
  lat: number;
  lon: number;
  county_fips: string;
}
