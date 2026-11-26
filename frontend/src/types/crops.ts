import type { IdCultivo } from "@/types/contracts";

export type CultivoLevel = "bajo" | "medio" | "alto";

export interface CultivoOption {
  id_cultivo: IdCultivo;
  family: string;
  drought_tolerance: CultivoLevel;
  agua_mm_temporada_min: number;
  agua_mm_temporada_max: number;
  fixes_nitrogen: boolean;
  erosion_protection: CultivoLevel;
  is_cover_cultivo: boolean;
  planting_window_tx: string;
  verificado: boolean;
}
